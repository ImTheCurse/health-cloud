"""What a deletion notification leaves behind, against real Postgres.

The notification names a type and a window, not the reading, and Google lists
only what remains. So the deleted readings are the stored ones Google no longer
returns. The fake Google applies the time filter, because which readings a read
could have returned is what makes a missing one mean anything.
"""

import datetime as dt

import pytest
from sqlmodel import select

from server.health.backfill import backfill_type
from server.health.client import HealthDataClient
from server.health.error import FetchError
from server.health.fetcher import Fetcher
from server.models.datapoint import (
    ObservationSampleTime,
    ObservationTimeInterval,
    SessionTimeInterval,
    UnknownDataPoint,
)
from server.models.user import User
from server.rollup.hours import HourSpan
from tests.health.fakes import FakeGoogle, FakeResponse, FakeTransport, page

USER = "1234567890123456789"
OTHER_USER = "9999999999999999999"
WINDOW = ("2026-01-02T09:00:00Z", "2026-01-02T10:00:00Z")
WATCH = "FITBIT"
PHONE = "HEALTH_KIT"


class FakeTokens:
    def for_user(self, user) -> str:
        return "token"


def interval(start, end, *, field="steps", platform=WATCH):
    return {
        "dataSource": {"platform": platform},
        field: {
            "interval": {
                "startTime": start,
                "endTime": end,
                "startUtcOffset": "7200s",
                "endUtcOffset": "7200s",
            }
        },
    }


def sample(moment, *, field="heartRate"):
    return {
        "dataSource": {"platform": WATCH},
        field: {"sampleTime": {"physicalTime": moment, "utcOffset": "7200s"}},
    }


def daily(day):
    return {
        "dataSource": {"platform": WATCH},
        "dailyRestingHeartRate": {"date": {"year": 2026, "month": 1, "day": day}},
    }


def fetcher_for(session, google):
    return Fetcher(
        HealthDataClient(session=google, sleep=lambda _: None),  # type: ignore[arg-type]
        FakeTokens(),  # type: ignore[arg-type]
        session,
    )


def consented(user=USER):
    now = dt.datetime.now(dt.UTC)
    return User(
        health_user_id=user,
        refresh_token_enc=b"x",
        granted_scopes="",
        consented_at=now,
        refreshed_at=now,
    )


def fetch(session, google, operation, data_type="steps", window=WINDOW, user=USER):
    start, end = window
    pointer = {
        "dataType": data_type,
        "operation": operation,
        "healthUserId": user,
        "intervals": [{"physicalTimeInterval": {"startTime": start, "endTime": end}}],
    }
    [result] = fetcher_for(session, google).fetch_pointer(consented(user), pointer)
    return result


ALL_DAY = ("2026-01-02T00:00:00Z", "2026-01-03T00:00:00Z")


def store(session, points, data_type="steps", user=USER, window=ALL_DAY):
    fetch(session, FakeGoogle(points), "UPSERT", data_type, window, user)


def stored(session, table=ObservationTimeInterval):
    """Every row, as (platform, UTC start, whether it is live)."""
    session.rollback()  # only what was committed counts
    session.expire_all()
    return {
        (
            row.source_platform,
            row.start_ts and row.start_ts.astimezone(dt.UTC).strftime("%H:%M"),
        ): row.deleted_at is None
        for row in session.exec(select(table))
    }


def test_only_the_reading_google_no_longer_returns_is_tombstoned(session):
    watch, phone = interval(*WINDOW), interval(*WINDOW, platform=PHONE)
    store(session, [watch, phone])

    result = fetch(session, FakeGoogle([phone]), "DELETE")

    assert stored(session) == {(WATCH, "09:00"): False, (PHONE, "09:00"): True}
    assert (result.written, result.removed) == (1, 1)


def test_deleting_the_only_reading_tombstones_it(session):
    store(session, [interval(*WINDOW)])

    fetch(session, FakeGoogle([]), "DELETE")

    assert stored(session) == {(WATCH, "09:00"): False}


def test_a_tombstoned_reading_google_still_returns_is_live_again(session):
    phone = interval(*WINDOW, platform=PHONE)
    store(session, [phone])
    fetch(session, FakeGoogle([]), "DELETE")

    fetch(session, FakeGoogle([phone]), "DELETE")

    assert stored(session) == {(PHONE, "09:00"): True}


def test_an_update_tombstones_nothing(session):
    store(session, [interval(*WINDOW)])

    result = fetch(session, FakeGoogle([]), "UPSERT")

    assert stored(session) == {(WATCH, "09:00"): True}
    assert result.removed == 0


@pytest.mark.parametrize(
    "responses",
    [
        [FakeResponse(400, {})],
        [page([interval(*WINDOW, platform=PHONE)], "next"), FakeResponse(400, {})],
    ],
    ids=["first page", "later page"],
)
def test_a_read_that_fails_changes_nothing(session, responses):
    store(session, [interval(*WINDOW)])

    with pytest.raises(FetchError):
        fetch(session, FakeTransport(responses), "DELETE")

    assert stored(session) == {(WATCH, "09:00"): True}


@pytest.mark.parametrize(
    ("start", "end"),
    [
        ("2026-01-02T08:55:00Z", "2026-01-02T09:05:00Z"),
        ("2026-01-02T09:55:00Z", "2026-01-02T10:05:00Z"),
        ("2026-01-02T11:00:00Z", "2026-01-02T12:00:00Z"),
    ],
    ids=["crosses the start", "crosses the end", "outside"],
)
def test_a_reading_not_fully_inside_the_window_stays_live(session, start, end):
    """Google is not asked about all of it, so its absence proves nothing."""
    store(session, [interval(start, end)])

    fetch(session, FakeGoogle([]), "DELETE")

    assert list(stored(session).values()) == [True]


def test_crossing_an_edge_counts_for_a_type_read_without_a_filter_too(session):
    """Its date is in the window, but it has a time, and the time decides."""
    crossing = interval(
        "2026-01-02T08:55:00Z", "2026-01-02T09:05:00Z", field="activeMinutes"
    )
    store(session, [crossing], "active-minutes")

    fetch(session, FakeGoogle([]), "DELETE", "active-minutes")

    assert stored(session) == {(WATCH, "08:55"): True}


def test_a_sleep_ending_with_the_window_is_not_mistaken_for_deleted(session):
    """The filter keeps sleeps that end strictly before its end, so a read of
    exactly the window leaves this one out although Google still has it."""
    night = ("2026-01-01T22:00:00Z", "2026-01-02T06:00:00Z")
    watch = interval(*night, field="sleep")
    phone = interval(*night, field="sleep", platform=PHONE)
    store(session, [watch, phone], "sleep")

    fetch(session, FakeGoogle([phone]), "DELETE", "sleep", night)

    assert stored(session, SessionTimeInterval) == {
        (WATCH, "22:00"): False,
        (PHONE, "22:00"): True,
    }


def test_a_reading_saved_during_the_read_stays_live(session):
    """What Google answered is older than the reading, so cannot speak for it."""
    google = FakeGoogle([])
    google.on_list = lambda: store(session, [interval(*WINDOW)])

    fetch(session, google, "DELETE")

    assert stored(session) == {(WATCH, "09:00"): True}


def test_other_users_and_other_types_are_untouched(session):
    store(session, [interval(*WINDOW)], user=OTHER_USER)
    store(session, [interval(*WINDOW, field="distance")], "distance")

    fetch(session, FakeGoogle([]), "DELETE")

    rows = session.exec(select(ObservationTimeInterval)).all()
    assert [row.deleted_at for row in rows] == [None, None]


def test_an_earlier_tombstone_keeps_its_time(session):
    store(session, [interval(*WINDOW)])
    fetch(session, FakeGoogle([]), "DELETE")
    [first] = [r.deleted_at for r in session.exec(select(ObservationTimeInterval))]

    result = fetch(session, FakeGoogle([]), "DELETE")

    session.expire_all()
    [second] = [r.deleted_at for r in session.exec(select(ObservationTimeInterval))]
    assert first == second
    assert result.removed == 0


def test_deleting_heart_rate_names_the_hours_to_rebuild(session):
    """The deleted sample's hour is rebuilt as well as the remaining one's."""
    gone, kept = sample("2026-01-02T09:10:00Z"), sample("2026-01-02T11:10:00Z")
    window = ("2026-01-02T09:00:00Z", "2026-01-02T12:00:00Z")
    store(session, [gone, kept], "heart-rate")

    result = fetch(session, FakeGoogle([kept]), "DELETE", "heart-rate", window)

    assert stored(session, ObservationSampleTime) == {
        (WATCH, "09:10"): False,
        (WATCH, "11:10"): True,
    }
    assert result.hours == HourSpan(
        dt.datetime(2026, 1, 2, 11), dt.datetime(2026, 1, 2, 14)
    )


def test_more_readings_than_one_statement_holds_are_all_tombstoned(session):
    minutes = [f"2026-01-02T09:{m:02d}:{s:02d}Z" for m in range(20) for s in range(60)]
    store(session, [sample(moment) for moment in minutes], "heart-rate")

    result = fetch(session, FakeGoogle([]), "DELETE", "heart-rate")

    assert result.removed == len(minutes)
    assert not any(stored(session, ObservationSampleTime).values())


def test_a_daily_summary_is_tombstoned_on_the_dates_the_window_touches(session):
    data_type = "daily-resting-heart-rate"
    days = ("2025-12-30T00:00:00Z", "2026-01-08T00:00:00Z")
    store(session, [daily(day) for day in (1, 2, 3)], data_type, window=days)

    fetch(session, FakeGoogle([]), "DELETE", data_type, ALL_DAY)

    session.expire_all()
    rows = session.exec(select(UnknownDataPoint)).all()
    assert {row.civil_date.day: row.deleted_at is None for row in rows} == {
        1: True,
        2: False,
        3: True,
    }


def test_a_dated_reading_the_time_filter_cannot_return_stays_live(session):
    """Steps are read by start time. One stored with only a local date is never
    returned, so its absence proves nothing."""
    all_day = {
        "dataSource": {"platform": WATCH},
        "steps": {
            "interval": {
                "civilStartTime": {"date": {"year": 2026, "month": 1, "day": 2}},
                "civilEndTime": {"date": {"year": 2026, "month": 1, "day": 3}},
            }
        },
    }
    store_unfiltered = FakeTransport([page([all_day])])
    fetch(session, store_unfiltered, "UPSERT", window=ALL_DAY)

    fetch(session, FakeGoogle([]), "DELETE", window=ALL_DAY)

    assert stored(session) == {(WATCH, None): True}


def backfill(session, google, data_type="sleep", window=ALL_DAY):
    """A backfill run when its window ends, as every real one is."""
    start, end = (dt.datetime.fromisoformat(edge) for edge in window)
    return backfill_type(
        fetcher_for(session, google), consented(), data_type, start, end, now=end
    )


def sleep(start, end):
    return interval(start, end, field="sleep")


EVENING = sleep("2026-01-02T18:45:00Z", "2026-01-02T19:30:00Z")
EARLY = sleep("2026-01-02T23:46:00Z", "2026-01-03T04:20:00Z")
MERGED = sleep("2026-01-02T18:46:00Z", "2026-01-03T05:48:00Z")
NIGHT = ("2026-01-02T06:00:00Z", "2026-01-03T06:00:00Z")


def test_a_backfill_drops_the_sleeps_google_merged_into_one(session):
    """Google sends no deletion for them, so only the backfill can notice."""
    backfill(session, FakeGoogle([EVENING, EARLY]), window=NIGHT)

    result = backfill(session, FakeGoogle([MERGED]), window=NIGHT)

    assert stored(session, SessionTimeInterval) == {
        (WATCH, "18:45"): False,
        (WATCH, "23:46"): False,
        (WATCH, "18:46"): True,
    }
    assert (result.written, result.removed) == (1, 2)


def test_a_backfill_over_several_days_drops_a_sleep_that_crosses_midnight(session):
    """A long window is read a day at a time, and most nights cross the edge."""
    days = ("2026-01-01T00:00:00Z", "2026-01-04T00:00:00Z")
    backfill(session, FakeGoogle([EVENING, EARLY]), window=days)

    result = backfill(session, FakeGoogle([MERGED]), window=days)

    assert stored(session, SessionTimeInterval) == {
        (WATCH, "18:45"): False,
        (WATCH, "23:46"): False,
        (WATCH, "18:46"): True,
    }
    assert result.removed == 2


@pytest.mark.parametrize(
    "end",
    ["2026-01-02T05:59:59Z", "2026-01-03T06:00:00Z"],
    ids=["ends before the window", "ends with the window"],
)
def test_a_backfill_keeps_a_sleep_its_read_could_not_return(session, end):
    store(
        session,
        [sleep("2026-01-01T22:00:00Z", end)],
        "sleep",
        window=("2026-01-01T00:00:00Z", "2026-01-04T00:00:00Z"),
    )

    backfill(session, FakeGoogle([]), window=NIGHT)

    assert list(stored(session, SessionTimeInterval).values()) == [True]


def test_a_dropped_sleep_google_returns_again_is_live_again(session):
    backfill(session, FakeGoogle([EVENING]), window=NIGHT)
    backfill(session, FakeGoogle([]), window=NIGHT)
    assert stored(session, SessionTimeInterval) == {(WATCH, "18:45"): False}

    backfill(session, FakeGoogle([EVENING]), window=NIGHT)

    assert stored(session, SessionTimeInterval) == {(WATCH, "18:45"): True}


def test_a_backfill_whose_read_fails_drops_nothing(session):
    backfill(session, FakeGoogle([EVENING]), window=NIGHT)

    with pytest.raises(FetchError):
        backfill(session, FakeTransport([FakeResponse(400, {})]), window=NIGHT)

    assert stored(session, SessionTimeInterval) == {(WATCH, "18:45"): True}


@pytest.mark.parametrize(
    ("data_type", "point", "table"),
    [
        ("steps", interval(*WINDOW), ObservationTimeInterval),
        ("exercise", interval(*WINDOW, field="exercise"), SessionTimeInterval),
        ("heart-rate", sample(WINDOW[0]), ObservationSampleTime),
    ],
)
def test_a_backfill_drops_nothing_but_sleep(session, data_type, point, table):
    """Google stops listing old heart-rate, and never held an imported run."""
    store(session, [point], data_type)

    backfill(session, FakeGoogle([]), data_type)

    assert list(stored(session, table).values()) == [True]


def test_a_long_backfill_keeps_an_old_sleep_google_no_longer_lists(session):
    """Google lists only a few months back, so an old night it leaves out is not
    a deleted one."""
    old = sleep("2026-01-01T22:00:00Z", "2026-01-02T06:00:00Z")
    recent = sleep("2026-03-20T22:00:00Z", "2026-03-21T06:00:00Z")
    window = ("2026-01-01T00:00:00Z", "2026-04-01T00:00:00Z")
    backfill(session, FakeGoogle([old, recent]), window=window)

    result = backfill(session, FakeGoogle([]), window=window)

    session.expire_all()
    rows = session.exec(select(SessionTimeInterval)).all()
    assert {row.civil_date.month: row.deleted_at is None for row in rows} == {
        1: True,
        3: False,
    }
    assert result.removed == 1
