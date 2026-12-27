"""The ``profiles`` table.

What a user tells the dashboard about themselves, so their figures can be
compared with people of the same age and sex. Google's API does not give a sex,
so it has to be asked for.
"""

import datetime as dt
from enum import StrEnum

from sqlmodel import Field, SQLModel

from server.models.util import utc_column


class Sex(StrEnum):
    FEMALE = "female"
    MALE = "male"
    #: Answered, but not said: ranges then cover both.
    UNSPECIFIED = "unspecified"


class Profile(SQLModel, table=True):
    """One user's answers. A missing row means they have not been asked yet."""

    __tablename__ = "profiles"

    health_user_id: str = Field(primary_key=True, foreign_key="users.health_user_id")
    birth_year: int
    #: A ``Sex`` value, as text: ``create_all()`` cannot add a member to a
    #: Postgres enum type later.
    sex: str
    updated_at: dt.datetime = Field(sa_column=utc_column(nullable=False))
