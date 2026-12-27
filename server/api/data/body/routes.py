"""Read routes for body."""

from fastapi import APIRouter

from server.aggregation.const import MILLIMETERS_PER_METER
from server.aggregation.schemas import Readings
from server.api.data.dependencies import End, Reader, Start
from server.api.data.util import readings
from server.models.datapoint import ObservationSampleTime
from server.observability.context import RequestLogDep

router = APIRouter()


@router.get("/body/height")
def height(reader: Reader, log: RequestLogDep, start: Start, end: End) -> Readings:
    return readings(
        reader,
        log,
        "height",
        start,
        end,
        {"meters": "heightMillimeters"},
        table=ObservationSampleTime,
        divisors={"meters": MILLIMETERS_PER_METER},
    )


@router.get("/body/vo2-max")
def vo2_max(reader: Reader, log: RequestLogDep, start: Start, end: End) -> Readings:
    return readings(
        reader,
        log,
        "vo2-max",
        start,
        end,
        {"ml_per_kg_per_min": "vo2Max"},
        table=ObservationSampleTime,
    )


@router.get("/body/vo2-max/run")
def run_vo2_max(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Readings:
    return readings(
        reader,
        log,
        "run-vo2-max",
        start,
        end,
        {"ml_per_kg_per_min": "runVo2Max"},
        table=ObservationSampleTime,
    )
