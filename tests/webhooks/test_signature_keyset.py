"""Fetching and caching Google's public keyset.

Google rotates these keys every 30 days and publishes five enabled at a time,
so the cache has to be both effective and self-healing.
"""

import pytest
import requests

from server.webhooks.const import HTTP_TIMEOUT_SECONDS, KEYSET_URL
from server.webhooks.error import SignatureError
from server.webhooks.signature import SignatureVerifier
from tests.google_webhook import NOTIFICATION, Keyset, make_keypair, sign


def test_the_keyset_is_fetched_once_not_per_notification():
    signer, public_json = make_keypair()
    keyset = Keyset(public_json)
    verifier = SignatureVerifier(fetch=keyset)

    for _ in range(3):
        verifier.verify(sign(signer, NOTIFICATION), NOTIFICATION)

    assert keyset.fetches == 1


def test_a_rotated_key_is_picked_up_without_waiting_for_the_cache():
    """Keys rotate every 30 days; a rotation must not break the hot path."""
    old_signer, old_public = make_keypair()
    keyset = Keyset(old_public)
    verifier = SignatureVerifier(fetch=keyset)
    verifier.verify(sign(old_signer, NOTIFICATION), NOTIFICATION)
    assert keyset.fetches == 1

    new_signer, new_public = make_keypair()
    keyset.contents = new_public

    verifier.verify(sign(new_signer, NOTIFICATION), NOTIFICATION)

    assert keyset.fetches == 2


@pytest.mark.parametrize("uptime", [0.0, 1000.0], ids=["just booted", "long running"])
@pytest.mark.parametrize(("age", "fetches"), [(59.5, 1), (60.0, 2), (61.0, 2)])
def test_the_cache_expires_once_it_is_as_old_as_allowed(uptime, age, fetches):
    """The clock counts from boot, so how long that is must not matter."""
    signer, public_json = make_keypair()
    keyset = Keyset(public_json)
    now = [uptime]
    verifier = SignatureVerifier(fetch=keyset, cache_seconds=60, clock=lambda: now[0])

    verifier.verify(sign(signer, NOTIFICATION), NOTIFICATION)
    now[0] += age
    verifier.verify(sign(signer, NOTIFICATION), NOTIFICATION)

    assert keyset.fetches == fetches


def test_a_new_verifier_records_no_fetch_yet():
    """Read directly: the first load sets it before anything compares it."""
    assert SignatureVerifier()._fetched_at == 0.0


def test_the_keyset_comes_from_the_configured_address():
    signer, public_json = make_keypair()
    asked = []

    def fetch(url):
        asked.append(url)
        return public_json

    verifier = SignatureVerifier(keyset_url="https://keys.example/set", fetch=fetch)
    verifier.verify(sign(signer, NOTIFICATION), NOTIFICATION)

    assert asked == ["https://keys.example/set"]


def google_answers(monkeypatch, status, body=""):
    """Answers every download with ``body``, and records what was asked for."""
    asked = []

    def get(url, timeout=None):
        asked.append((url, timeout))
        response = requests.Response()
        response.status_code = status
        response._content = body.encode()
        return response

    monkeypatch.setattr(requests, "get", get)
    return asked


def test_by_default_the_keyset_is_downloaded_from_google(monkeypatch):
    """With a timeout, since a stalled download would hold up the webhook."""
    signer, public_json = make_keypair()
    asked = google_answers(monkeypatch, 200, public_json)

    SignatureVerifier().verify(sign(signer, NOTIFICATION), NOTIFICATION)

    assert asked == [(KEYSET_URL, HTTP_TIMEOUT_SECONDS)]


def test_an_error_page_is_not_read_as_a_keyset(monkeypatch):
    """Even one whose body would parse."""
    signer, public_json = make_keypair()
    google_answers(monkeypatch, 503, public_json)

    with pytest.raises(SignatureError, match="could not load"):
        SignatureVerifier().verify(sign(signer, NOTIFICATION), NOTIFICATION)


def test_an_unreachable_keyset_is_reported_clearly():
    def explode(url):
        raise ConnectionError("dns failure")

    with pytest.raises(SignatureError, match="could not load"):
        SignatureVerifier(fetch=explode).verify("AAAA", NOTIFICATION)
