"""Read routes for sleep."""

from fastapi import APIRouter

from server.aggregation.const import MAX_RANGE_DAYS
from server.aggregation.schemas import Readings, Sleep
from server.aggregation.sleep import SLEEP, SleepAggregator
from server.api.data.dependencies import End, Reader, Start
from server.api.data.util import checked_range, readings, record
from server.observability.context import RequestLogDep

router = APIRouter()


@router.get("/sleep")
def sleep(reader: Reader, log: RequestLogDep, start: Start, end: End) -> Sleep:
    """Every sleep, naps included, on the date it ended."""
    checked_range(start, end, MAX_RANGE_DAYS)
    days = SleepAggregator(reader).days(start, end)
    record(log, reader, SLEEP, start, end)
    return Sleep(data_type=SLEEP, days=days)


@router.get("/sleep/temperature")
def sleep_temperature(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> Readings:
    return readings(
        reader,
        log,
        "daily-sleep-temperature-derivations",
        start,
        end,
        {
            "nightly_celsius": "nightlyTemperatureCelsius",
            "baseline_celsius": "baselineTemperatureCelsius",
            "relative_nightly_stddev_30d_celsius": "relativeNightlyStddev30dCelsius",
        },
    )
