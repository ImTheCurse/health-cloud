"""What every read route takes: the user's measurements, a range, a bucket."""

import datetime as dt
from typing import Annotated

from fastapi import Depends, Query

from server.aggregation.const import Resolution
from server.aggregation.series import MeasurementReader
from server.api.auth import current_user
from server.db.session import SessionDep
from server.models.user import User
from server.providers import build_measurement_reader


def get_reader(
    session: SessionDep, user: Annotated[User, Depends(current_user)]
) -> MeasurementReader:
    """The signed-in user's measurements. A 401 without a session."""
    return build_measurement_reader(session, user.health_user_id)


Reader = Annotated[MeasurementReader, Depends(get_reader)]
Start = Annotated[dt.date, Query(description="first civil date, included")]
End = Annotated[dt.date, Query(description="last civil date, excluded")]
Bucket = Annotated[Resolution, Query(description="bucket width")]
