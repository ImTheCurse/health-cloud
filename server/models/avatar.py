"""The ``avatars`` table."""

import datetime as dt

from sqlmodel import Field, SQLModel

from server.models.util import utc_column


class Avatar(SQLModel, table=True):
    """A copy of a user's Google account picture.

    A copy, not Google's address for it, so opening the dashboard does not make
    the browser contact Google. No row means no picture has been fetched.
    """

    __tablename__ = "avatars"

    health_user_id: str = Field(primary_key=True, foreign_key="users.health_user_id")
    content_type: str
    image: bytes
    updated_at: dt.datetime = Field(sa_column=utc_column(nullable=False))
