"""Fetching a user's Google account picture."""

import re
from dataclasses import dataclass
from io import BytesIO
from urllib.parse import urlsplit

import requests
from loguru import logger
from PIL import Image

from server.auth.const import (
    PICTURE_CONTENT_TYPE,
    PICTURE_HOSTS,
    PICTURE_MAX_BYTES,
    PICTURE_MAX_SIDE,
    PICTURE_PIXELS,
    PICTURE_TIMEOUT_SECONDS,
)


@dataclass(frozen=True)
class Picture:
    content_type: str
    image: bytes


def fetch_picture(url: str | None) -> Picture | None:
    """Download the picture at ``url``, or None if it cannot be had.

    Never raises: a missing picture must not stop someone signing in. Only
    Google's photo servers are contacted, without following redirects, and what
    they send is untrusted: see ``reencode``.
    """
    if not url:
        return None
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in PICTURE_HOSTS:
        logger.warning("account picture skipped: not on Google's photo servers")
        return None

    try:
        with requests.get(
            # Google sizes the image by this suffix; the default is small.
            re.sub(r"=s\d+-c$", f"=s{PICTURE_PIXELS}-c", url),
            timeout=PICTURE_TIMEOUT_SECONDS,
            allow_redirects=False,
            stream=True,
        ) as response:
            if response.status_code != 200:
                logger.warning(
                    "account picture skipped: status {}", response.status_code
                )
                return None
            image = b""
            for chunk in response.iter_content(chunk_size=16 * 1024):
                image += chunk
                if len(image) > PICTURE_MAX_BYTES:
                    logger.warning("account picture skipped: too large")
                    return None
    except requests.RequestException as error:
        # The type only: the message holds the picture's address.
        logger.warning("account picture skipped: {}", type(error).__name__)
        return None
    return reencode(image)


def image_format(data: bytes) -> str | None:
    """The format the first bytes announce, or None if it is not one we accept."""
    if data.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "WEBP"
    return None


def reencode(data: bytes) -> Picture | None:
    """Draw the picture again as a new PNG, or None if it is not a picture.

    Only the pixels survive: metadata, and anything hidden in or after the image
    data, is left behind. The first bytes decide the one decoder that may run.
    """
    accepted = image_format(data)
    if accepted is None:
        logger.warning("account picture skipped: not a JPEG, PNG or WebP")
        return None
    try:
        with Image.open(BytesIO(data), formats=[accepted]) as source:
            if max(source.size) > PICTURE_MAX_SIDE:
                logger.warning("account picture skipped: too many pixels")
                return None
            pixels = source.convert("RGBA")
        pixels.thumbnail((PICTURE_PIXELS, PICTURE_PIXELS))
        # A new image, because the converted one still carries the metadata.
        clean = Image.new("RGBA", pixels.size)
        clean.paste(pixels)
        output = BytesIO()
        clean.save(output, format="PNG")
    # A damaged file can raise almost anything, and sign-in must go on.
    except Exception as error:  # noqa: BLE001
        logger.warning("account picture skipped: {}", type(error).__name__)
        return None
    return Picture(PICTURE_CONTENT_TYPE, output.getvalue())
