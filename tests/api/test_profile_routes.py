"""The birth year and sex the dashboard asks for: who may give them, and which it takes."""

import datetime as dt

import pytest
from fastapi.testclient import TestClient

from server.api.auth import current_user
from server.api.profile import get_profile_repository
from server.config.settings import get_settings
from server.main import app
from server.models.profile import Profile
from server.models.user import User
from tests.google_webhook import FAKE_HEALTH_USER_ID

HEADERS = {"X-Requested-With": "health-cloud"}
ANSWERS = {"birth_year": 1980, "sex": "female"}


class FakeProfiles:
    def __init__(self) -> None:
        self.stored: dict[str, Profile] = {}

    def get(self, health_user_id):
        return self.stored.get(health_user_id)

    def save(self, health_user_id, *, birth_year, sex):
        self.stored[health_user_id] = Profile(
            health_user_id=health_user_id, birth_year=birth_year, sex=sex.value
        )
        return self.stored[health_user_id]

    def delete(self, health_user_id):
        self.stored.pop(health_user_id, None)


@pytest.fixture
def profiles():
    return FakeProfiles()


@pytest.fixture
def signed_in(profiles):
    user = User(health_user_id=FAKE_HEALTH_USER_ID, refresh_token_enc=b"")
    app.dependency_overrides[current_user] = lambda: user
    app.dependency_overrides[get_profile_repository] = lambda: profiles
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.mark.parametrize("method", ["GET", "PUT", "DELETE"])
def test_the_profile_needs_a_session(client, method):
    body = {"json": ANSWERS} if method == "PUT" else {}
    response = client.request(method, "/profile", headers=HEADERS, **body)

    assert response.status_code == 401


def test_a_profile_not_given_yet_reads_as_null(signed_in):
    assert signed_in.get("/profile").json() == {"profile": None}


def test_saved_answers_belong_to_the_signed_in_user(signed_in, profiles):
    response = signed_in.put("/profile", json=ANSWERS, headers=HEADERS)

    assert response.json() == {"profile": ANSWERS}
    assert signed_in.get("/profile").json() == {"profile": ANSWERS}
    assert list(profiles.stored) == [FAKE_HEALTH_USER_ID]


def test_deleting_makes_the_dashboard_ask_again(signed_in):
    signed_in.put("/profile", json=ANSWERS, headers=HEADERS)

    assert signed_in.delete("/profile", headers=HEADERS).json() == {"profile": None}
    assert signed_in.get("/profile").json() == {"profile": None}


@pytest.mark.parametrize(
    "wrong",
    [
        {"birth_year": 1899},
        {"birth_year": dt.datetime.now(dt.UTC).year + 1},
        {"birth_year": None},
        {"sex": "other"},
        {"sex": None},
    ],
)
def test_answers_that_make_no_sense_are_refused(signed_in, profiles, wrong):
    response = signed_in.put("/profile", json=ANSWERS | wrong, headers=HEADERS)

    assert response.status_code == 422
    assert profiles.stored == {}


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_a_change_without_the_dashboards_header_is_refused(signed_in, method):
    body = {"json": ANSWERS} if method == "PUT" else {}

    assert signed_in.request(method, "/profile", **body).status_code == 403


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_the_dashboards_origin_may_change_the_profile(client, method):
    """The browser asks first, and refuses to send a method not listed."""
    response = client.options(
        "/profile",
        headers={
            "Origin": get_settings().allowed_origins[0],
            "Access-Control-Request-Method": method,
        },
    )

    assert response.status_code == 200
