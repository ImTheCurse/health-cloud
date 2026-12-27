"""Read routes for exercise."""

from fastapi import APIRouter

from server.aggregation.const import MAX_RANGE_DAYS
from server.aggregation.drift import DriftAggregator
from server.aggregation.logs import EXERCISE, LogAggregator
from server.aggregation.recovery import RecoveryAggregator
from server.aggregation.schemas import Exercise, ExerciseDrift, ExerciseRecovery
from server.api.data.dependencies import End, Reader, Start
from server.api.data.util import checked_range, record
from server.observability.context import RequestLogDep

router = APIRouter()


@router.get("/exercise")
def exercise(reader: Reader, log: RequestLogDep, start: Start, end: End) -> Exercise:
    checked_range(start, end, MAX_RANGE_DAYS)
    sessions = LogAggregator(reader).exercise(start, end)
    record(log, reader, EXERCISE, start, end)
    return Exercise(data_type=EXERCISE, sessions=sessions)


@router.get("/exercise/recovery")
def exercise_recovery(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> ExerciseRecovery:
    """How far heart rate fell in the first two minutes after each run."""
    checked_range(start, end, MAX_RANGE_DAYS)
    runs = RecoveryAggregator(reader).runs(start, end)
    record(log, reader, EXERCISE, start, end)
    return ExerciseRecovery(data_type=EXERCISE, unit="bpm", runs=runs)


@router.get("/exercise/drift")
def exercise_drift(
    reader: Reader, log: RequestLogDep, start: Start, end: End
) -> ExerciseDrift:
    """How much more each metre cost in the second half of each long run."""
    checked_range(start, end, MAX_RANGE_DAYS)
    runs = DriftAggregator(reader).runs(start, end)
    record(log, reader, EXERCISE, start, end)
    return ExerciseDrift(data_type=EXERCISE, unit="percent", runs=runs)
