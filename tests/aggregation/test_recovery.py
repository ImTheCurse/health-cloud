"""Heart-rate recovery: which runs can be measured, and the falls they give."""

import datetime as dt

import pytest

from server.aggregation.const import NotMeasured
from server.aggregation.recovery import RecoveryAggregator
from tests.aggregation.fakes import reader_over, row

DAY = dt.date(2026, 10, 30)
STOP = dt.datetime(2026, 10, 30, 8)
NEXT = DAY + dt.timedelta(days=1)

RUN, WALK = 150, 100


def seconds(offset):
    return STOP + dt.timedelta(seconds=offset)


def run(kind="RUNNING", stop_event=None, end=STOP):
    value = {"exerciseType": kind}
    if stop_event:
        value["exerciseEvents"] = [
            {"exerciseEventType": "START", "eventTime": "2026-10-30T07:30:00Z"},
            {"exerciseEventType": "STOP", "eventTime": stop_event.isoformat() + "Z"},
        ]
    return row(end - dt.timedelta(minutes=30), local_end=end, value=value)


def cadence(*counts, first=-120):
    """Consecutive one-minute step windows, the first starting at ``first``."""
    return [
        row(seconds(first + 60 * i), minutes=1, numeric=count)
        for i, count in enumerate(counts)
    ]


def heart(at_end=170, at_60=150, at_120=130, skip=()):
    """A sample every 3 seconds, level around each of the three readings."""
    samples = []
    for offset in range(-60, 180, 3):
        if any(low <= offset <= high for low, high in skip):
            continue
        bpm = at_end if offset <= 0 else at_60 if offset <= 90 else at_120
        samples.append(row(seconds(offset), numeric=bpm))
    return samples


def measure(session=None, steps=None, heart_rate=None):
    reader = reader_over(
        exercise=[session or run()],
        steps=cadence(RUN, RUN, WALK, WALK) if steps is None else steps,
        heart_rate=heart() if heart_rate is None else heart_rate,
    )
    [found] = RecoveryAggregator(reader).runs(DAY, NEXT)
    return found


def test_the_falls_are_measured_from_the_heart_rate_at_the_stop():
    found = measure()

    assert (found.end_bpm, found.hrr60, found.hrr120) == (170, 20, 40)
    assert found.reason is None
    assert found.date == DAY


def test_each_reading_is_a_mean_not_a_single_sample():
    samples = heart()
    noisy = [
        row(s.local_start, numeric=float(s.value_numeric) + (6 if i % 2 else -6))
        for i, s in enumerate(samples)
    ]

    assert measure(heart_rate=noisy).hrr60 == pytest.approx(20, abs=4)


def test_the_curve_runs_from_a_minute_before_to_three_after():
    curve = measure().curve

    assert (curve[0].seconds, curve[-1].seconds) == (-60, 177)


def test_the_stop_event_beats_the_end_of_the_session():
    late_end = run(stop_event=STOP, end=seconds(100))

    assert measure(late_end).hrr60 == 20


def test_a_stop_partway_through_a_minute_is_still_measured():
    """The minute holding the stop is part running, part walking."""
    assert measure(steps=cadence(RUN, RUN, 120, WALK, first=-150)).hrr60 == 20


def test_standing_still_afterwards_is_measured():
    assert measure(steps=cadence(RUN, RUN)).hrr60 == 20


def test_a_run_that_ended_before_its_session_is_not_measured():
    found = measure(steps=cadence(RUN, WALK, WALK, WALK, first=-181))

    assert found.reason is NotMeasured.STOPPED_EARLY
    assert found.curve == []


def test_a_run_with_no_steps_is_not_measured():
    assert measure(steps=[]).reason is NotMeasured.STOPPED_EARLY


def test_jogging_on_is_not_measured():
    found = measure(steps=cadence(RUN, RUN, RUN, WALK))

    assert found.reason is NotMeasured.KEPT_RUNNING


def test_jogging_in_the_second_minute_loses_only_the_second_reading():
    found = measure(steps=cadence(RUN, RUN, WALK, RUN))

    assert (found.hrr60, found.hrr120, found.reason) == (20, None, None)


def test_a_gap_at_one_reading_keeps_the_other():
    assert measure(heart_rate=heart(skip=[(110, 130)])).hrr60 == 20
    found = measure(heart_rate=heart(skip=[(50, 70)]))
    assert (found.hrr60, found.hrr120) == (None, 40)


@pytest.mark.parametrize("gap", [(-15, 0), (50, 130)])
def test_too_few_samples_is_not_measured(gap):
    found = measure(heart_rate=heart(skip=[gap]))

    assert found.reason is NotMeasured.NO_HEART_RATE


@pytest.mark.parametrize(
    ("end_bpm", "reason"), [(129, NotMeasured.LOW_HEART_RATE), (130, None)]
)
def test_an_easy_finish_is_not_measured(end_bpm, reason):
    found = measure(heart_rate=heart(at_end=end_bpm, at_60=110, at_120=100))

    assert found.end_bpm == end_bpm
    assert found.reason is reason


def test_only_runs_are_measured():
    reader = reader_over(exercise=[run("WALKING")])

    assert RecoveryAggregator(reader).runs(DAY, NEXT) == []


def test_a_run_ending_at_midnight_reads_both_dates():
    """The recovery after it falls on the next civil date."""
    midnight = dt.datetime(2026, 10, 31)
    shift = midnight - STOP

    def moved(rows):
        return [
            row(r.local_start + shift, local_end=r.local_end + shift, numeric=r.value_numeric)
            for r in rows
        ]

    found = measure(
        run(end=midnight), moved(cadence(RUN, RUN, WALK, WALK)), moved(heart())
    )

    assert (found.date, found.hrr60, found.hrr120) == (DAY, 20, 40)
