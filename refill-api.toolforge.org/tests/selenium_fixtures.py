"""Replace outbound I/O in the Selenium worker configured by Compose."""

import json
from io import BytesIO
from types import SimpleNamespace
from urllib.parse import unquote_plus, urlsplit

from celery.signals import worker_init
from refill import tasks
from refill.dataparsers import Citoid
from refill.utils import session
from requests import Response
from urllib3 import HTTPResponse

EXAMPLE = "https://example.com/"
WEB = f"{EXAMPLE}selenium-web"
JOURNAL = f"{EXAMPLE}selenium-journal"
FAILED = "https://example.invalid/nope"
PAGES = {
    "Main Page": "Main page of the English Wikipedia\n<ref>https://example.com/</ref>",
    "Test": "Test page for Selenium.\n<ref>https://example.com/</ref>",
    "Example": "Example page.\n<ref>https://example.com/</ref>",
    "Wikipedia:Sandbox": "Sandbox text.",
    "Chronological summary of the 2026 Asian Games": (
        "Asian Games\n"
        + "\n".join(f"<ref>{WEB}?ref={i}</ref>" for i in range(1, 64))
        + "\n== References ==\n{{Reflist}}"
    ),
}


class FixtureSite:
    def __init__(self, *, fam, code):
        if (fam, code) != ("wikipedia", "en"):
            raise AssertionError(f"Unregistered Selenium wiki: {fam}/{code}")
        self.family = SimpleNamespace(name=fam)
        self.code = self.lang = code

    def hostname(self):
        return "en.wikipedia.org"

    def path(self):
        return "/w/index.php"

    def protocol(self):
        return "https"

    def getcurrenttimestamp(self):
        return "20260102000000"


class FixturePage:
    def __init__(self, site, title):
        self.site = site
        self.name = title.replace("_", " ")
        if self.name not in PAGES:
            raise AssertionError(f"Unregistered Selenium page: {self.name}")
        timestamp = SimpleNamespace(totimestampformat=lambda: "20260101000000")
        self.latest_revision = SimpleNamespace(timestamp=timestamp)

    def title(self, underscore=False):
        return self.name.replace(" ", "_") if underscore else self.name

    def get(self):
        return PAGES[self.name]


def html_title(url):
    parts = urlsplit(url)
    if url in (EXAMPLE, EXAMPLE.rstrip("/")):
        return "Example Domain"
    if parts._replace(query="").geturl() == WEB:
        return "Fixture café report"
    if url == JOURNAL:
        return "Fixture journal article"
    if url == FAILED:
        return None
    raise AssertionError(f"Unregistered Selenium citation: {url}")


def fixture_get(url, *, stream=False, wants_body=None, headers=None):
    citoid_prefix = Citoid.ENDPOINT + "/mediawiki/"
    if url == "https://doi.org/10.1038/nature12373":
        assert headers == {"Accept": "application/x-research-info-systems"}
        body = (
            b"TY  - JOUR\nTI  - DOI fixture\n"
            b"UR  - https://example.com/selenium-doi\nER  - "
        )
        status, content_type = 200, "application/x-research-info-systems"
    elif url.startswith(citoid_prefix):
        source = unquote_plus(url.removeprefix(citoid_prefix))
        title = html_title(source)
        if source == JOURNAL:
            body = json.dumps(
                [
                    {
                        "itemType": "journalArticle",
                        "url": JOURNAL,
                        "title": title,
                        "publicationTitle": "Fixture Journal",
                        "PMCID": "7784226",
                    }
                ]
            ).encode()
            status = 200
        else:
            body, status = b"{}", 404
        content_type = "application/json"
    else:
        title = html_title(url)
        body, status = (
            (f"<title>{title}</title>".encode(), 200) if title else (b"", 404)
        )
        content_type = "text/html; charset=utf-8"

    response = Response()
    response.status_code = status
    response.url = url
    response.headers["Content-Type"] = content_type
    response.encoding = "utf-8"
    if stream:
        response.raw = HTTPResponse(
            body=BytesIO(body), preload_content=False, status=status
        )
    else:
        response._content = body if wants_body is None or wants_body(response) else b""
        response._content_consumed = True
    return response


@worker_init.connect
def install_fixtures(**_kwargs):
    # Install before prefork so every worker child uses the same fixtures.
    tasks.pywikibot.Site = FixtureSite
    tasks.pywikibot.Page = FixturePage
    session.get = fixture_get
