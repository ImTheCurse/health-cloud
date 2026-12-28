"""Which session cookies the signed-in routes accept, and as whom."""

import datetime as dt
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from server.auth.const import SESSION_AUDIENCE, SESSION_COOKIE, STATE_AUDIENCE
from server.main import app
from server.models.user import User
from server.providers import (
    get_avatar_repository,
    get_session_codec,
    get_user_repository,
)
from tests.google_webhook import FAKE_HEALTH_USER_ID

TTL = dt.timedelta(minutes=60)


@pytest.fixture
def ask_who_i_am():
    """Call /auth/me with a cookie, in an app that knows two users."""
    known = {
        user_id: User(health_user_id=user_id, refresh_token_enc=b"", granted_scopes="")
        for user_id in (FAKE_HEALTH_USER_ID, "someone-else")
    }
    app.dependency_overrides[get_user_repository] = lambda: SimpleNamespace(
        get=known.get
    )
    app.dependency_overrides[get_avatar_repository] = lambda: SimpleNamespace(
        updated_at=lambda _: None
    )

    def ask(cookie):
        return TestClient(app, cookies={SESSION_COOKIE: cookie}).get("/auth/me")

    yield ask
    app.dependency_overrides.clear()


def token(user_id=FAKE_HEALTH_USER_ID, audience=SESSION_AUDIENCE, ttl=TTL):
    return get_session_codec().issue(user_id, audience, ttl)


@pytest.mark.parametrize("user_id", [FAKE_HEALTH_USER_ID, "someone-else"])
def test_a_session_signs_in_the_user_it_names(ask_who_i_am, user_id):
    response = ask_who_i_am(token(user_id))

    assert response.status_code == 200
    assert response.json()["health_user_id"] == user_id


@pytest.mark.parametrize(
    "cookie",
    [
        pytest.param(lambda: "", id="empty"),
        pytest.param(lambda: "not-a-token", id="not a token"),
        pytest.param(lambda: token() + "x", id="tampered"),
        pytest.param(lambda: token(ttl=dt.timedelta(seconds=-1)), id="expired"),
        pytest.param(lambda: token(audience=STATE_AUDIENCE), id="oauth state"),
        pytest.param(lambda: token("nobody"), id="unknown user"),
    ],
)
def test_any_other_cookie_is_refused(ask_who_i_am, cookie):
    response = ask_who_i_am(cookie())

    assert response.status_code == 401
    # One answer for all of them, so it does not say which users exist.
    assert response.json() == {"detail": "not authenticated"}
