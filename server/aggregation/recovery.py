"""Heart-rate recovery: how far heart rate falls in the minutes after a run."""

import datetime as dt
from typing import Any

from server.aggregation.const import (
    AVERAGE_PLACES,
    CADENCE_SLACK,
    CURVE_END_SECONDS,
    CURVE_START_SECONDS,
    MIN_END_BPM,
    MIN_RECOVERY_SAMPLES,
    RECOVERY_WINDOW_SECONDS,
    RUNNING,
    RUNNING_CADENCE,
    NotMeasured,
)
from server.aggregation.logs import EXERCISE
from server.aggregation.schemas import RecoveryPoint, RunRecovery
from server.aggregation.series import MeasurementReader
from server.aggregation.util import number, tidy, tidy_or_none, window_minutes
from server.db.measurements import Measurement
from server.health.util import parse_timestamp
from server.models.datapoint import (
    ObservationSampleTime,
    ObservationTimeInterval,
    SessionTimeInterval,
)

#: How far either side of the stop steps are read, wide enough for every minute
#: that can decide whether the run ended there.
_STEPS_MARGIN = dt.timedelta(minutes=3)


class RecoveryAggregator:
    """HRR60 and HRR120 for each run, from the samples around its end.

    Computed per read rather than stored: only a few minutes of rows are
    decrypted for each run.
    """

    def __init__(self, reader: MeasurementReader) -> None:
        self._reader = reader

    def runs(self, start: dt.date, end: dt.date) -> list[RunRecovery]:
        sessions = self._reader.read(
            SessionTimeInterval, EXERCISE, start, end, with_value=True
        )
        return [
            self._recovery(row)
            for row in sessions
            if isinstance(row.value, dict) and row.value.get("exerciseType") == RUNNING
        ]

    def _recovery(self, run: Measurement) -> RunRecovery:
        stop = stopped_at(run)
        if stop is None:
            return _result(run, reason=NotMeasured.STOPPED_EARLY)

        running = self._running_minutes(run, stop)
        if not any(
            middle <= stop and end >= stop - CADENCE_SLACK for middle, end in running
        ):
            return _result(run, reason=NotMeasured.STOPPED_EARLY)

        curve = self._curve(run, stop)
        half = RECOVERY_WINDOW_SECONDS / 2
        end_bpm = _mean_bpm(curve, -RECOVERY_WINDOW_SECONDS, 0)
        if end_bpm is None:
            return _result(run, reason=NotMeasured.NO_HEART_RATE)
        if end_bpm < MIN_END_BPM:
            return _result(run, end_bpm, reason=NotMeasured.LOW_HEART_RATE)

        falls: list[float | None] = []
        ran_on = False
        for seconds in (60, 120):
            until = stop + dt.timedelta(seconds=seconds)
            if any(stop < middle <= until for middle, _ in running):
                ran_on = True
                falls.append(None)
                continue
            later = _mean_bpm(curve, seconds - half, seconds + half)
            falls.append(None if later is None else end_bpm - later)

        if falls == [None, None]:
            reason = NotMeasured.KEPT_RUNNING if ran_on else NotMeasured.NO_HEART_RATE
            return _result(run, end_bpm, reason=reason)
        return _result(run, end_bpm, falls[0], falls[1], curve=curve)

    def _running_minutes(
        self, run: Measurement, stop: dt.datetime
    ) -> list[tuple[dt.datetime, dt.datetime]]:
        """The middle and end of each step window at running cadence near the stop.

        The middle decides which side of the stop a window counts on: one that
        straddles it at running cadence was mostly spent on that side.
        """
        found = []
        for row in self._around(
            ObservationTimeInterval,
            "steps",
            run,
            stop - _STEPS_MARGIN,
            stop + _STEPS_MARGIN,
        ):
            steps = number(row.value_numeric)
            minutes = window_minutes(row.start_ts, row.end_ts)
            if row.start_ts is None or row.end_ts is None or not steps or not minutes:
                continue
            if steps / minutes >= RUNNING_CADENCE:
                middle = row.start_ts + (row.end_ts - row.start_ts) / 2
                found.append((middle, row.end_ts))
        return found

    def _curve(self, run: Measurement, stop: dt.datetime) -> list[RecoveryPoint]:
        points = []
        for row in self._around(
            ObservationSampleTime,
            "heart-rate",
            run,
            stop + dt.timedelta(seconds=CURVE_START_SECONDS),
            stop + dt.timedelta(seconds=CURVE_END_SECONDS),
        ):
            bpm = number(row.value_numeric)
            if row.start_ts is not None and bpm is not None:
                seconds = round((row.start_ts - stop).total_seconds(), 1)
                points.append(RecoveryPoint(seconds=tidy(seconds), bpm=tidy(bpm)))
        return points

    def _around(
        self,
        table: Any,
        data_type: str,
        run: Measurement,
        first: dt.datetime,
        last: dt.datetime,
    ) -> list[Measurement]:
        """Rows starting in ``[first, last)``, found through their civil dates."""
        offset = _local_offset(run)
        return self._reader.read(
            table,
            data_type,
            (first + offset).date(),
            (last + offset).date() + dt.timedelta(days=1),
            starting_in=(first, last),
        )


def stopped_at(run: Measurement) -> dt.datetime | None:
    """When the run's ``STOP`` event says it ended, or else when its session did."""
    events = run.value.get("exerciseEvents") if isinstance(run.value, dict) else None
    for event in reversed(events if isinstance(events, list) else []):
        if isinstance(event, dict) and event.get("exerciseEventType") == "STOP":
            stopped = parse_timestamp(event.get("eventTime"))
            if stopped is not None:
                return stopped
    return run.end_ts


def _local_offset(run: Measurement) -> dt.timedelta:
    """How far the user's clock was ahead of UTC when the run ended."""
    if run.end_ts is None or run.local_end is None:
        return dt.timedelta()
    return run.local_end - run.end_ts.astimezone(dt.UTC).replace(tzinfo=None)


def _mean_bpm(
    curve: list[RecoveryPoint], first: float, last: float
) -> float | None:
    """The mean of the samples in a window, or None when there are too few."""
    found = [point.bpm for point in curve if first <= point.seconds <= last]
    if len(found) < MIN_RECOVERY_SAMPLES:
        return None
    return sum(found) / len(found)


def _result(
    run: Measurement,
    end_bpm: float | None = None,
    hrr60: float | None = None,
    hrr120: float | None = None,
    *,
    reason: NotMeasured | None = None,
    curve: list[RecoveryPoint] | None = None,
) -> RunRecovery:
    return RunRecovery(
        date=run.civil_date,
        start=run.local_start,
        end_bpm=_rounded(end_bpm),
        hrr60=_rounded(hrr60),
        hrr120=_rounded(hrr120),
        reason=reason,
        curve=curve or [],
    )


def _rounded(value: float | None) -> int | float | None:
    return tidy_or_none(None if value is None else round(value, AVERAGE_PLACES))
