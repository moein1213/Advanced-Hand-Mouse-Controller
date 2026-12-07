"""Strict allowlist validation and resilient launching for external HTTPS URLs."""

from __future__ import annotations

import logging
import webbrowser
from collections.abc import Callable
from urllib.parse import urlsplit


ALLOWED_EXTERNAL_HOSTS: frozenset[str] = frozenset(
    {
        "github.com",
        "www.github.com",
        "linkedin.com",
        "www.linkedin.com",
    }
)

_LOGGER = logging.getLogger("hand.external_links")


def _has_clean_url_characters(url: object) -> bool:
    if not isinstance(url, str) or not url:
        return False
    if "\\" in url or any(ch.isspace() for ch in url):
        return False
    return all(ord(ch) >= 32 and ord(ch) != 127 for ch in url)


def is_allowed_external_url(url: str) -> bool:
    """Allow only HTTPS URLs on exact trusted GitHub or LinkedIn hosts."""
    if not _has_clean_url_characters(url):
        return False
    parsed = urlsplit(url)
    if parsed.scheme.lower() != "https" or parsed.port is not None:
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    host = (parsed.hostname or "").lower()
    return bool(host) and parsed.netloc.lower() == host and host in ALLOWED_EXTERNAL_HOSTS


IsAllowedExternalUrl = is_allowed_external_url


def open_external_url(
    url: str,
    opener: Callable[[str], bool] | None = None,
    logger: logging.Logger | None = None,
    on_error: Callable[[str], None] | None = None,
    blocked_message: str | None = None,
    failure_message: str | None = None,
) -> bool:
    """Validate and open an external URL safely, logging and surfacing failures."""
    active_logger = logger or _LOGGER
    if not is_allowed_external_url(url):
        active_logger.warning("Blocked disallowed external URL target: %r", url)
        if on_error is not None:
            on_error(blocked_message or f"Blocked untrusted external URL: {url}")
        return False

    launch = opener or (lambda target: webbrowser.open(target, new=2))
    try:
        opened = launch(url)
        if not opened:
            raise RuntimeError("System browser handler returned False.")
        return True
    except Exception as error:
        active_logger.exception("Failed to open external URL %s: %s", url, error)
        if on_error is not None:
            on_error(failure_message or f"Could not open browser for {url}")
        return False
