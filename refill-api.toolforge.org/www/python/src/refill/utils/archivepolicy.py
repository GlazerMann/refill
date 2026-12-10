"""Recognize deprecated Archive.today destinations without contacting them."""

from urllib.parse import urlsplit

from requests import Session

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


class ArchiveAwareSession(Session):
    """A requests Session that refuses to contact deprecated archives, including via redirects."""

    def send(self, request, **kwargs):
        reject_deprecated_archive(request.url)
        return super().send(request, **kwargs)


def reference_has_deprecated_archive(contents):
    if any(
        is_deprecated_archive(link.url) for link in contents.ifilter_external_links()
    ):
        return True
    link_parameters = {"url", "archiveurl", "archive-url", "chapter-url", "chapterurl"}
    return any(
        is_deprecated_archive(param.value)
        for template in contents.ifilter_templates()
        for param in template.params
        if str(param.name).strip().lower() in link_parameters
    )
