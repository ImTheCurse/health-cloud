"""Issuing and verifying the signed tokens the cookies carry."""

import datetime as dt
import time

import jwt
import pytest

from server.auth.const import SESSION_AUDIENCE, TOKEN_ISSUER
from server.crypto.sessions import SessionTokenCodec

TTL = dt.timedelta(minutes=60)


@pytest.fixture
def nine_hours_ahead(monkeypatch):
    """A machine whose own clock is not in UTC, whatever runs the tests."""
    with monkeypatch.context() as patch:
        patch.setenv("TZ", "TEST-9")  # POSIX counts the offset the other way
        time.tzset()
        yield
    time.tzset()


def test_token_round_trips(codec):
    token = codec.issue("health-user-1", SESSION_AUDIENCE, TTL)

    assert codec.verify(token, SESSION_AUDIENCE) == "health-user-1"


def test_the_lifetime_does_not_depend_on_the_local_time_zone(codec, nine_hours_ahead):
    assert dt.datetime.now().astimezone().utcoffset() == dt.timedelta(hours=9)

    token = codec.issue("health-user-1", SESSION_AUDIENCE, TTL)

    claims = jwt.decode(token, options={"verify_signature": False})
    now = time.time()
    assert claims["iat"] == pytest.approx(now, abs=5)
    assert claims["exp"] == pytest.approx(now + TTL.total_seconds(), abs=5)


def test_expired_token_is_rejected(codec):
    expired = codec.issue("health-user-1", SESSION_AUDIENCE, dt.timedelta(seconds=-1))

    assert codec.verify(expired, SESSION_AUDIENCE) is None


def test_empty_secret_is_refused():
    with pytest.raises(ValueError, match="secret"):
        SessionTokenCodec("", TOKEN_ISSUER)
