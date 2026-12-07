from bs4 import BeautifulSoup
from requests.exceptions import SSLError

from ..models import Citation
from ..utils import session
from ..utils.encoding import declared_charset
from ..utils.errors import FetchError
from ..utils.http import CitationResponseTimeout, CitationResponseTooLarge


def _is_pdf(response):
    media_type = response.headers.get("Content-Type", "").split(";", 1)[0]
    return media_type.strip().lower() == "application/pdf"


class Download:
    def __init__(self):
        pass

    def apply(self, citation: Citation) -> Citation:
        """Fetch citation headers and read the body only if needed."""
        if "url" not in citation:
            return citation

        try:
            response = session.get(
                citation.url,
                wants_body=lambda reply: reply.status_code == 200
                and not _is_pdf(reply),
            )
        except CitationResponseTooLarge:
            # Other providers can still supply metadata for this URL.
            return citation
        except CitationResponseTimeout as error:
            raise FetchError(citation.url, {"type": "Timeout"}) from error
        except SSLError as error:
            raise FetchError(citation.url, {"type": "SSLError"}) from error

        if response.status_code != 200:
            return citation

        citation.raw["downloaded"] = response
        citation.raw["downloaded_source_url"] = citation.url
        if _is_pdf(response):
            citation.raw["pdf_urls"] = (citation.url, response.url)
        else:
            citation.raw["soup"] = BeautifulSoup(
                response.content,
                "html.parser",
                from_encoding=declared_charset(response),
            )

        return citation
