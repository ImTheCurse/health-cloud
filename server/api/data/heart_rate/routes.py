"""Read routes for heart rate."""

from fastapi import APIRouter

from server.aggregation.const import (
    MAX_DAYS,
    MAX_RANGE_DAYS,
    ROLLED_UP_RESOLUTIONS,
    Resolution,
)
from server.aggregation.schemas import CategorySeries, Readings, StatSeries, ZoneLimits
from server.aggregation.series import SeriesAggregator
from server.api.data.dependencies import Bucket, End, Reader, Start
from server.api.data.util import categories, checked_range, readings, record
from server.models.datapoint import ObservationSampleTime, UnknownDataPoint
from server.observability.context import RequestLogDep

router = APIRouter()


@router.get("/heart-rate")
def heart_rate(
    reader: Reader,
    log: RequestLogDep,
    start: Start,
    end: End,
    resolution: Bucket = Resolution.DAY,
) -> StatSeries:
    """Hourly and daily buckets come from the stored hourly summaries."""
    checked_range(start, end, MAX_DAYS[resolution])
    aggregator = SeriesAggregator(reader)
    if resolution in ROLLED_UP_RESOLUTIONS:
        buckets = aggregator.heart_rate_stats(start, end, resolution)
    else:
        buckets = aggregator.stats(
            ObservationSampleTime, "heart-rate", start, end, resolution
        )
    record(log, reader, "heart-rate", start, end)
    return StatSeries(
        data_type="heart-rate", unit="bpm", resolution=resolution, buckets=buckets
    )


@router.get("/heart-rate/resting")
def resting_heart_rate(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Readings:
    return readings(
        reader,
        log,
        "daily-resting-heart-rate",
        start,
        end,
        {"bpm": "beatsPerMinute"},
    )


@router.get("/heart-rate/zones")
def heart_rate_zones(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> ZoneLimits:
    checked_range(start, end, MAX_RANGE_DAYS)
    days = SeriesAggregator(reader).zone_limits(
        UnknownDataPoint, "daily-heart-rate-zones", start, end
    )
    record(log, reader, "daily-heart-rate-zones", start, end)
    return ZoneLimits(data_type="daily-heart-rate-zones", days=days)


@router.get("/heart-rate/time-in-zone")
def time_in_heart_rate_zone(
    reader: Reader,
    log: RequestLogDep,
    start: Start,
    end: End,
    resolution: Bucket = Resolution.DAY,
) -> CategorySeries:
    """Hourly and daily buckets come from the stored hourly summaries."""
    if resolution in ROLLED_UP_RESOLUTIONS:
        checked_range(start, end, MAX_DAYS[resolution])
        buckets = SeriesAggregator(reader).heart_rate_zone_totals(
            start, end, resolution
        )
        record(log, reader, "time-in-heart-rate-zone", start, end)
        return CategorySeries(
            data_type="time-in-heart-rate-zone",
            unit="minutes",
            resolution=resolution,
            buckets=buckets,
        )
    return categories(
        reader,
        log,
        "time-in-heart-rate-zone",
        start,
        end,
        resolution,
        category_key="heartRateZoneType",
        by_window=True,
    )


@router.get("/heart-rate/variability")
def heart_rate_variability(
    reader: Reader,
    log: RequestLogDep,
    start: Start,
    end: End,
    resolution: Bucket = Resolution.DAY,
) -> StatSeries:
    checked_range(start, end, MAX_DAYS[resolution])
    buckets = SeriesAggregator(reader).stats(
        ObservationSampleTime, "heart-rate-variability", start, end, resolution
    )
    record(log, reader, "heart-rate-variability", start, end)
    return StatSeries(
        data_type="heart-rate-variability",
        unit="ms",
        resolution=resolution,
        buckets=buckets,
    )


@router.get("/heart-rate/variability/daily")
def daily_heart_rate_variability(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Readings:
    return readings(
        reader,
        log,
        "daily-heart-rate-variability",
        start,
        end,
        {
            "average_ms": "averageHeartRateVariabilityMilliseconds",
            "deep_sleep_rmssd_ms": (
                "deepSleepRootMeanSquareOfSuccessiveDifferencesMilliseconds"
            ),
            "entropy": "entropy",
            "non_rem_heart_rate_bpm": "nonRemHeartRateBeatsPerMinute",
        },
    )
