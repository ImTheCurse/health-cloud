"""The signed-in user's birth year and sex, which the dashboard asks for.

``GET`` answers ``{"profile": null}`` until they have been given, which is what
tells the dashboard to ask.
"""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field, field_validator

from server.api.auth import current_user
from server.api.backfill import require_requested_with
from server.api.const import EARLIEST_BIRTH_YEAR
from server.db.profiles import ProfileRepository
from server.db.session import SessionDep
from server.models.profile import Profile, Sex
from server.models.user import User

router = APIRouter(prefix="/profile", tags=["profile"])

CurrentUser = Annotated[User, Depends(current_user)]


def get_profile_repository(session: SessionDep) -> ProfileRepository:
    return ProfileRepository(session)


Profiles = Annotated[ProfileRepository, Depends(get_profile_repository)]


class ProfileAnswers(BaseModel):
    birth_year: int = Field(ge=EARLIEST_BIRTH_YEAR)
    sex: Sex

    @field_validator("birth_year")
    @classmethod
    def not_in_the_future(cls, year: int) -> int:
        if year > dt.datetime.now(dt.UTC).year:
            raise ValueError("birth year is in the future")
        return year


def _answer(profile: Profile | None) -> dict:
    if profile is None:
        return {"profile": None}
    return {"profile": {"birth_year": profile.birth_year, "sex": profile.sex}}


@router.get("")
def read_profile(user: CurrentUser, profiles: Profiles) -> dict:
    return _answer(profiles.get(user.health_user_id))


@router.put("", dependencies=[Depends(require_requested_with)])
def save_profile(
    answers: ProfileAnswers, user: CurrentUser, profiles: Profiles
) -> dict:
    return _answer(
        profiles.save(
            user.health_user_id, birth_year=answers.birth_year, sex=answers.sex
        )
    )


@router.delete("", dependencies=[Depends(require_requested_with)])
def delete_profile(user: CurrentUser, profiles: Profiles) -> dict:
    profiles.delete(user.health_user_id)
    return _answer(None)
