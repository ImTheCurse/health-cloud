"""Comparing the Authorization header with the registered secret."""

import pytest

from server.webhooks.receiver import EndpointAuthorizer

#: A byte that is not valid UTF-8, the way Python carries one inside a string.
RAW_BYTE = "\udce9"


@pytest.mark.parametrize("header", ["wrong", "secre", "secret ", "", None])
def test_only_the_registered_secret_is_authorized(header):
    authorizer = EndpointAuthorizer("secret")

    assert authorizer.authorized("secret")
    assert not authorizer.authorized(header)


@pytest.mark.parametrize("header", ["sécret", f"secret{RAW_BYTE}"])
def test_a_header_with_unusual_bytes_is_refused_rather_than_an_error(header):
    """Anyone can send one, and an error would answer 500 instead of 401."""
    assert not EndpointAuthorizer("secret").authorized(header)


def test_a_secret_with_unusual_bytes_still_matches_itself():
    secret = f"secret{RAW_BYTE}"

    assert EndpointAuthorizer(secret).authorized(secret)


def test_an_empty_secret_is_refused():
    """It would authorize nothing, and hides a missing setting."""
    with pytest.raises(ValueError):
        EndpointAuthorizer("")
