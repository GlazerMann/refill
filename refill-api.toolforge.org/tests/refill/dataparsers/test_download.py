import unittest
from types import SimpleNamespace
from unittest.mock import patch

from refill.dataparsers import Citoid, Download, ParseURL
from refill.models import Citation, Context
from refill.transforms import FillRef
from refill.utils.errors import FetchError
from refill.utils.http import CitationResponseTooLarge
from requests.exceptions import SSLError


class TestDownload(unittest.TestCase):
    @patch("refill.dataparsers.download.session.get")
    def test_success_stores_response_and_parsed_html(self, get):
        get.return_value = SimpleNamespace(status_code=200, text="<title>Hello</title>")
        citation = Citation(url="https://example.org")
        self.assertIs(Download().apply(citation), citation)
        self.assertIs(citation.raw["downloaded"], get.return_value)
        self.assertEqual(citation.raw["soup"].title.string, "Hello")
        get.assert_called_once_with(citation.url)

    @patch("refill.dataparsers.download.session.get")
    def test_non_success_leaves_citation_unchanged(self, get):
        get.return_value.status_code = 404
        citation = Citation(url="https://example.org")
        Download().apply(citation)
        self.assertNotIn("downloaded", citation.raw)

    @patch("refill.dataparsers.download.session.get")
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
        context.transforms = [FillRef(context)]
        chain = [ParseURL(), Download(), Citoid()]
        with patch("refill.transforms.fillref.DefaultChain", chain):
            context.applyTransforms("<ref>https://example.org/document</ref>")
        result = context.getResult()
        self.assertEqual(result["errors"], [])
        self.assertIn("|title=Metadata title", result["wikicode"])
        self.assertTrue(get.call_args.args[0].startswith(Citoid.ENDPOINT + "/"))

    @patch(
        "refill.dataparsers.download.session.get",
        side_effect=SSLError("bad certificate"),
    )
    def test_ssl_failure_has_url_and_error_type(self, get):
        with self.assertRaises(FetchError) as caught:
            Download().apply(Citation(url="https://example.org"))
        self.assertEqual(str(caught.exception), "https://example.org")
        self.assertEqual(caught.exception.info, {"type": "SSLError"})

    @patch("refill.dataparsers.download.session.get")
    def test_missing_url_does_not_fetch(self, get):
        Download().apply(Citation())
        get.assert_not_called()
