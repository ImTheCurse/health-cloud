"""Constants for turning stored measurements into chart series."""

import datetime as dt
from enum import StrEnum
from typing import Final

from server.models.const import FITBIT_PLATFORM, GOOGLE_HEALTH_PLATFORM


class Resolution(StrEnum):
    """How wide each bucket of a time series is, on the user's local clock."""

    MINUTE = "1m"
    FIVE_MINUTES = "5m"
    TEN_MINUTES = "10m"
    HALF_HOUR = "30m"
    HOUR = "1h"
    DAY = "1d"


class NotMeasured(StrEnum):
    """Why a run has no heart-rate recovery."""

    #: No running cadence in the last minute: the run ended before the session.
    STOPPED_EARLY = "stopped_early"
    #: Running carried on past the end of the session.
    KEPT_RUNNING = "kept_running"
    #: Heart rate at the end was too low for the fall to mean anything.
    LOW_HEART_RATE = "low_heart_rate"
    #: Too few heart-rate samples at the end of the run, or after it.
    NO_HEART_RATE = "no_heart_rate"


class NoDrift(StrEnum):
    """Why a long run has no heart-rate drift."""

    #: Too much of it was not spent running.
    WALK_BREAKS = "walk_breaks"
    #: Pace changed too much for the halves to be compared.
    UNEVEN_PACE = "uneven_pace"
    #: Too few minutes have both a distance and heart-rate samples.
    MISSING_DATA = "missing_data"


#: The width of each resolution in minutes.
RESOLUTION_MINUTES: Final[dict[Resolution, int]] = {
    Resolution.MINUTE: 1,
    Resolution.FIVE_MINUTES: 5,
    Resolution.TEN_MINUTES: 10,
    Resolution.HALF_HOUR: 30,
    Resolution.HOUR: 60,
    Resolution.DAY: 24 * 60,
}

#: The longest range, in days, one request may ask for at each resolution. Keeps
#: a response to a few thousand buckets: two days of minutes is 2,880.
MAX_DAYS: Final[dict[Resolution, int]] = {
    Resolution.MINUTE: 2,
    Resolution.FIVE_MINUTES: 7,
    Resolution.TEN_MINUTES: 14,
    Resolution.HALF_HOUR: 31,
    Resolution.HOUR: 92,
    Resolution.DAY: 366,
}

#: Resolutions the hourly summaries can serve. Anything finer reads samples.
ROLLED_UP_RESOLUTIONS: Final = frozenset({Resolution.HOUR, Resolution.DAY})

#: The longest range for a route with no resolution: one entry per day or less.
MAX_RANGE_DAYS: Final = 366

#: Sources a read keeps. Steps, distance and exercise arrive from more than one
#: platform with overlapping windows, so summing every source counts the same
#: activity twice. ``GOOGLE_HEALTH`` is a total Google already deduplicated.
READ_PLATFORMS: Final[tuple[str, ...]] = (FITBIT_PLATFORM, GOOGLE_HEALTH_PLATFORM)

#: Decimal places kept on an average. Enough to draw, not enough to imply a
#: precision the sensor does not have.
AVERAGE_PLACES: Final = 1

#: Millimetres in a metre. Google states distance and height in millimetres.
MILLIMETERS_PER_METER: Final = 1000

#: Sleep summary fields, as Google names them, and the names the API returns.
SLEEP_SUMMARY_FIELDS: Final[dict[str, str]] = {
    "minutes_asleep": "minutesAsleep",
    "minutes_awake": "minutesAwake",
    "minutes_in_sleep_period": "minutesInSleepPeriod",
    "minutes_to_fall_asleep": "minutesToFallAsleep",
    "minutes_after_wakeup": "minutesAfterWakeUp",
}

#: Exercise ``metricsSummary`` fields that are plain numbers, and the names the
#: API returns.
EXERCISE_METRICS: Final[dict[str, str]] = {
    "average_heart_rate_bpm": "averageHeartRateBeatsPerMinute",
    "calories_kcal": "caloriesKcal",
    "steps": "steps",
    "active_zone_minutes": "activeZoneMinutes",
    "average_pace_seconds_per_meter": "averagePaceSecondsPerMeter",
}

#: Exercise heart-rate zone durations, keyed by the zone name the API returns.
EXERCISE_ZONE_DURATIONS: Final[dict[str, str]] = {
    "LIGHT": "lightTime",
    "MODERATE": "moderateTime",
    "VIGOROUS": "vigorousTime",
    "PEAK": "peakTime",
}

#: Google's exercise type for a run.
RUNNING: Final = "RUNNING"

#: Steps a minute that count as running. Walking is about 100, running about 150.
RUNNING_CADENCE: Final = 130

#: How long before the stop the last minute of running may end. Steps arrive in
#: one-minute windows, so the minute a run stops in is only partly running.
CADENCE_SLACK: Final = dt.timedelta(seconds=60)

#: The lowest heart rate at the end of a run that recovery is measured from. The
#: fall depends on where it starts, so an easy finish is not comparable.
MIN_END_BPM: Final = 130

#: Seconds of heart rate averaged into each reading, and the fewest samples a
#: reading needs. Single wrist samples are noisy.
RECOVERY_WINDOW_SECONDS: Final = 15
MIN_RECOVERY_SAMPLES: Final = 3

#: The recovery curve's extent, in seconds from the stop.
CURVE_START_SECONDS: Final = -60
CURVE_END_SECONDS: Final = 180

#: The shortest run drift is measured on. Over less, it is lost in the noise.
MIN_DRIFT_RUN: Final = dt.timedelta(minutes=45)

#: Left out at the start of a run, while heart rate is still rising.
DRIFT_WARM_UP: Final = dt.timedelta(minutes=10)

#: The share of a run, after the warm-up, that has to be spent running, and the
#: share of those minutes that needs heart rate.
MIN_RUNNING_SHARE: Final = 0.9

#: The fewest heart-rate samples a minute needs to have a mean.
MIN_MINUTE_SAMPLES: Final = 3

#: The most pace may vary: its standard deviation over its mean.
MAX_PACE_VARIATION: Final = 0.1

#: Minutes averaged into each point of the drift curve, and the fewest a point
#: needs. A point per minute is too noisy to read.
DRIFT_POINT_MINUTES: Final = 5
MIN_DRIFT_POINT_MINUTES: Final = 3
