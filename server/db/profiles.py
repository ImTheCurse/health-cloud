"""Reading and writing a user's profile."""

import datetime as dt

from sqlmodel import Session

from server.models.profile import Profile, Sex


class ProfileRepository:
    """Persistence for ``profiles``, scoped to one database session."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get(self, health_user_id: str) -> Profile | None:
        return self._session.get(Profile, health_user_id)

    def save(self, health_user_id: str, *, birth_year: int, sex: Sex) -> Profile:
        """Store the answers, replacing any given before."""
        profile = self._session.merge(
            Profile(
                health_user_id=health_user_id,
                birth_year=birth_year,
                sex=sex.value,
                updated_at=dt.datetime.now(dt.UTC),
            )
        )
        self._session.commit()
        self._session.refresh(profile)
        return profile

    def delete(self, health_user_id: str) -> None:
        """Forget the answers. Does nothing if there are none."""
        profile = self.get(health_user_id)
        if profile is not None:
            self._session.delete(profile)
            self._session.commit()
