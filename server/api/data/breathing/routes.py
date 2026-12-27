"""Read routes for oxygen saturation and respiratory rate."""

from fastapi import APIRouter

from server.aggregation.const import MAX_DAYS, Resolution
from server.aggregation.schemas import Readings, StatSeries
from server.aggregation.series import SeriesAggregator
from server.api.data.dependencies import Bucket, End, Reader, Start
from server.api.data.util import checked_range, readings, record
from server.models.datapoint import ObservationSampleTime
from server.observability.context import RequestLogDep

router = APIRouter()


@router.get("/oxygen-saturation")
def oxygen_saturation(
    reader: Reader,
    log: RequestLogDep,
    start: Start,
    end: End,
    resolution: Bucket = Resolution.DAY,
) -> StatSeries:
    checked_range(start, end, MAX_DAYS[resolution])
    buckets = SeriesAggregator(reader).stats(
        ObservationSampleTime, "oxygen-saturation", start, end, resolution
    )
    record(log, reader, "oxygen-saturation", start, end)
    return StatSeries(
        data_type="oxygen-saturation",
        unit="percent",
        resolution=resolution,
        buckets=buckets,
    )


@router.get("/oxygen-saturation/daily")
def daily_oxygen_saturation(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Readings:
    return readings(
        reader,
        log,
        "daily-oxygen-saturation",
        start,
        end,
        {
            "average_percent": "averagePercentage",
            "lower_bound_percent": "lowerBoundPercentage",
            "upper_bound_percent": "upperBoundPercentage",
            "standard_deviation_percent": "standardDeviationPercentage",
        },
    )


@router.get("/respiratory-rate")
def respiratory_rate(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Readings:
    """Breaths per minute over each night, overall and per sleep stage."""
    return readings(
        reader,
        log,
        "respiratory-rate-sleep-summary",
        start,
        end,
        {
            "full_sleep": "fullSleepStats.breathsPerMinute",
            "deep_sleep": "deepSleepStats.breathsPerMinute",
            "light_sleep": "lightSleepStats.breathsPerMinute",
            "rem_sleep": "remSleepStats.breathsPerMinute",
        },
        table=ObservationSampleTime,
    )


@router.get("/respiratory-rate/daily")
def daily_respiratory_rate(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Readings:
    return readings(
        reader,
        log,
        "daily-respiratory-rate",
        start,
        end,
        {"breaths_per_minute": "breathsPerMinute"},
    )
