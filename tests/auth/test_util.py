"""The countdown to the day consent must be given again."""

import datetime as dt

import pytest

from server.auth.util import days_until_reconsent
from server.models.user import User
from tests.google_webhook import FAKE_HEALTH_USER_ID

DAY = dt.timedelta(days=1)
#: How long Google keeps a refresh token alive for an app in testing mode.
LIFETIME = 7 * DAY


@pytest.mark.parametrize(
    "since_consent",
    [
        pytest.param(dt.timedelta(), id="just now"),
        pytest.param(2.5 * DAY, id="days ago"),
        pytest.param(9 * DAY, id="too long ago"),
    ],
)
def test_the_countdown_runs_seven_days_from_the_last_consent(since_consent):
    """Exact: it falls between the answers for just before and just after the
    call. Negative once the seven days have passed."""
    consented = dt.datetime.now(dt.UTC) - since_consent
    user = User(
        health_user_id=FAKE_HEALTH_USER_ID,
        refresh_token_enc=b"",
        granted_scopes="",
        refreshed_at=consented,
    )

    before = dt.datetime.now(dt.UTC)
    remaining = days_until_reconsent(user)
    after = dt.datetime.now(dt.UTC)

    expires = consented + LIFETIME
    assert (expires - after) / DAY <= remaining <= (expires - before) / DAY
