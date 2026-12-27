"""Storing an account picture, against real Postgres."""

import datetime as dt

from server.auth.picture import Picture
from server.db.avatars import AvatarRepository
from server.models.user import User

USER = "avatar-test-user"


def test_a_new_picture_replaces_the_old_one(session):
    now = dt.datetime.now(dt.UTC)
    session.add(
        User(
            health_user_id=USER,
            refresh_token_enc=b"x",
            granted_scopes="",
            consented_at=now,
            refreshed_at=now,
        )
    )
    session.commit()
    avatars = AvatarRepository(session)
    assert avatars.updated_at(USER) is None

    avatars.save(USER, Picture("image/jpeg", b"\x00old"))
    first = avatars.updated_at(USER)
    avatars.save(USER, Picture("image/png", b"\x00new"))

    stored = avatars.get(USER)
    assert (stored.content_type, stored.image) == ("image/png", b"\x00new")
    assert avatars.updated_at(USER) > first
