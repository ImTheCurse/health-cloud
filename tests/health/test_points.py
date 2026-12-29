"""Deciding what a payload is, and turning it into a row.

The routing design lives or dies here: a data type Google adds tomorrow must land
somewhere sensible rather than crashing, and a type we do know must land in the
right table with its times intact.
"""

import datetime as dt
from decimal import Decimal

import pytest

from server.health.points import build, classify, measurement_of, record_id_of
from server.models.const import SegmentType, TimeStructure
from server.models.datapoint import (
    ObservationSampleTime,
    ObservationTimeInterval,
    SessionTimeInterval,
    UnknownDataPoint,
)
from tests.google_data import (
    all_day_point,
    heart_rate_point,
    interval_point,
    live_daily_summary_point,
    live_interval_point,
    live_respiratory_summary_point,
    sample_point,
    session_point,
    unrecognisable_point,
)
from tests.google_webhook import FAKE_HEALTH_USER_ID

FETCHED = dt.datetime(2026, 1, 3, 12, 0, tzinfo=dt.UTC)


def row_for(point, data_type):
    return build(
        point,
        health_user_id=FAKE_HEALTH_USER_ID,
        data_type=data_type,
        fetched_at=FETCHED,
    )


# --- finding the measurement ---


def test_the_measurement_is_found_by_elimination():
    """By name would need a list of 29 types; by elimination needs nothing."""
    key, payload = measurement_of(interval_point("steps"))

    assert key == "steps"
    assert "count" in payload


def test_an_unheard_of_type_still_yields_its_payload():
    key, payload = measurement_of(unrecognisable_point("brand_new_type"))

    assert key == "brand_new_type"
    assert payload == {"somethingNew": {"weCannotParse": True}}


# --- classification ---


def test_an_interval_payload_is_an_interval():
    _, payload = measurement_of(interval_point("steps"))

    assert classify("steps", payload) is TimeStructure.INTERVAL


def test_a_sample_payload_is_a_sample():
    _, payload = measurement_of(sample_point("weight"))

    assert classify("weight", payload) is TimeStructure.SAMPLE


def test_a_sample_is_identified_without_the_seed_table():
    """``sampleTime`` is unambiguous, so an unseeded type is still classified."""
    _, payload = measurement_of(sample_point("brand_new_vital"))

    assert classify("brand_new_vital", payload) is TimeStructure.SAMPLE


def test_a_session_is_identified_by_its_segments():
    """Sessions and intervals are field-identical; sub-intervals give it away."""
    _, payload = measurement_of(session_point())

    assert classify("totally_unseeded", payload) is TimeStructure.SESSION


def test_a_segmentless_session_falls_back_to_the_seed_table():
    """The one case the payload cannot decide, so the seed has to."""
    _, payload = measurement_of(session_point(with_stages=False))

    assert classify("sleep", payload) is TimeStructure.SESSION
    assert classify("unseeded", payload) is TimeStructure.INTERVAL


def test_an_unrecognisable_shape_is_unknown_not_an_error():
    """Google adding a type must be a row, not an exception on a live fetch."""
    _, payload = measurement_of(unrecognisable_point())

    assert classify("brand_new_type", payload) is TimeStructure.UNKNOWN


# --- which table ---


@pytest.mark.parametrize(
    "point, data_type, table",
    [
        (interval_point("steps"), "steps", ObservationTimeInterval),
        (sample_point("weight"), "weight", ObservationSampleTime),
        (heart_rate_point(), "heart_rate", ObservationSampleTime),
        (session_point(), "sleep", SessionTimeInterval),
        (unrecognisable_point(), "brand_new_type", UnknownDataPoint),
    ],
)
def test_each_shape_goes_to_its_own_table(point, data_type, table):
    row, _ = row_for(point, data_type)

    assert isinstance(row, table)


# --- times ---


def test_an_interval_keeps_utc_and_local_side_by_side():
    row, _ = row_for(interval_point("steps"), "steps")

    assert row.start_ts == dt.datetime(2026, 1, 2, 9, 0, tzinfo=dt.UTC)
    assert row.end_ts == dt.datetime(2026, 1, 2, 10, 0, tzinfo=dt.UTC)
    # 09:00Z at -4h is 05:00 on the user's clock, with no zone attached.
    assert row.local_start == dt.datetime(2026, 1, 2, 5, 0)
    assert row.local_start.tzinfo is None


def test_the_civil_date_is_the_local_day_not_the_utc_one():
    """ "My Tuesday" means Tuesday where the user was standing.

    A 23:00Z reading at -5h happened on the previous local day, and a dashboard
    grouping on the UTC date would file it under the wrong one.
    """
    point = interval_point("steps")
    point["steps"]["interval"]["startTime"] = "2026-01-02T23:00:00Z"
    point["steps"]["interval"]["startUtcOffset"] = "-18000s"

    row, _ = row_for(point, "steps")

    assert row.start_ts.date() == dt.date(2026, 1, 2)
    assert row.civil_date == dt.date(2026, 1, 2)
    assert row.local_start == dt.datetime(2026, 1, 2, 18, 0)


def test_a_sample_puts_the_instant_at_both_ends():
    """So "between two times" is one query shape across all three tables."""
    row, _ = row_for(sample_point("weight"), "weight")

    assert row.start_ts == row.end_ts == dt.datetime(2026, 1, 2, 7, 30, tzinfo=dt.UTC)


def test_a_sample_keeps_the_local_time_at_both_ends():
    """Taken from the offset when Google sends no local time of its own."""
    row, _ = row_for(
        {
            "weight": {
                "sampleTime": {
                    "physicalTime": "2026-01-02T07:30:00Z",
                    "utcOffset": "7200s",
                }
            }
        },
        "weight",
    )

    assert row.local_start == row.local_end == dt.datetime(2026, 1, 2, 9, 30)


def civil(day, hour):
    return {
        "date": {"year": 2026, "month": 1, "day": day},
        "time": {"hours": hour},
    }


def test_googles_own_local_time_is_preferred_for_a_sample():
    row, _ = row_for(
        {
            "weight": {
                "sampleTime": {
                    "physicalTime": "2026-01-02T07:30:00Z",
                    "utcOffset": "7200s",
                    "civilTime": civil(3, 4),
                }
            }
        },
        "weight",
    )

    assert row.local_start == row.local_end == dt.datetime(2026, 1, 3, 4, 0)


def test_the_end_of_an_interval_has_an_offset_of_its_own():
    """It differs from the start's across a clock change or a flight."""
    row, _ = row_for(
        {
            "steps": {
                "interval": {
                    "startTime": "2026-01-02T09:00:00Z",
                    "startUtcOffset": "7200s",
                    "endTime": "2026-01-02T10:00:00Z",
                    "endUtcOffset": "10800s",
                }
            }
        },
        "steps",
    )

    assert row.local_start == dt.datetime(2026, 1, 2, 11, 0)
    assert row.local_end == dt.datetime(2026, 1, 2, 13, 0)


def test_googles_own_local_time_is_preferred_for_the_end_of_an_interval():
    row, _ = row_for(
        {
            "steps": {
                "interval": {
                    "endTime": "2026-01-02T10:00:00Z",
                    "endUtcOffset": "7200s",
                    "civilEndTime": civil(3, 4),
                }
            }
        },
        "steps",
    )

    assert row.local_end == dt.datetime(2026, 1, 3, 4, 0)


def test_a_point_with_only_a_local_end_is_dated_by_it():
    point = {
        "dataSource": {"platform": "FITBIT"},
        "steps": {"interval": {"civilEndTime": civil(3, 4)}},
    }

    row, _ = row_for(point, "steps")

    assert row.civil_date == dt.date(2026, 1, 3)


def test_a_full_day_activity_has_no_physical_interval():
    """Which is why the UTC columns are nullable and the civil ones carry it."""
    row, _ = row_for(all_day_point(), "active_minutes")

    assert row.start_ts is None
    assert row.local_start == dt.datetime(2026, 1, 2, 0, 0)
    assert row.civil_date == dt.date(2026, 1, 2)


# --- values ---


def test_an_int64_in_a_string_becomes_a_number():
    row, _ = row_for(interval_point("steps", count="4210"), "steps")

    assert row.value_numeric == Decimal(4210)
    assert row.value_unit == "count"


def test_a_quantity_object_keeps_its_unit():
    row, _ = row_for(sample_point("weight", value=81.4, unit="kg"), "weight")

    assert row.value_numeric == Decimal("81.4")
    assert row.value_unit == "kg"


def test_a_bare_number_takes_its_field_name_as_the_unit():
    row, _ = row_for(heart_rate_point(bpm=72), "heart_rate")

    assert row.value_numeric == Decimal(72)
    assert row.value_unit == "beatsPerMinute"


def test_a_composite_payload_has_no_single_number():
    """A sleep session is not a number, and inventing one would be a lie."""
    row, _ = row_for(session_point(), "sleep")

    assert row.value_numeric is None
    assert row.value["type"] == "STAGES"


# --- raw, and identity ---


def test_the_whole_datapoint_is_kept():
    """The column that makes a modelling mistake fixable from our own database."""
    point = interval_point("steps")

    row, _ = row_for(point, "steps")

    assert row.raw == point


def test_even_an_unrecognisable_point_keeps_its_payload():
    point = unrecognisable_point()

    row, _ = row_for(point, "brand_new_type")

    assert row.raw == point
    assert row.value == {"somethingNew": {"weCannotParse": True}}


def test_a_row_says_whose_it_is_and_when_it_was_fetched():
    row, _ = row_for(interval_point("steps"), "steps")

    assert row.health_user_id == FAKE_HEALTH_USER_ID
    assert row.data_type == "steps"
    assert row.fetched_at == FETCHED


def test_a_sleep_without_stages_is_still_stored_as_a_session():
    """Only its type says so, so the type has to reach the classification."""
    row, _ = row_for(session_point(with_stages=False), "sleep")

    assert isinstance(row, SessionTimeInterval)


def test_the_record_id_is_the_tail_of_the_resource_name():
    assert record_id_of(interval_point(record_id="abc123")) == "abc123"


def test_a_name_that_is_only_an_id_is_the_record_id():
    assert record_id_of({"name": "abc123", "steps": {}}) == "abc123"


#: Its keys are out of order on purpose: the order must not change the id.
SOURCE = {
    "platform": "FITBIT",
    "device": {"manufacturer": "Fitbit", "displayName": "Watch"},
}
NINE_TO_TEN = {
    "startTime": "2026-01-02T09:00:00Z",
    "endTime": "2026-01-02T10:00:00Z",
}


@pytest.mark.parametrize(
    ("point", "record_id"),
    [
        (
            {"dataSource": SOURCE, "steps": {"interval": NINE_TO_TEN}},
            "d-c091e9b9175f4d5a6321f54381b530a4",
        ),
        (
            {"steps": {"interval": NINE_TO_TEN}},
            "d-6ce3af03005b067fd39ae7e86f51aae1",
        ),
        (
            {"dataSource": SOURCE, "steps": {"interval": {}}},
            "d-3b3ce37b68e475ed8338cec07e8e3c33",
        ),
        (
            {
                "dataSource": SOURCE,
                "weight": {"sampleTime": {"physicalTime": "2026-01-02T07:30:00Z"}},
            },
            "d-d0681aeac5c8a99f6eb9dd2fa49e63eb",
        ),
        (
            {"dataSource": SOURCE, "weight": {"sampleTime": {}}},
            "d-008d53873d7f5e66e9e7d0fa39c1303f",
        ),
        (
            {
                "dataSource": SOURCE,
                "dailyRestingHeartRate": {"date": {"year": 2026, "month": 1, "day": 2}},
            },
            "d-85e1c522652b611370059dfa243b5fd5",
        ),
    ],
    ids=["interval", "no source", "no times", "sample", "no moment", "daily"],
)
def test_a_derived_id_never_changes(point, record_id):
    """Rows already stored are found by it. If it came out differently, every
    re-fetched reading would be inserted again beside the one it repeats."""
    assert record_id_of(point) == record_id


def test_a_real_point_has_no_name_so_the_id_is_derived():
    """Verified against the live API: a real point carries no identifier at all.

    The reference describes a ``name``; the API does not send one. So the id comes
    from the window and the source instead.
    """
    point = live_interval_point()

    assert "name" not in point
    assert record_id_of(point).startswith("d-")


def test_a_derived_id_survives_a_correction_to_the_value():
    """The property the whole upsert design rests on. Keying on the value would
    make a correction look like a new record and insert a second row beside the one
    it was meant to replace."""
    original = live_interval_point(count="412")
    corrected = live_interval_point(count="999")

    assert record_id_of(original) == record_id_of(corrected)


def full_day(day, minutes=30):
    """An activity Google dates by the user's calendar alone."""
    return {
        "dataSource": SOURCE,
        "activeMinutes": {
            "interval": {
                "civilStartTime": civil(day, 0),
                "civilEndTime": civil(day + 1, 0),
            },
            "minutes": minutes,
        },
    }


def test_full_day_activities_on_different_days_are_different_records():
    """They have no exact times to tell them apart, only local ones."""
    assert record_id_of(full_day(2)) != record_id_of(full_day(3))


def test_correcting_a_full_day_activity_keeps_the_same_id():
    assert record_id_of(full_day(2, 30)) == record_id_of(full_day(2, 45))


@pytest.mark.parametrize("edge", ["civilStartTime", "civilEndTime"])
def test_either_local_time_tells_full_day_activities_apart(edge):
    def dated(day):
        return {
            "dataSource": SOURCE,
            "activeMinutes": {"interval": {edge: civil(day, 0)}},
        }

    assert record_id_of(dated(2)) != record_id_of(dated(3))


@pytest.mark.parametrize(
    "exact",
    [
        NINE_TO_TEN,
        {"startTime": NINE_TO_TEN["startTime"]},
        {"endTime": NINE_TO_TEN["endTime"]},
    ],
    ids=["both", "start only", "end only"],
)
def test_a_local_time_does_not_change_the_id_of_a_reading_with_an_exact_one(exact):
    """Such rows are already stored under an id made without it."""
    local = {"civilStartTime": civil(2, 11), "civilEndTime": civil(2, 12)}

    assert record_id_of(
        {"dataSource": SOURCE, "steps": {"interval": exact | local}}
    ) == record_id_of({"dataSource": SOURCE, "steps": {"interval": exact}})


def test_a_different_window_is_a_different_record():
    assert record_id_of(live_interval_point(start_hour=9)) != record_id_of(
        live_interval_point(start_hour=11)
    )


def test_a_name_with_an_empty_id_is_derived_instead():
    """Every live ``respiratory-rate-sleep-summary`` point carries the same name,
    ending in an empty id. Taking that name as the id put every night on one row."""
    first = live_respiratory_summary_point(day=2)
    second = live_respiratory_summary_point(day=3)

    assert record_id_of(first).startswith("d-")
    assert record_id_of(first) != record_id_of(second)


def test_the_recording_platform_is_kept_in_plaintext_structure():
    """Reads filter on it, so it cannot live only inside the encrypted ``raw``."""
    row, _ = row_for(live_respiratory_summary_point(), "respiratory-rate-sleep-summary")

    assert row.source_platform == "FITBIT"


def test_a_point_without_a_platform_has_none():
    row, _ = row_for(heart_rate_point(), "heart-rate")

    assert row.source_platform is None


def test_a_point_with_nothing_to_identify_it_is_refused():
    """Without an identity every point of a type would collapse onto one row, so
    this fails loudly rather than writing a row keyed on nothing."""
    with pytest.raises(ValueError, match="neither a name nor"):
        record_id_of({"steps": {}})


def test_the_real_nested_civil_time_is_read():
    """The flat-object parser returned None for every real payload, and the local
    columns silently fell back to deriving from the offset -- same answer by luck,
    and no error either way."""
    row, _ = row_for(live_interval_point(start_hour=9), "steps")

    assert row.local_start == dt.datetime(2026, 1, 2, 5, 0)
    assert row.civil_date == dt.date(2026, 1, 2)


def test_a_real_point_still_routes_and_values_correctly():
    row, _ = row_for(live_interval_point(count="412"), "steps")

    assert isinstance(row, ObservationTimeInterval)
    assert row.value_numeric == Decimal(412)
    assert row.start_ts == dt.datetime(2026, 1, 2, 9, 0, tzinfo=dt.UTC)


# --- segments ---


def test_a_session_yields_its_stages():
    _, segments = row_for(session_point(), "sleep")

    assert [s.label for s in segments] == ["LIGHT", "DEEP", "AWAKE"]


def test_short_awakenings_are_stages_too():
    """Google puts them in a separate array; both are sleep stages."""
    _, segments = row_for(session_point(), "sleep")

    assert all(s.segment_type == SegmentType.SLEEP_STAGE for s in segments)


def test_a_segment_carries_its_own_window():
    _, segments = row_for(session_point(), "sleep")

    first = segments[0]
    assert first.start_ts == dt.datetime(2026, 1, 1, 22, 0, tzinfo=dt.UTC)
    assert first.end_ts == dt.datetime(2026, 1, 1, 23, 30, tzinfo=dt.UTC)
    assert first.local_start == dt.datetime(2026, 1, 1, 18, 0)


def test_only_sessions_produce_segments():
    _, segments = row_for(interval_point("steps"), "steps")

    assert segments == []


def test_a_sample_with_a_list_of_events_has_no_segments():
    """A segment belongs to a row in the session table, and a sample has none."""
    point = sample_point("weight")
    point["weight"]["events"] = [{"type": "START"}]

    _, segments = row_for(point, "weight")

    assert segments == []


def test_an_unreadable_part_of_a_session_does_not_hide_the_rest():
    _, segments = row_for(
        {
            "exercise": {
                "interval": NINE_TO_TEN,
                "splits": ["unreadable", {"type": "MANUAL"}],
                "events": [{"type": "STOP"}],
            }
        },
        "exercise",
    )

    assert [(s.segment_type, s.label) for s in segments] == [
        (SegmentType.SPLIT_SUMMARY, "MANUAL"),
        (SegmentType.EXERCISE_EVENT, "STOP"),
    ]


@pytest.mark.parametrize("nested", [True, False], ids=["nested", "direct"])
def test_a_segments_times_are_read_wherever_google_puts_them(nested):
    times = {
        "startTime": "2026-01-02T09:00:00Z",
        "startUtcOffset": "7200s",
        "endTime": "2026-01-02T09:30:00Z",
        "endUtcOffset": "10800s",
    }
    split = {"interval": times} if nested else times
    point = {"exercise": {"interval": NINE_TO_TEN, "splits": [split]}}

    _, [segment] = row_for(point, "exercise")

    assert segment.start_ts == dt.datetime(2026, 1, 2, 9, 0, tzinfo=dt.UTC)
    assert segment.end_ts == dt.datetime(2026, 1, 2, 9, 30, tzinfo=dt.UTC)
    assert segment.local_start == dt.datetime(2026, 1, 2, 11, 0)
    assert segment.local_end == dt.datetime(2026, 1, 2, 12, 30)
    assert segment.value == split


def test_a_segments_label_is_text_or_nothing():
    point = {"exercise": {"interval": NINE_TO_TEN, "events": [{"type": 7}]}}

    _, [segment] = row_for(point, "exercise")

    assert segment.label is None


def test_a_segment_belongs_to_no_session_until_its_session_is_stored():
    _, segments = row_for(session_point(), "sleep")

    assert {segment.session_id for segment in segments} == {0}


# --- the fourth shape ---


def test_a_daily_summary_lands_in_the_catch_all():
    """Neither an interval nor a sample: the catch-all keeps the payload with no
    schema guessed for it."""
    row, _ = row_for(live_daily_summary_point(), "daily-resting-heart-rate")

    assert isinstance(row, UnknownDataPoint)


def test_a_daily_summary_still_gets_a_date():
    """Without this the row is safe but opaque -- no start_ts, no civil_date, so
    nothing can ask "what was my resting heart rate on Tuesday"."""
    row, _ = row_for(live_daily_summary_point(), "daily-resting-heart-rate")

    assert row.civil_date == dt.date(2026, 1, 2)
    assert row.start_ts is None


def test_a_daily_summary_keeps_its_number():
    row, _ = row_for(live_daily_summary_point(), "daily-resting-heart-rate")

    assert row.value_numeric == Decimal(58)
    assert row.value_unit == "beatsPerMinute"


def test_daily_summaries_on_different_dates_have_different_ids():
    earlier = live_daily_summary_point()
    later = live_daily_summary_point()
    later["dailyRestingHeartRate"]["date"]["day"] = 3

    earlier_row, _ = row_for(earlier, "daily-resting-heart-rate")
    later_row, _ = row_for(later, "daily-resting-heart-rate")

    assert earlier_row.record_id != later_row.record_id


def test_correcting_a_daily_value_keeps_the_same_id():
    earlier = live_daily_summary_point()
    corrected = live_daily_summary_point()
    corrected["dailyRestingHeartRate"]["beatsPerMinute"] = 61

    earlier_row, _ = row_for(earlier, "daily-resting-heart-rate")
    corrected_row, _ = row_for(corrected, "daily-resting-heart-rate")

    assert earlier_row.record_id == corrected_row.record_id
