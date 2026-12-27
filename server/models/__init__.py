"""SQLModel table definitions.

Every model must be imported here so ``SQLModel.metadata`` sees it before
``create_all()`` runs.

- ``users``                       healthUserId, encrypted tokens, consent times
- ``raw_notifications``           append-only audit log of webhook deliveries
- ``observation_time_intervals``  measurements accumulated over a window
- ``observation_sample_times``    measurements taken at an instant
- ``session_time_intervals``      windows bundling metrics and sub-intervals
- ``session_segments``            a session's sub-intervals: stages, laps, events
- ``unknown_data_points``         anything whose time structure is unrecognised
- ``heart_rate_hours``            hourly heart-rate summaries, rebuilt from samples
- ``avatars``                     a copy of the Google account picture
- ``profiles``                    the birth year and sex a user gave

The three measurement tables mirror Google's three time structures rather than
its data type names; see ``server.models.datapoint``.
"""

from server.models.avatar import Avatar
from server.models.datapoint import (
    DataPointBase,
    ObservationSampleTime,
    ObservationTimeInterval,
    SessionSegment,
    SessionTimeInterval,
    UnknownDataPoint,
)
from server.models.notification import RawNotification
from server.models.profile import Profile
from server.models.rollup import HeartRateHour
from server.models.user import User

__all__ = [
    "Avatar",
    "DataPointBase",
    "HeartRateHour",
    "ObservationSampleTime",
    "ObservationTimeInterval",
    "Profile",
    "RawNotification",
    "SessionSegment",
    "SessionTimeInterval",
    "UnknownDataPoint",
    "User",
]
