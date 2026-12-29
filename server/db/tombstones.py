"""Finding the stored readings Google has deleted, and tombstoning them.

A deletion notification names a type and a window, never the reading, and Google
lists only what remains. A sleep merged into another gets no notification at
all. So a deleted reading is one we hold and Google no longer returns. That holds
only for a reading the read would have returned, which is why every condition
here narrows to those.
"""

import datetime as dt
from collections.abc import Collection, Iterator

from sqlalchemy import ColumnElement, and_, or_, select, update
from sqlmodel import Session, col

from server.models.datapoint import (
    DataPointBase,
    ObservationSampleTime,
    ObservationTimeInterval,
    SessionTimeInterval,
    UnknownDataPoint,
)

#: Every table a reading can be in. All are searched, because a type's readings
#: can be spread over more than one.
_TABLES: tuple[type[DataPointBase], ...] = (
    ObservationTimeInterval,
    ObservationSampleTime,
    SessionTimeInterval,
    UnknownDataPoint,
)

#: Ids per statement, well inside the number of parameters Postgres accepts.
_BATCH_SIZE = 1000


def tombstone_missing(
    session: Session,
    *,
    health_user_id: str,
    data_type: str,
    window_start: dt.datetime,
    window_end: dt.datetime,
    returned_ids: Collection[str],
    read_started_at: dt.datetime,
    include_date_only: bool,
    read_by_end_time: bool = False,
) -> list[dt.datetime | None]:
    """Tombstone the readings in the window that Google did not return.

    Only after a read that succeeded and reached its last page: a reading absent
    from half an answer is not deleted. The caller commits.

    Args:
        returned_ids: the record id of everything the read returned.
        read_started_at: a reading saved since then is newer than Google's
            answer, so it is left alone.
        include_date_only: whether the read could have returned a reading that
            has a date and no time. It could not if Google filtered by time.
        read_by_end_time: the read returned every reading that ended in the
            window, wherever it started, so one that crosses the start counts.

    Returns:
        The local start of each reading tombstoned.
    """
    local_starts: list[dt.datetime | None] = []
    for table in _TABLES:
        condition = (
            _ended_within(table, window_start, window_end)
            if read_by_end_time
            else _fully_inside(table, window_start, window_end)
        )
        if include_date_only:
            condition = or_(
                condition, _dated_within(table, window_start, window_end)
            )
        stored = session.execute(
            select(col(table.id), col(table.record_id), col(table.local_start))
            .where(col(table.health_user_id) == health_user_id)
            .where(col(table.data_type) == data_type)
            .where(col(table.deleted_at).is_(None))
            .where(col(table.fetched_at) < read_started_at)
            .where(condition)
        )
        missing = [
            (row_id, local_start)
            for row_id, record_id, local_start in stored
            if record_id not in returned_ids
        ]
        for ids in _batches([row_id for row_id, _ in missing]):
            session.execute(
                update(table)
                .where(col(table.id).in_(ids))
                .values(deleted_at=read_started_at)
            )
        local_starts += [local_start for _, local_start in missing]
    return local_starts


def _fully_inside(
    table: type[DataPointBase], start: dt.datetime, end: dt.datetime
) -> ColumnElement[bool]:
    """A reading that crosses an edge is left out: the read may not cover it."""
    return and_(col(table.start_ts) >= start, col(table.end_ts) <= end)


def _ended_within(
    table: type[DataPointBase], start: dt.datetime, end: dt.datetime
) -> ColumnElement[bool]:
    """Half-open, as Google's filter is."""
    return and_(col(table.end_ts) >= start, col(table.end_ts) < end)


def _dated_within(
    table: type[DataPointBase], start: dt.datetime, end: dt.datetime
) -> ColumnElement[bool]:
    """A reading with only a date, on one of the UTC dates the window touches.

    Its UTC offset is unknown, but the read covers a day either side of these
    dates, so one that is missing was not returned for any offset.
    """
    last_moment = end - dt.timedelta.resolution
    return and_(
        col(table.start_ts).is_(None),
        col(table.civil_date) >= start.date(),
        col(table.civil_date) <= last_moment.date(),
    )


def _batches(ids: list[int | None]) -> Iterator[list[int | None]]:
    for first in range(0, len(ids), _BATCH_SIZE):
        yield ids[first : first + _BATCH_SIZE]
