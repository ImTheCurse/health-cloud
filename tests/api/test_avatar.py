"""The account picture: which are fetched from Google, and who may read one."""

import datetime as dt
from io import BytesIO
from types import SimpleNamespace

import pytest
import requests
from fastapi.testclient import TestClient
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from server.api.auth import current_user
from server.auth import picture as picture_module
from server.auth.const import (
    CODE_VERIFIER_CLAIM,
    OAUTH_STATE_COOKIE,
    PICTURE_MAX_BYTES,
    PICTURE_MAX_SIDE,
    PICTURE_TIMEOUT_SECONDS,
    STATE_AUDIENCE,
    STATE_TTL,
)
from server.auth.picture import fetch_picture, image_format
from server.main import app
from server.models.avatar import Avatar
from server.models.user import User
from server.providers import (
    get_avatar_repository,
    get_oauth_client,
    get_session_codec,
    get_user_repository,
)
from tests.google_webhook import FAKE_HEALTH_USER_ID

URL = "https://lh3.googleusercontent.com/a/abc=s96-c"
STORED_AT = dt.datetime(2026, 12, 1, tzinfo=dt.UTC)


def picture_file(format="JPEG", size=(96, 96), **options):
    output = BytesIO()
    Image.new("RGB", size, "teal").save(output, format=format, **options)
    return output.getvalue()


JPEG = picture_file()


class FakeResponse:
    def __init__(self, status=200, body=JPEG):
        self.status_code = status
        self._body = body
        self.chunk_sizes = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def iter_content(self, chunk_size):
        self.chunk_sizes.append(chunk_size)
        for start in range(0, len(self._body), chunk_size):
            yield self._body[start : start + chunk_size]


@pytest.fixture
def google(monkeypatch):
    """Google's image host, answering with whatever the test sets."""
    host = SimpleNamespace(response=FakeResponse(), asked=[])

    def get(url, **options):
        host.asked.append((url, options))
        if isinstance(host.response, Exception):
            raise host.response
        return host.response

    monkeypatch.setattr(picture_module.requests, "get", get)
    return host


def test_a_picture_is_fetched_at_a_larger_size_without_redirects(google):
    assert fetch_picture(URL) is not None

    url, options = google.asked[0]
    assert url == "https://lh3.googleusercontent.com/a/abc=s128-c"
    assert options["allow_redirects"] is False


def test_the_download_can_neither_hang_nor_fill_memory(google):
    """Sign-in waits for it, and only a streamed body can be cut off for size."""
    fetch_picture(URL)

    _, options = google.asked[0]
    assert options["timeout"] == PICTURE_TIMEOUT_SECONDS
    assert options["stream"] is True
    assert google.response.chunk_sizes == [16 * 1024]


def test_a_picture_arriving_in_pieces_is_put_together(google):
    output = BytesIO()
    Image.effect_noise((300, 300), 100).save(output, format="PNG")
    google.response = FakeResponse(body=output.getvalue())
    pieces = list(google.response.iter_content(16 * 1024))
    assert len(pieces) > 2

    assert fetch_picture(URL) is not None


def test_a_black_and_white_picture_shrinks_to_greys(google):
    """Shrunk as it is, it could only drop pixels and would come out jagged."""
    stripes = Image.new("1", (512, 512))
    stripes.putdata([column % 2 for _ in range(512) for column in range(512)])
    output = BytesIO()
    stripes.save(output, format="PNG")
    google.response = FakeResponse(body=output.getvalue())

    with Image.open(BytesIO(fetch_picture(URL).image)) as stored:
        assert 100 < stored.getpixel((64, 64))[0] < 155


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(JPEG.ljust(PICTURE_MAX_BYTES, b"x"), id="bytes"),
        pytest.param(picture_file("PNG", size=(PICTURE_MAX_SIDE, 1)), id="side"),
    ],
)
def test_a_picture_exactly_at_a_limit_is_accepted(google, body):
    google.response = FakeResponse(body=body)

    assert fetch_picture(URL) is not None


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(b"RIFF\x00\x00\x00\x00WAVEfmt ", id="a sound in the same container"),
        pytest.param(b"JUNK\x00\x00\x00\x00WEBPVP8 ", id="no container"),
    ],
)
def test_webp_needs_both_of_its_markers(data):
    assert image_format(data) is None


@pytest.mark.parametrize("format", ["JPEG", "PNG", "WEBP"])
def test_only_the_decoder_for_the_announced_format_may_run(google, monkeypatch, format):
    """Untrusted bytes must not reach the many other decoders Pillow has."""
    allowed = []
    real_open = Image.open

    def spy(file, mode="r", formats=None):
        allowed.append(formats)
        return real_open(file, mode, formats)

    monkeypatch.setattr(picture_module.Image, "open", spy)
    google.response = FakeResponse(body=picture_file(format))

    assert fetch_picture(URL) is not None
    assert allowed == [[format]]


@pytest.mark.parametrize(
    "url",
    [
        None,
        "",
        "http://lh3.googleusercontent.com/a",
        "https://evil.example/a",
        "https://googleusercontent.com.evil.example/a",
        "https://evilgoogleusercontent.com/a",
        "https://1.2.3.4.bc.googleusercontent.com/a",
        "https://lh3.googleusercontent.com@evil.example/a",
        "https://127.0.0.1/a",
    ],
)
def test_no_other_address_is_contacted(google, url):
    assert fetch_picture(url) is None
    assert google.asked == []


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(status=302),
        FakeResponse(status=404),
        FakeResponse(body=b""),
        FakeResponse(body=b"<svg xmlns='http://www.w3.org/2000/svg'/>"),
        FakeResponse(body=b"<html><script>alert(1)</script></html>"),
        FakeResponse(body=picture_file("GIF")),
        FakeResponse(body=JPEG[:4] + b"<script>alert(1)</script>"),
        FakeResponse(body=JPEG[: len(JPEG) // 2]),
        FakeResponse(body=JPEG + b"x" * PICTURE_MAX_BYTES),
        FakeResponse(body=picture_file("PNG", size=(PICTURE_MAX_SIDE + 1, 1))),
        requests.Timeout("slow"),
    ],
)
def test_an_unusable_answer_gives_no_picture_and_no_error(google, response):
    google.response = response

    assert fetch_picture(URL) is None


@pytest.mark.parametrize("format", ["JPEG", "PNG", "WEBP"])
def test_every_accepted_format_is_stored_as_a_small_png(google, format):
    google.response = FakeResponse(body=picture_file(format, size=(400, 200)))
    picture = fetch_picture(URL)

    assert picture.content_type == "image/png"
    with Image.open(BytesIO(picture.image)) as stored:
        assert stored.format == "PNG"
        assert stored.size == (128, 64)
        red, green, blue, alpha = stored.getpixel((5, 5))
    assert (red < 10, 120 < green < 136, 120 < blue < 136, alpha) == (
        True,
        True,
        True,
        255,
    )


def test_nothing_but_the_pixels_is_kept(google):
    text = PngInfo()
    text.add_text("Comment", "HIDDEN")
    exif = Image.Exif()
    exif[0x010E] = "HIDDEN"
    for body in (
        picture_file("PNG", pnginfo=text, icc_profile=b"HIDDEN"),
        picture_file("JPEG", exif=exif, comment=b"HIDDEN"),
        JPEG + b"HIDDEN",
    ):
        assert b"HIDDEN" in body or b"iCCP" in body
        google.response = FakeResponse(body=body)
        picture = fetch_picture(URL)

        assert b"HIDDEN" not in picture.image
        with Image.open(BytesIO(picture.image)) as stored:
            stored.load()
            assert stored.info == {}


class FakeAvatars:
    def __init__(self, stored=None):
        self.stored = stored
        self.saved = []

    def get(self, health_user_id):
        return self.stored

    def updated_at(self, health_user_id):
        return self.stored and self.stored.updated_at

    def save(self, health_user_id, picture):
        self.saved.append((health_user_id, picture))


@pytest.fixture
def signed_in():
    def client_over(stored=None):
        user = User(
            health_user_id=FAKE_HEALTH_USER_ID, refresh_token_enc=b"", granted_scopes=""
        )
        app.dependency_overrides[current_user] = lambda: user
        app.dependency_overrides[get_avatar_repository] = lambda: FakeAvatars(stored)
        return TestClient(app)

    yield client_over
    app.dependency_overrides.clear()


def test_the_picture_needs_a_session(client):
    assert client.get("/auth/avatar").status_code == 401


def test_without_a_picture_the_dashboard_is_told_so(signed_in):
    client = signed_in()

    assert client.get("/auth/me").json()["avatar_updated_at"] is None
    assert client.get("/auth/avatar").status_code == 404


def test_the_stored_picture_is_served_as_the_type_it_is(signed_in):
    client = signed_in(
        Avatar(
            health_user_id=FAKE_HEALTH_USER_ID,
            content_type="image/png",
            image=b"png",
            updated_at=STORED_AT,
        )
    )
    response = client.get("/auth/avatar")

    assert response.content == b"png"
    assert response.headers["content-type"] == "image/png"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "private" in response.headers["cache-control"]
    assert client.get("/auth/me").json()["avatar_updated_at"].startswith("2026-12-01")


@pytest.mark.parametrize("reachable", [True, False])
def test_signing_in_works_with_or_without_the_picture(google, reachable):
    """The session is what matters; a picture that fails keeps the last one."""
    if not reachable:
        google.response = requests.ConnectionError("down")
    avatars, users = FakeAvatars(), []
    app.dependency_overrides[get_oauth_client] = lambda: SimpleNamespace(
        exchange_code=lambda *_: SimpleNamespace(token="t"),
        fetch_health_user_id=lambda _: FAKE_HEALTH_USER_ID,
        identity_claims=lambda _: ("sub", "a@example.com", "Ada", URL),
    )
    app.dependency_overrides[get_user_repository] = lambda: SimpleNamespace(
        upsert=lambda **fields: users.append(fields)
    )
    app.dependency_overrides[get_avatar_repository] = lambda: avatars
    state = get_session_codec().issue(
        "state", STATE_AUDIENCE, STATE_TTL, claims={CODE_VERIFIER_CLAIM: "verifier"}
    )
    client = TestClient(app, cookies={OAUTH_STATE_COOKIE: state})
    try:
        response = client.get(
            "/auth/google/callback?code=c&state=state", follow_redirects=False
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 307
    assert users[0]["display_name"] == "Ada"
    assert len(avatars.saved) == (1 if reachable else 0)
