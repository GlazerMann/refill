import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from refill.dataparsers import Citoid, Download, ParseURL
from refill.models import Citation, Context
from refill.transforms import FillRef
from refill.utils import session
from refill.utils.errors import FetchError
from refill.utils.http import CitationResponseTimeout, CitationResponseTooLarge
from requests import Response
from requests.exceptions import SSLError


def make_response(status, url="https://example.org", media_type="text/html", body=b""):
    response = Response()
    response.status_code = status
    response.url = url
    response.headers["Content-Type"] = media_type
    response.raw = Mock()
    response.raw.stream.return_value = iter((body,))
    return response


class TestDownload(unittest.TestCase):
    @patch.object(session._adapter, "send")
    def test_success_stores_response_and_parsed_html(self, send):
        reply = make_response(200, body=b"<title>Hello</title>")
        send.return_value = reply
        citation = Citation(url="https://example.org")
        self.assertIs(Download().apply(citation), citation)
        self.assertIs(citation.raw["downloaded"], reply)
        self.assertEqual(citation.raw["soup"].title.string, "Hello")
        self.assertEqual(citation.raw["downloaded_source_url"], citation.url)
        reply.raw.stream.assert_called_once()

    @patch("refill.dataparsers.download.BeautifulSoup")
    @patch.object(session._adapter, "send")
    def test_uses_pdf_response_headers_without_reading_the_body(self, send, parse_html):
        reply = make_response(
            200, "https://example.org/report.pdf", "Application/PDF; charset=binary"
        )
        send.return_value = reply
        citation = Citation(url="https://example.org/report")
        Download().apply(citation)
        self.assertEqual(citation.raw["pdf_urls"], (citation.url, reply.url))
        self.assertIs(citation.raw["downloaded"], reply)
        reply.raw.close.assert_called_once()
        reply.raw.stream.assert_not_called()
        parse_html.assert_not_called()

    @patch.object(session._adapter, "send")
    def test_non_success_leaves_citation_unchanged_without_reading_body(self, send):
        reply = make_response(404)
        send.return_value = reply
        citation = Citation(url="https://example.org")
        Download().apply(citation)
        self.assertNotIn("downloaded", citation.raw)
        reply.raw.stream.assert_not_called()
        reply.raw.close.assert_called_once()

    def test_fetch_errors_keep_the_kind_and_source_url(self):
        url = "https://example.org"
        for error, kind in (
            (SSLError("bad certificate"), "SSLError"),
            (CitationResponseTimeout("deadline"), "Timeout"),
        ):
            with self.subTest(kind=kind), patch.object(
                session, "get", side_effect=error
            ):
                with self.assertRaises(FetchError) as caught:
                    Download().apply(Citation(url=url))
                self.assertEqual(str(caught.exception), url)
                self.assertEqual(caught.exception.info, {"type": kind})

    @patch.object(session, "get")
    def test_oversize_download_leaves_citoid_available(self, get):
        get.side_effect = [
            CitationResponseTooLarge("fixture exceeded limit"),
            SimpleNamespace(
                status_code=200,
                json=lambda: [{"itemType": "webpage", "title": "Metadata title"}],
            ),
        ]
        context = Context()
        self.addCleanup(context.executor.shutdown)
        context.setPreferences({"addAccessDates": True})
        context.transforms = [FillRef(context)]
        chain = [ParseURL(), Download(), Citoid()]
        with patch("refill.transforms.fillref.DefaultChain", chain):
            context.applyTransforms("<ref>https://example.org/document</ref>")
        result = context.getResult()
        self.assertEqual(result["errors"], [])
        self.assertIn("|title=Metadata title", result["wikicode"])
        self.assertNotIn("accessdate", result["wikicode"])
        self.assertTrue(get.call_args.args[0].startswith(Citoid.ENDPOINT + "/"))

    @patch.object(session, "get")
    def test_missing_url_does_not_fetch(self, get):
        Download().apply(Citation())
        get.assert_not_called()
