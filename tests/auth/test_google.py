"""The Google sign-in flow, with only the network replaced.

Google's libraries build the requests and check the ID token for real; the test
plays Google's servers, and signs ID tokens with a key of its own.
"""

import base64
import hashlib
import json
import time
from types import SimpleNamespace
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from server.auth.const import (
    AUTH_URI,
    HTTP_TIMEOUT_SECONDS,
    IDENTITY_URI,
    SCOPES,
    TOKEN_URI,
)
from server.auth import google as google_module
from server.auth.google import GoogleOAuthClient
from tests.google_webhook import FAKE_HEALTH_USER_ID

CLIENT_ID = "our-client-id"
CLIENT_SECRET = "our-client-secret"
REDIRECT_URI = "https://app.example.invalid/auth/google/callback"

KEY_ID = "google-key"

#: Google's answer to a code it accepts.
TOKENS = {
    "access_token": "access",
    "refresh_token": "refresh",
    "expires_in": 3600,
    "token_type": "Bearer",
    "scope": " ".join(SCOPES),
}


@pytest.fixture
def oauth():
    return GoogleOAuthClient(CLIENT_ID, CLIENT_SECRET, REDIRECT_URI)


@pytest.fixture
def google(monkeypatch):
    """Google's servers: answers per address, and a record of what was asked."""
    servers = SimpleNamespace(answers={}, asked=[])

    def send(adapter, request, **options):
        servers.asked.append(SimpleNamespace(request=request, options=options))
        status, body = servers.answers[request.url]
        response = requests.Response()
        response.status_code = status
        response.request = request
        response.url = request.url
        response.headers["Content-Type"] = "application/json"
        response._content = json.dumps(body).encode()
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    return servers


def query_of(url):
    return {name: value for name, (value,) in parse_qs(urlsplit(url).query).items()}


def test_the_consent_address_identifies_this_app(oauth):
    url, state, _ = oauth.authorization_url()
    query = query_of(url)

    assert url.startswith(f"{AUTH_URI}?")
    assert query["client_id"] == CLIENT_ID
    assert query["redirect_uri"] == REDIRECT_URI
    assert query["response_type"] == "code"
    assert query["scope"].split() == SCOPES
    assert query["state"] == state


def test_consent_asks_for_a_refresh_token_every_time(oauth):
    """Google leaves it out of a repeat sign-in unless consent is asked again."""
    query = query_of(oauth.authorization_url()[0])

    assert query["access_type"] == "offline"
    assert query["prompt"] == "consent"
    assert query["include_granted_scopes"] == "true"


def test_only_the_challenge_of_the_verifier_goes_to_google(oauth):
    url, _, verifier = oauth.authorization_url()
    digest = hashlib.sha256(verifier.encode()).digest()

    assert verifier not in url
    assert query_of(url)["code_challenge_method"] == "S256"
    assert query_of(url)["code_challenge"] == (
        base64.urlsafe_b64encode(digest).decode().rstrip("=")
    )


def test_the_code_is_exchanged_with_the_verifier_and_our_secret(oauth, google):
    google.answers[TOKEN_URI] = (200, TOKENS)

    credentials = oauth.exchange_code("the-code", "the-state", "the-verifier")

    assert (credentials.token, credentials.refresh_token) == ("access", "refresh")
    (asked,) = google.asked
    form = {name: value for name, (value,) in parse_qs(asked.request.body).items()}
    assert form["grant_type"] == "authorization_code"
    assert form["code"] == "the-code"
    assert form["code_verifier"] == "the-verifier"
    assert form["redirect_uri"] == REDIRECT_URI
    sent = asked.request.headers["Authorization"].removeprefix("Basic ")
    assert base64.b64decode(sent).decode() == f"{CLIENT_ID}:{CLIENT_SECRET}"


def test_the_health_user_id_is_asked_for_with_the_access_token(oauth, google):
    google.answers[IDENTITY_URI] = (200, {"healthUserId": FAKE_HEALTH_USER_ID})

    assert oauth.fetch_health_user_id("access") == FAKE_HEALTH_USER_ID

    (asked,) = google.asked
    assert asked.request.headers["Authorization"] == "Bearer access"
    assert asked.options["timeout"] == HTTP_TIMEOUT_SECONDS


def test_a_refused_identity_lookup_is_an_error(oauth, google):
    google.answers[IDENTITY_URI] = (403, {"healthUserId": FAKE_HEALTH_USER_ID})

    with pytest.raises(requests.HTTPError):
        oauth.fetch_health_user_id("access")


@pytest.fixture(scope="module")
def google_key():
    return rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture
def signing_key(google, google_key):
    """Google's private key, whose public half it publishes."""
    public = google_key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    google.answers["https://www.googleapis.com/oauth2/v1/certs"] = (
        200,
        {KEY_ID: public.decode()},
    )
    return google_key


def signed_in_as(key, **changes):
    """Credentials holding an ID token; a claim changed to None is left out."""
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com",
        "aud": CLIENT_ID,
        "iat": now,
        "exp": now + 3600,
        "sub": "google-sub",
        "email": "ada@example.com",
        "name": "Ada",
        "picture": "https://lh3.googleusercontent.com/a/abc",
    } | changes
    present = {name: value for name, value in claims.items() if value is not None}
    return SimpleNamespace(
        id_token=jwt.encode(present, key, algorithm="RS256", headers={"kid": KEY_ID})
    )


def test_the_id_token_says_who_signed_in(oauth, signing_key):
    assert oauth.identity_claims(signed_in_as(signing_key)) == (
        "google-sub",
        "ada@example.com",
        "Ada",
        "https://lh3.googleusercontent.com/a/abc",
    )


def test_a_claim_google_left_out_is_none(oauth, signing_key):
    credentials = signed_in_as(signing_key, name=None, picture=None)

    assert oauth.identity_claims(credentials) == (
        "google-sub",
        "ada@example.com",
        None,
        None,
    )


def test_an_id_token_for_another_app_is_refused(oauth, signing_key):
    with pytest.raises(ValueError, match="audience"):
        oauth.identity_claims(signed_in_as(signing_key, aud="another-client-id"))


def test_an_id_token_google_did_not_sign_is_refused(oauth, signing_key):
    forger = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    with pytest.raises(ValueError, match="signature"):
        oauth.identity_claims(signed_in_as(forger))


@pytest.mark.parametrize("credentials", [SimpleNamespace(), SimpleNamespace(id_token=None)])
def test_without_an_id_token_the_identity_is_unknown(oauth, credentials):
    assert oauth.identity_claims(credentials) == (None, None, None, None)


@pytest.fixture
def flows(monkeypatch):
    """What Google's library is asked for, on its way to the real one.

    It ignores some of it and has defaults matching the rest, so the result alone
    does not show whether this app still states them.
    """
    asked = SimpleNamespace(built=[], authorized=[])

    class RecordingFlow(google_module.Flow):
        @classmethod
        def from_client_config(cls, client_config, scopes, **options):
            asked.built.append((client_config, scopes, options))
            return super().from_client_config(client_config, scopes, **options)

        def authorization_url(self, **options):
            asked.authorized.append(options)
            return super().authorization_url(**options)

    monkeypatch.setattr(google_module, "Flow", RecordingFlow)
    return asked


def test_starting_consent_states_every_setting(oauth, flows):
    oauth.authorization_url()

    assert flows.authorized == [
        {
            "access_type": "offline",
            "prompt": "consent",
            "include_granted_scopes": "true",
        }
    ]
    ((_, _, options),) = flows.built
    assert options == {
        "state": None,
        "code_verifier": None,
        "autogenerate_code_verifier": True,
    }


def test_the_exchange_continues_the_same_sign_in(oauth, flows, google):
    google.answers[TOKEN_URI] = (200, TOKENS)

    oauth.exchange_code("the-code", "the-state", "the-verifier")

    ((config, scopes, options),) = flows.built
    assert config["web"]["redirect_uris"] == [REDIRECT_URI]
    assert scopes == SCOPES
    assert options == {
        "state": "the-state",
        "code_verifier": "the-verifier",
        "autogenerate_code_verifier": False,
    }
