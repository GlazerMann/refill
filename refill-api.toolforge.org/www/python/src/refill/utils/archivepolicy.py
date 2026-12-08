"""Recognize deprecated Archive.today destinations without contacting them."""

from urllib.parse import urlsplit

ARCHIVE_TODAY_DOMAINS = frozenset(
    {
        "archive.today",
        "archive.is",
        "archive.fo",
        "archive.li",
        "archive.md",
        "archive.ph",
        "archive.vn",
    }
)


class DeprecatedArchiveError(Exception):
    """An Archive.today link needs manual review."""


def is_deprecated_archive(url):
    """Match the actual hostname, not text in a path, query or username."""
    try:
        host = urlsplit(str(url).strip()).hostname
    except ValueError:
        return False
    if not host:
        return False
    host = host.rstrip(".").lower()
    return any(
        host == domain or host.endswith("." + domain)
        for domain in ARCHIVE_TODAY_DOMAINS
    )


def reject_deprecated_archive(url):
    if is_deprecated_archive(url):
        raise DeprecatedArchiveError()
