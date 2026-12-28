"""What signing in, and each later token refresh, stores about a user."""

import datetime as dt
import secrets
from types import SimpleNamespace

import pytest
from cryptography.exceptions import InvalidTag

from server.auth import users as users_module
from server.auth.users import UserRepository
from server.crypto.const import AES_KEY_BYTES
from server.crypto.tokens import TokenCipher
from server.models.user import User
from tests.google_webhook import FAKE_HEALTH_USER_ID

#: google-auth gives the expiry in UTC, without saying so.
NAIVE_EXPIRY = dt.datetime(2026, 1, 2, 12, 0)
EXPIRY = NAIVE_EXPIRY.replace(tzinfo=dt.UTC)

LONG_AGO = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)


class FakeSession:
    """Keeps users in memory, and only once they are added and committed."""

    def __init__(self):
        self.users: dict[str, User] = {}
        self._added: list[User] = []

    def get(self, model, key):
        assert model is User
        return self.users.get(key)

    def add(self, user):
        self._added.append(user)

    def commit(self):
        for user in self._added:
            self.users[user.health_user_id] = user
        self._added.clear()

    def refresh(self, user):
        assert self.users[user.health_user_id] is user


@pytest.fixture
def session():
    return FakeSession()


@pytest.fixture
def cipher():
    return TokenCipher(secrets.token_bytes(AES_KEY_BYTES))


@pytest.fixture
def users(session, cipher):
    return UserRepository(session, cipher)


def credentials(**changes):
    """What Google's token exchange returns."""
    return SimpleNamespace(
        **{
            "refresh_token": "refresh-1",
            "token": "access-1",
            "expiry": NAIVE_EXPIRY,
            "scopes": ["sleep", "profile"],
        }
        | changes
    )


def sign_in(users, health_user_id=FAKE_HEALTH_USER_ID, **changes):
    return users.upsert(
        health_user_id=health_user_id,
        credentials=credentials(**changes),
        google_sub="google-sub",
        email="ada@example.com",
        display_name="Ada",
    )


def test_a_first_sign_in_stores_who_the_user_is(users):
    before = dt.datetime.now(dt.UTC)

    sign_in(users)

    stored = users.get(FAKE_HEALTH_USER_ID)
    assert stored.health_user_id == FAKE_HEALTH_USER_ID
    assert stored.google_sub == "google-sub"
    assert stored.email == "ada@example.com"
    assert stored.display_name == "Ada"
    assert stored.granted_scopes == "sleep profile"
    assert before <= stored.consented_at <= dt.datetime.now(dt.UTC)
    assert stored.refreshed_at == stored.consented_at
    assert stored.revoked_at is None


def test_an_unknown_user_is_none(users):
    sign_in(users)

    assert users.get("someone-else") is None


def test_tokens_are_stored_encrypted_and_read_back(users):
    user = sign_in(users)

    assert b"refresh-1" not in user.refresh_token_enc
    assert b"access-1" not in user.access_token_enc
    assert users.refresh_token(user) == "refresh-1"
    assert users.access_token(user) == "access-1"


def test_tokens_copied_to_another_user_do_not_decrypt(users):
    ada, eve = sign_in(users), sign_in(users, health_user_id="someone-else")
    eve.refresh_token_enc = ada.refresh_token_enc
    eve.access_token_enc = ada.access_token_enc

    with pytest.raises(InvalidTag):
        users.refresh_token(eve)
    with pytest.raises(InvalidTag):
        users.access_token(eve)


def test_signing_in_again_keeps_the_refresh_token_google_left_out(users):
    """Google omits it on some re-authorisations. Losing the stored one would
    stop every fetch as soon as the access token ran out."""
    sign_in(users)

    user = sign_in(users, refresh_token=None, token="access-2")

    assert users.refresh_token(user) == "refresh-1"
    assert users.access_token(user) == "access-2"


def test_signing_in_again_replaces_the_refresh_token_google_sends(users):
    sign_in(users)

    assert users.refresh_token(sign_in(users, refresh_token="refresh-2")) == "refresh-2"


def test_signing_in_again_restarts_the_countdown_and_lifts_a_revocation(users):
    first = sign_in(users)
    first.consented_at = first.refreshed_at = first.revoked_at = LONG_AGO

    again = sign_in(users)

    assert again.refreshed_at > LONG_AGO
    assert again.revoked_at is None
    assert again.consented_at == LONG_AGO


def test_a_first_sign_in_without_a_refresh_token_stores_an_empty_one(users):
    """The column takes no null, and the access token still works for its hour."""
    user = sign_in(users, refresh_token=None)

    assert user.refresh_token_enc == b""
    assert users.access_token(user) == "access-1"


def test_a_new_user_starts_with_every_required_column(users, monkeypatch):
    """The rest of the sign-in fills these in again, so only the start shows it."""
    built = []

    class RecordingUser(User):
        def __new__(cls, **fields):
            built.append(fields)
            return User(**fields)

    monkeypatch.setattr(users_module, "User", RecordingUser)
    monkeypatch.setattr(FakeSession, "get", lambda *_: None)

    user = sign_in(users)

    assert built == [
        {
            "health_user_id": FAKE_HEALTH_USER_ID,
            "refresh_token_enc": b"",
            "granted_scopes": "",
            "consented_at": user.consented_at,
            "refreshed_at": user.consented_at,
        }
    ]


def test_a_sign_in_that_grants_nothing_stores_no_scopes(users):
    assert sign_in(users, scopes=None).granted_scopes == ""


def test_without_an_access_token_there_is_none_to_read(users):
    assert users.access_token(sign_in(users, token=None)) is None


def store_at_sign_in(users, expiry):
    return sign_in(users, expiry=expiry)


def store_at_refresh(users, expiry):
    user = sign_in(users, expiry=None)
    users.store_access_token(user, "access-2", expiry)
    return user


@pytest.mark.parametrize("store", [store_at_sign_in, store_at_refresh])
@pytest.mark.parametrize(
    ("given", "stored"),
    [
        (NAIVE_EXPIRY, EXPIRY),
        (EXPIRY.astimezone(dt.timezone(dt.timedelta(hours=9))), EXPIRY),
        (None, None),
    ],
)
def test_the_expiry_is_stored_with_its_time_zone(users, store, given, stored):
    """Without one, Postgres reads it in its own time zone, which can shift it."""
    expiry = store(users, given).access_token_expiry

    assert expiry == stored
    assert expiry is None or expiry.tzinfo is not None


def test_a_refreshed_access_token_does_not_restart_the_countdown(users, session):
    """The countdown runs from consent. Moving it on every hourly refresh would
    hide the 7-day expiry until the moment fetching broke."""
    user = sign_in(users)
    user.refreshed_at = LONG_AGO
    session.users.clear()

    users.store_access_token(user, "access-2", NAIVE_EXPIRY)

    stored = users.get(FAKE_HEALTH_USER_ID)
    assert users.access_token(stored) == "access-2"
    assert users.refresh_token(stored) == "refresh-1"
    assert stored.refreshed_at == LONG_AGO
