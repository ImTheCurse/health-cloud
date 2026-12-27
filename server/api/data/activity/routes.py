"""Read routes for activity."""

from fastapi import APIRouter

from server.aggregation.const import (
    MAX_DAYS,
    MAX_RANGE_DAYS,
    MILLIMETERS_PER_METER,
    Resolution,
)
from server.aggregation.schemas import CategorySeries, Readings, Sedentary, SumSeries
from server.aggregation.series import SeriesAggregator
from server.api.data.dependencies import Bucket, End, Reader, Start
from server.api.data.util import categories, checked_range, readings, record
from server.models.datapoint import ObservationTimeInterval
from server.observability.context import RequestLogDep

router = APIRouter()


@router.get("/activity/steps")
def steps(
    reader: Reader,
    log: RequestLogDep,
    start: Start,
    end: End,
    resolution: Bucket = Resolution.DAY,
) -> SumSeries:
    checked_range(start, end, MAX_DAYS[resolution])
    buckets = SeriesAggregator(reader).sums(
        ObservationTimeInterval, "steps", start, end, resolution
    )
    record(log, reader, "steps", start, end)
    return SumSeries(
        data_type="steps", unit="steps", resolution=resolution, buckets=buckets
    )


@router.get("/activity/distance")
def distance(
    reader: Reader,
    log: RequestLogDep,
    start: Start,
    end: End,
    resolution: Bucket = Resolution.DAY,
) -> SumSeries:
    checked_range(start, end, MAX_DAYS[resolution])
    buckets = SeriesAggregator(reader).sums(
        ObservationTimeInterval,
        "distance",
        start,
        end,
        resolution,
        divisor=MILLIMETERS_PER_METER,
    )
    record(log, reader, "distance", start, end)
    return SumSeries(
        data_type="distance", unit="m", resolution=resolution, buckets=buckets
    )


@router.get("/activity/zone-minutes")
def active_zone_minutes(
    reader: Reader,
    log: RequestLogDep,
    start: Start,
    end: End,
    resolution: Bucket = Resolution.DAY,
) -> CategorySeries:
    return categories(
        reader,
        log,
        "active-zone-minutes",
        start,
        end,
        resolution,
        category_key="heartRateZone",
        by_window=False,
    )


@router.get("/activity/floors")
def floors(reader: Reader, log: RequestLogDep, start: Start, end: End) -> Readings:
    return readings(reader, log, "floors", start, end, {"count": "countSum"})


@router.get("/activity/level")
def activity_level(
    reader: Reader,
    log: RequestLogDep,
    start: Start,
    end: End,
    resolution: Bucket = Resolution.DAY,
) -> CategorySeries:
    return categories(
        reader,
        log,
        "activity-level",
        start,
        end,
        resolution,
        category_key="activityLevelType",
        by_window=True,
    )


@router.get("/activity/sedentary")
def sedentary(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Sedentary:
    checked_range(start, end, MAX_RANGE_DAYS)
    days = SeriesAggregator(reader).sedentary(
        ObservationTimeInterval, "sedentary-period", start, end
    )
    record(log, reader, "sedentary-period", start, end)
    return Sedentary(data_type="sedentary-period", days=days)
