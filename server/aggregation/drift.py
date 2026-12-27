"""Heart-rate drift: how much more each metre costs later in a long run."""

import datetime as dt
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, replace
from statistics import fmean, pstdev

from server.aggregation.const import (
    AVERAGE_PLACES,
    DRIFT_POINT_MINUTES,
    DRIFT_WARM_UP,
    MAX_PACE_VARIATION,
    MILLIMETERS_PER_METER,
    MIN_DRIFT_POINT_MINUTES,
    MIN_DRIFT_RUN,
    MIN_MINUTE_SAMPLES,
    MIN_RUNNING_SHARE,
    RUNNING_CADENCE,
    NoDrift,
)
from server.aggregation.runs import rows_between, runs_in, stopped_at
from server.aggregation.schemas import DriftHalf, DriftPoint, RunDrift
from server.aggregation.series import MeasurementReader
from server.aggregation.util import number, tidy, window_minutes
from server.db.measurements import Measurement
from server.models.datapoint import ObservationSampleTime, ObservationTimeInterval


@dataclass(frozen=True)
class _Minute:
    """One minute of running, at ``speed`` metres a minute.

    ``at`` is its middle, in minutes from the start of the run.
    """

    start: dt.datetime
    end: dt.datetime
    at: float
    speed: float
    bpm: float = 0


class DriftAggregator:
    """Drift for each long run: heart rate over speed, second half against first.

    Computed per read rather than stored: only the samples recorded during the
    long runs themselves are decrypted.
    """

    def __init__(self, reader: MeasurementReader) -> None:
        self._reader = reader

    def runs(self, start: dt.date, end: dt.date) -> list[RunDrift]:
        """Every run long enough to measure, measured or not."""
        found = []
        for run in runs_in(self._reader, start, end):
            stop = stopped_at(run)
            if run.start_ts is None or stop is None:
                continue
            if stop - run.start_ts >= MIN_DRIFT_RUN:
                found.append(self._drift(run, run.start_ts, stop))
        return found

    def _drift(
        self, run: Measurement, began: dt.datetime, stop: dt.datetime
    ) -> RunDrift:
        length = (stop - began).total_seconds() / 60
        warm_up = DRIFT_WARM_UP.total_seconds() / 60
        # Windows rarely line up with the run, so one is lost at the edges.
        expected = int(length - warm_up) - 1

        running = self._running_minutes(run, began, stop)
        if not running:
            return _result(run, length, reason=NoDrift.MISSING_DATA)
        if len(running) < expected * MIN_RUNNING_SHARE:
            return _result(run, length, reason=NoDrift.WALK_BREAKS)
        if _variation([minute.speed for minute in running]) > MAX_PACE_VARIATION:
            return _result(run, length, reason=NoDrift.UNEVEN_PACE)

        timed = self._with_heart_rate(run, stop, running)
        middle = (warm_up + length) / 2
        first = [minute for minute in timed if minute.at < middle]
        second = [minute for minute in timed if minute.at >= middle]
        enough = len(timed) >= len(running) * MIN_RUNNING_SHARE
        if not enough or not first or not second:
            return _result(run, length, reason=NoDrift.MISSING_DATA)

        baseline = _beats_per_meter(first)
        return RunDrift(
            date=run.civil_date,
            start=run.local_start,
            minutes=_rounded(length),
            drift_percent=_percent_over(baseline, second),
            half_at_minute=_rounded(middle),
            first=_half(first),
            second=_half(second),
            reason=None,
            curve=_curve(timed, baseline, warm_up),
        )

    def _running_minutes(
        self, run: Measurement, began: dt.datetime, stop: dt.datetime
    ) -> list[_Minute]:
        """The whole step windows at running cadence between warm-up and stop."""
        first = began + DRIFT_WARM_UP
        steps = {
            row.start_ts: number(row.value_numeric) or 0
            for row in rows_between(
                self._reader, ObservationTimeInterval, "steps", run, first, stop
            )
        }
        found = []
        for row in rows_between(
            self._reader, ObservationTimeInterval, "distance", run, first, stop
        ):
            millimeters = number(row.value_numeric)
            minutes = window_minutes(row.start_ts, row.end_ts)
            if row.start_ts is None or row.end_ts is None or row.end_ts > stop:
                continue
            if not millimeters or not minutes:
                continue
            if steps.get(row.start_ts, 0) / minutes < RUNNING_CADENCE:
                continue
            middle = row.start_ts + (row.end_ts - row.start_ts) / 2
            found.append(
                _Minute(
                    start=row.start_ts,
                    end=row.end_ts,
                    at=(middle - began).total_seconds() / 60,
                    speed=millimeters / MILLIMETERS_PER_METER / minutes,
                )
            )
        return found

    def _with_heart_rate(
        self, run: Measurement, stop: dt.datetime, minutes: list[_Minute]
    ) -> list[_Minute]:
        """The minutes with enough heart-rate samples, each with their mean."""
        samples = [
            (row.start_ts, bpm)
            for row in rows_between(
                self._reader,
                ObservationSampleTime,
                "heart-rate",
                run,
                minutes[0].start,
                stop,
            )
            if row.start_ts is not None
            and (bpm := number(row.value_numeric)) is not None
        ]
        found = []
        for minute in minutes:
            bpms = [bpm for at, bpm in samples if minute.start <= at < minute.end]
            if len(bpms) >= MIN_MINUTE_SAMPLES:
                found.append(replace(minute, bpm=fmean(bpms)))
        return found


def _beats_per_meter(minutes: Sequence[_Minute]) -> float:
    """Mean heart rate over mean speed."""
    return fmean(m.bpm for m in minutes) / fmean(m.speed for m in minutes)


def _percent_over(baseline: float, minutes: Sequence[_Minute]) -> int | float:
    return _rounded((_beats_per_meter(minutes) / baseline - 1) * 100)


def _variation(values: list[float]) -> float:
    return pstdev(values) / fmean(values)


def _half(minutes: list[_Minute]) -> DriftHalf:
    return DriftHalf(
        bpm=_rounded(fmean(m.bpm for m in minutes)),
        pace_minutes_per_km=round(1000 / fmean(m.speed for m in minutes), 3),
    )


def _curve(
    minutes: list[_Minute], baseline: float, warm_up: float
) -> list[DriftPoint]:
    """A point per few minutes, each against the first half's average."""
    groups: dict[int, list[_Minute]] = defaultdict(list)
    for minute in minutes:
        groups[int((minute.at - warm_up) // DRIFT_POINT_MINUTES)].append(minute)
    return [
        DriftPoint(
            minute=_rounded(warm_up + (index + 0.5) * DRIFT_POINT_MINUTES),
            percent=_percent_over(baseline, group),
        )
        for index, group in sorted(groups.items())
        if len(group) >= MIN_DRIFT_POINT_MINUTES
    ]


def _result(run: Measurement, length: float, *, reason: NoDrift) -> RunDrift:
    return RunDrift(
        date=run.civil_date,
        start=run.local_start,
        minutes=_rounded(length),
        drift_percent=None,
        half_at_minute=None,
        first=None,
        second=None,
        reason=reason,
        curve=[],
    )


def _rounded(value: float) -> int | float:
    return tidy(round(value, AVERAGE_PLACES))
