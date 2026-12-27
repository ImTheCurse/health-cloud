"""Read routes for nutrition and hydration."""

from fastapi import APIRouter

from server.aggregation.const import MAX_RANGE_DAYS
from server.aggregation.logs import HYDRATION_LOG, NUTRITION_LOG, LogAggregator
from server.aggregation.schemas import Hydration, Nutrition
from server.api.data.dependencies import End, Reader, Start
from server.api.data.util import checked_range, record
from server.observability.context import RequestLogDep

router = APIRouter()


@router.get("/nutrition")
def nutrition(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Nutrition:
    checked_range(start, end, MAX_RANGE_DAYS)
    days = LogAggregator(reader).nutrition(start, end)
    record(log, reader, NUTRITION_LOG, start, end)
    return Nutrition(data_type=NUTRITION_LOG, days=days)


@router.get("/hydration")
def hydration(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Hydration:
    checked_range(start, end, MAX_RANGE_DAYS)
    days = LogAggregator(reader).hydration(start, end)
    record(log, reader, HYDRATION_LOG, start, end)
    return Hydration(data_type=HYDRATION_LOG, days=days)
