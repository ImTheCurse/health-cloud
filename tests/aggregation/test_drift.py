"""Heart-rate drift: which long runs can be measured, and what they give."""

import datetime as dt

import pytest

from server.aggregation.const import NoDrift
from server.aggregation.drift import DriftAggregator
from tests.aggregation.fakes import reader_over, row

START = dt.datetime(2026, 10, 30, 8)
DAY = START.date()
RUN, WALK = 150, 100
#: After a 10-minute warm-up, a 60-minute run splits at minute 35.
HALF = 35


def at(minute):
    return START + dt.timedelta(minutes=minute)


def measure(
    minutes=60,
    *,
    steps=lambda minute: RUN,
    speed=lambda minute: 160,
    bpm=lambda minute: 150 if minute < HALF else 165,
    kind="RUNNING",
    start=START,
):
    """The runs found, from per-minute steps, metres and heart rate."""
    shift = start - START
    windows = range(minutes)
    reader = reader_over(
        exercise=[row(start, minutes=minutes, value={"exerciseType": kind})],
        steps=[row(at(m) + shift, minutes=1, numeric=steps(m)) for m in windows],
        distance=[
            row(at(m) + shift, minutes=1, numeric=speed(m) * 1000)
            for m in windows
            if speed(m)
        ],
        heart_rate=[
            row(at(m) + shift + dt.timedelta(seconds=s), numeric=bpm(m))
            for m in windows
            if bpm(m)
            for s in range(0, 60, 10)
        ],
    )
    return DriftAggregator(reader).runs(DAY, DAY + dt.timedelta(days=1))


def test_a_higher_heart_rate_at_the_same_pace_is_drift():
    [found] = measure()

    assert found.drift_percent == 10
    assert (found.first.bpm, found.second.bpm) == (150, 165)
    assert found.half_at_minute == HALF
    assert found.reason is None


def test_slowing_at_the_same_heart_rate_is_drift_too():
    [found] = measure(
        bpm=lambda m: 150, speed=lambda m: 160 if m < HALF else 152
    )

    assert found.drift_percent == pytest.approx(5.3, abs=0.05)
    assert found.first.pace_minutes_per_km == 6.25


def test_a_steady_run_has_none():
    [found] = measure(bpm=lambda m: 150)

    assert found.drift_percent == 0


def test_the_warm_up_is_left_out():
    [found] = measure(bpm=lambda m: 90 if m < 10 else 150)

    assert found.drift_percent == 0


@pytest.mark.parametrize(("minutes", "count"), [(44, 0), (45, 1)])
def test_only_long_runs_are_listed(minutes, count):
    assert len(measure(minutes)) == count


def test_only_runs_are_listed():
    assert measure(kind="WALKING") == []


def test_a_short_walk_break_is_left_out_of_the_average():
    """Three minutes of fifty: the walked minutes would read as heavy drift."""
    walked = range(40, 43)
    [found] = measure(
        steps=lambda m: WALK if m in walked else RUN,
        speed=lambda m: 80 if m in walked else 160,
        bpm=lambda m: 150,
    )

    assert found.drift_percent == 0


def test_a_run_with_long_walk_breaks_is_not_measured():
    [found] = measure(steps=lambda m: WALK if 20 <= m < 30 else RUN)

    assert found.reason is NoDrift.WALK_BREAKS
    assert (found.drift_percent, found.curve) == (None, [])


def test_standing_still_counts_as_not_running():
    """No distance row at all is recorded for a minute spent standing."""
    [found] = measure(speed=lambda m: 0 if 20 <= m < 30 else 160)

    assert found.reason is NoDrift.WALK_BREAKS


def test_an_uneven_pace_is_not_measured():
    [found] = measure(speed=lambda m: 130 if m % 2 else 190)

    assert found.reason is NoDrift.UNEVEN_PACE


@pytest.mark.parametrize(
    "missing", [{"bpm": lambda m: 0}, {"speed": lambda m: 0}]
)
def test_missing_data_is_not_measured(missing):
    [found] = measure(**missing)

    assert found.reason is NoDrift.MISSING_DATA


def test_the_curve_is_a_point_per_five_minutes_against_the_first_half():
    [found] = measure()

    assert [p.minute for p in found.curve] == [12.5 + 5 * i for i in range(10)]
    assert [p.percent for p in found.curve] == [0] * 5 + [10] * 5


def test_a_run_past_midnight_is_read_whole():
    [found] = measure(start=dt.datetime(2026, 10, 30, 23, 30))

    assert (found.date, found.drift_percent) == (DAY, 10)
