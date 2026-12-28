"""Tokens an attacker might present to the session cookie."""

import datetime as dt
import secrets

import jwt
import pytest

from server.auth.const import SESSION_AUDIENCE, TOKEN_ISSUER
from server.crypto.const import SESSION_ALGORITHM
from server.crypto.sessions import SessionTokenCodec

TTL = dt.timedelta(minutes=60)

SECRET = secrets.token_hex(32)


def signed(algorithm: str = SESSION_ALGORITHM, **changes) -> str:
    """A token signed with ``SECRET``; a claim changed to None is left out."""
    now = dt.datetime.now(dt.UTC)
    claims = {
        "iss": TOKEN_ISSUER,
        "sub": "health-user-1",
        "aud": SESSION_AUDIENCE,
        "iat": now,
        "exp": now + TTL,
    } | changes
    return jwt.encode(
        {name: value for name, value in claims.items() if value is not None},
        SECRET,
        algorithm=algorithm,
    )


def test_tampered_token_is_rejected(codec):
    token = codec.issue("health-user-1", SESSION_AUDIENCE, TTL)
    tampered = token[:-2] + ("aa" if not token.endswith("aa") else "bb")

    assert codec.verify(tampered, SESSION_AUDIENCE) is None


def test_a_token_from_another_secret_is_rejected(codec):
    other = SessionTokenCodec(secrets.token_hex(32), TOKEN_ISSUER)
    token = other.issue("health-user-1", SESSION_AUDIENCE, TTL)

    assert codec.verify(token, SESSION_AUDIENCE) is None


def test_an_unsigned_token_is_rejected(codec):
    """alg=none must not be accepted; algorithms are pinned on decode."""
    now = dt.datetime.now(dt.UTC)
    forged = jwt.encode(
        {
            "iss": TOKEN_ISSUER,
            "sub": "attacker",
            "aud": SESSION_AUDIENCE,
            "iat": now,
            "exp": now + TTL,
        },
        key="",
        algorithm="none",
    )

    assert codec.verify(forged, SESSION_AUDIENCE) is None


@pytest.mark.parametrize("claim", ["exp", "iat", "sub", "aud", "iss"])
def test_a_token_missing_a_required_claim_is_rejected(claim):
    """A token without ``exp`` would otherwise be a login that never ends."""
    codec = SessionTokenCodec(SECRET, TOKEN_ISSUER)

    # The complete token is accepted, so the missing claim is what is refused.
    assert codec.verify_claims(signed(), SESSION_AUDIENCE) is not None
    assert codec.verify_claims(signed(**{claim: None}), SESSION_AUDIENCE) is None


def test_a_token_from_another_issuer_is_rejected():
    """The same secret and audience are not enough: the issuer must be this app."""
    codec = SessionTokenCodec(SECRET, TOKEN_ISSUER)

    assert codec.verify_claims(signed(), SESSION_AUDIENCE) is not None
    assert codec.verify_claims(signed(iss="another-app"), SESSION_AUDIENCE) is None


def test_an_issued_token_is_signed_with_hs256(codec):
    token = codec.issue("health-user-1", SESSION_AUDIENCE, TTL)

    assert jwt.get_unverified_header(token)["alg"] == "HS256"


@pytest.mark.parametrize("algorithm", ["HS384", "HS512"])
def test_a_token_signed_with_another_algorithm_is_rejected(algorithm):
    """Even with the right secret: the token does not choose its algorithm."""
    codec = SessionTokenCodec(SECRET, TOKEN_ISSUER)

    assert codec.verify_claims(signed(), SESSION_AUDIENCE) is not None
    assert codec.verify_claims(signed(algorithm), SESSION_AUDIENCE) is None


def test_signing_follows_the_pinned_algorithm(codec, monkeypatch):
    """Signing names the algorithm rather than taking PyJWT's default.

    The default is HS256 too, so only pinning another one tells them apart.
    """
    monkeypatch.setattr("server.crypto.sessions.SESSION_ALGORITHM", "HS512")

    token = codec.issue("health-user-1", SESSION_AUDIENCE, TTL)

    assert jwt.get_unverified_header(token)["alg"] == "HS512"
    assert codec.verify(token, SESSION_AUDIENCE) == "health-user-1"
