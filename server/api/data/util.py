"""Helpers shared by the read routes."""

import datetime as dt

from fastapi import HTTPException, status

from server.aggregation.const import MAX_DAYS, MAX_RANGE_DAYS, Resolution
from server.aggregation.schemas import CategorySeries, Readings
from server.aggregation.series import MeasurementReader, SeriesAggregator
from server.aggregation.util import minutes_of, value_of
from server.models.datapoint import ObservationTimeInterval, UnknownDataPoint
from server.observability.context import RequestLog


def checked_range(start: dt.date, end: dt.date, max_days: int) -> None:
    """Refuse an empty, reversed or oversized range with a 422."""
    if end <= start:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="end must be after start",
        )
    if (end - start).days > max_days:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"range is limited to {max_days} days here",
        )


def record(
    log: RequestLog,
    reader: MeasurementReader,
    data_type: str,
    start: dt.date,
    end: dt.date,
) -> None:
    """One event per read: what was asked for and how much it took, no values."""
    log.add_event(
        "measurements_read",
        data_type=data_type,
        days=(end - start).days,
        rows=reader.rows_read,
    )


def readings(
    reader: MeasurementReader,
    log: RequestLog,
    data_type: str,
    start: dt.date,
    end: dt.date,
    fields: dict[str, str],
    *,
    table: type = UnknownDataPoint,
    divisors: dict[str, float] | None = None,
) -> Readings:
    checked_range(start, end, MAX_RANGE_DAYS)
    readings = SeriesAggregator(reader).readings(
        table, data_type, start, end, fields, divisors
    )
    record(log, reader, data_type, start, end)
    return Readings(data_type=data_type, readings=readings)


def categories(
    reader: MeasurementReader,
    log: RequestLog,
    data_type: str,
    start: dt.date,
    end: dt.date,
    resolution: Resolution,
    *,
    category_key: str,
    by_window: bool,
) -> CategorySeries:
    """Minutes per category: from window lengths, or from each row's own value."""
    checked_range(start, end, MAX_DAYS[resolution])
    buckets = SeriesAggregator(reader).category_totals(
        ObservationTimeInterval,
        data_type,
        start,
        end,
        resolution,
        category_key,
        minutes_of if by_window else value_of,
    )
    record(log, reader, data_type, start, end)
    return CategorySeries(
        data_type=data_type, unit="minutes", resolution=resolution, buckets=buckets
    )
