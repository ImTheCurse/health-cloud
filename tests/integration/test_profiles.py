"""Storing a profile, against real Postgres."""

import datetime as dt

import pytest
from sqlmodel import select

from server.db.profiles import ProfileRepository
from server.models.profile import Profile, Sex
from server.models.user import User

USER = "profile-test-user"


@pytest.fixture
def profiles(session):
    now = dt.datetime.now(dt.UTC)
    session.merge(
        User(
            health_user_id=USER,
            refresh_token_enc=b"x",
            granted_scopes="",
            consented_at=now,
            refreshed_at=now,
        )
    )
    session.commit()
    repository = ProfileRepository(session)
    yield repository
    repository.delete(USER)


def test_saving_again_replaces_the_answers(profiles, session):
    profiles.save(USER, birth_year=1980, sex=Sex.FEMALE)
    profiles.save(USER, birth_year=1981, sex=Sex.UNSPECIFIED)

    rows = session.exec(select(Profile).where(Profile.health_user_id == USER)).all()

    assert [(row.birth_year, row.sex) for row in rows] == [(1981, "unspecified")]


def test_deleting_leaves_nothing_and_may_be_repeated(profiles):
    profiles.save(USER, birth_year=1980, sex=Sex.MALE)

    profiles.delete(USER)
    profiles.delete(USER)

    assert profiles.get(USER) is None
