"""Finding runs, and the rows recorded around them."""

import datetime as dt
from typing import Any

from server.aggregation.const import RUNNING
from server.aggregation.logs import EXERCISE
from server.aggregation.series import MeasurementReader
from server.db.measurements import Measurement
from server.health.util import parse_timestamp
from server.models.datapoint import SessionTimeInterval


def runs_in(
    reader: MeasurementReader, start: dt.date, end: dt.date
) -> list[Measurement]:
    """The running sessions dated in ``[start, end)``."""
    return [
        row
        for row in reader.read(
            SessionTimeInterval, EXERCISE, start, end, with_value=True
        )
        if isinstance(row.value, dict) and row.value.get("exerciseType") == RUNNING
    ]


def stopped_at(run: Measurement) -> dt.datetime | None:
    """When the run's ``STOP`` event says it ended, or else when its session did."""
    events = run.value.get("exerciseEvents") if isinstance(run.value, dict) else None
    for event in reversed(events if isinstance(events, list) else []):
        if isinstance(event, dict) and event.get("exerciseEventType") == "STOP":
            stopped = parse_timestamp(event.get("eventTime"))
            if stopped is not None:
                return stopped
    return run.end_ts


def rows_between(
    reader: MeasurementReader,
    table: Any,
    data_type: str,
    run: Measurement,
    first: dt.datetime,
    last: dt.datetime,
) -> list[Measurement]:
    """Rows starting in ``[first, last)``, found through their civil dates."""
    offset = _local_offset(run)
    return reader.read(
        table,
        data_type,
        (first + offset).date(),
        (last + offset).date() + dt.timedelta(days=1),
        starting_in=(first, last),
    )


def _local_offset(run: Measurement) -> dt.timedelta:
    """How far the user's clock was ahead of UTC when the run ended."""
    if run.end_ts is None or run.local_end is None:
        return dt.timedelta()
    return run.local_end - run.end_ts.astimezone(dt.UTC).replace(tzinfo=None)
