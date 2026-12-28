"""The attributes of the auth cookies, which are what protect them."""

import datetime as dt
from http.cookies import SimpleCookie

import pytest
from fastapi import Response

from server.auth.const import OAUTH_STATE_COOKIE, SESSION_COOKIE, STATE_TTL
from server.auth.cookies import SessionCookies

SESSION_TTL = dt.timedelta(minutes=45)

SET = [
    pytest.param(SessionCookies.set_session, SESSION_COOKIE, SESSION_TTL, id="session"),
    pytest.param(SessionCookies.set_state, OAUTH_STATE_COOKIE, STATE_TTL, id="state"),
]


def cookie_after(change, *args, secure=True):
    """The one cookie ``change`` sends, as a browser would read it."""
    response = Response()
    change(SessionCookies(secure, SESSION_TTL), response, *args)
    (cookie,) = SimpleCookie(response.headers["set-cookie"]).values()
    return cookie


@pytest.mark.parametrize(("change", "name", "ttl"), SET)
def test_a_cookie_carries_its_token_for_as_long_as_the_token_lasts(change, name, ttl):
    cookie = cookie_after(change, "the-token")

    assert (cookie.key, cookie.value) == (name, "the-token")
    assert int(cookie["max-age"]) == ttl.total_seconds()


@pytest.mark.parametrize(("change", "name", "ttl"), SET)
def test_a_cookie_is_hidden_from_scripts_and_other_sites(change, name, ttl):
    cookie = cookie_after(change, "the-token")

    assert cookie["httponly"] is True
    assert cookie["samesite"] == "lax"


@pytest.mark.parametrize(("change", "name", "ttl"), SET)
def test_a_cookie_is_kept_off_plain_http_unless_configured(change, name, ttl):
    assert cookie_after(change, "the-token", secure=True)["secure"] is True
    assert not cookie_after(change, "the-token", secure=False)["secure"]


@pytest.mark.parametrize(("change", "name", "ttl"), SET)
def test_a_cookie_is_sent_to_every_route(change, name, ttl):
    """Without a path, a browser would send it only to addresses under /auth."""
    assert cookie_after(change, "the-token")["path"] == "/"


@pytest.mark.parametrize(
    ("change", "name"),
    [
        pytest.param(SessionCookies.clear_session, SESSION_COOKIE, id="session"),
        pytest.param(SessionCookies.clear_state, OAUTH_STATE_COOKIE, id="state"),
    ],
)
def test_clearing_expires_the_same_cookie(change, name):
    """A browser matches on name and path: any other path leaves it in place."""
    cookie = cookie_after(change)

    assert (cookie.key, cookie.value, cookie["path"]) == (name, "", "/")
    assert cookie["max-age"] == "0"


class ResponseWithOtherDefaults(Response):
    """A framework whose defaults are not the ones these cookies need."""

    def set_cookie(self, *args, path="/other", samesite="none", **kwargs):
        super().set_cookie(*args, path=path, samesite=samesite, **kwargs)

    def delete_cookie(self, *args, path="/other", **kwargs):
        super().delete_cookie(*args, path=path, **kwargs)


@pytest.mark.parametrize(
    ("change", "args", "samesite"),
    [
        pytest.param(SessionCookies.set_session, ["the-token"], "lax", id="set session"),
        pytest.param(SessionCookies.set_state, ["the-token"], "lax", id="set state"),
        pytest.param(SessionCookies.clear_session, [], None, id="clear session"),
        pytest.param(SessionCookies.clear_state, [], None, id="clear state"),
    ],
)
def test_the_protection_does_not_rest_on_the_frameworks_defaults(change, args, samesite):
    response = ResponseWithOtherDefaults()
    change(SessionCookies(True, SESSION_TTL), response, *args)
    (cookie,) = SimpleCookie(response.headers["set-cookie"]).values()

    assert cookie["path"] == "/"
    if samesite:
        assert cookie["samesite"] == samesite
