"""Reading and writing a user's picture."""

import datetime as dt

from sqlmodel import Session, select

from server.auth.picture import Picture
from server.models.avatar import Avatar


class AvatarRepository:
    """Persistence for ``avatars``, scoped to one database session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, health_user_id: str) -> Avatar | None:
        return self._session.get(Avatar, health_user_id)

    def updated_at(self, health_user_id: str) -> dt.datetime | None:
        """When the picture was stored, without loading it."""
        return self._session.exec(
            select(Avatar.updated_at).where(Avatar.health_user_id == health_user_id)
        ).first()

    def save(self, health_user_id: str, picture: Picture) -> None:
        """Store the picture, replacing any before it."""
        self._session.merge(
            Avatar(
                health_user_id=health_user_id,
                content_type=picture.content_type,
                image=picture.image,
                updated_at=dt.datetime.now(dt.UTC),
            )
        )
        self._session.commit()
