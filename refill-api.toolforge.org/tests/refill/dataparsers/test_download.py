import unittest
from types import SimpleNamespace
from unittest.mock import patch

from refill.dataparsers import Download
from refill.models import Citation
from refill.utils.errors import FetchError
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
