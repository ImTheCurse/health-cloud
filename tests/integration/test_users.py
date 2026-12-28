"""Storing a signed-in user, against real Postgres."""

import datetime as dt
import secrets
from types import SimpleNamespace

from sqlmodel import text

from server.auth.users import UserRepository
from server.crypto.const import AES_KEY_BYTES
from server.crypto.tokens import TokenCipher


def test_the_expiry_survives_a_database_in_another_time_zone(session):
    """google-auth gives the expiry in UTC without saying so, and Postgres reads
    a time without a zone in its own."""
    session.connection().execute(text("SET TIME ZONE 'Asia/Tokyo'"))
    users = UserRepository(session, TokenCipher(secrets.token_bytes(AES_KEY_BYTES)))

    users.upsert(
        health_user_id="users-test-user",
        credentials=SimpleNamespace(
            refresh_token="refresh",
            token="access",
            expiry=dt.datetime(2026, 1, 2, 12, 0),
            scopes=[],
        ),
        google_sub=None,
        email=None,
        display_name=None,
    )

    stored = users.get("users-test-user")
    assert stored.access_token_expiry == dt.datetime(2026, 1, 2, 12, 0, tzinfo=dt.UTC)
    assert users.access_token(stored) == "access"
