import unittest

from bs4 import BeautifulSoup
from refill.dataparsers import ArchiveIs

from ._helpers import parsed_citation


class TestArchiveIs(unittest.TestCase):
    def test_extracts_original_and_normalizes_timestamp(self):
        citation = parsed_citation("https://archive.is/example")
        citation.raw["soup"] = BeautifulSoup(
            '<input id="SHARE_LONGLINK" value="http://archive.is/2020.01.02-030405/https://example.org/page">',
            "html.parser",
        )
        ArchiveIs().apply(citation)
        self.assertEqual(citation.url, "https://example.org/page")
        self.assertEqual(
            citation.archiveurl,
            "https://archive.is/20200102030405/https://example.org/page",
        )

        self.assertEqual(citation.archivedate.isoformat(), "2020-01-02")
        self.assertEqual(citation.raw["parsedUrl"].host, "example.org")
        self.assertNotIn("soup", citation.raw)

    def test_other_domains_are_ignored(self):
        citation = parsed_citation("https://example.org/a")
        citation.raw["soup"] = BeautifulSoup(
            '<input id="SHARE_LONGLINK" value="x">', "html.parser"
        )
        ArchiveIs().apply(citation)
        self.assertEqual(citation.url, "https://example.org/a")
        self.assertNotIn("archiveurl", citation)

    def test_missing_share_link_is_ignored(self):
        citation = parsed_citation("https://archive.is/example")
        citation.raw["soup"] = BeautifulSoup("", "html.parser")
        self.assertIs(ArchiveIs().apply(citation), citation)
        self.assertNotIn("archiveurl", citation)
