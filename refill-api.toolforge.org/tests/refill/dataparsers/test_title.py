import unittest

from bs4 import BeautifulSoup
from refill.dataparsers import Title
from refill.models import Citation


class TestTitle(unittest.TestCase):
    def test_extracts_title(self):
        citation = Citation()
        citation.raw["soup"] = BeautifulSoup("<title> Article </title>", "html.parser")
        Title().apply(citation)
        self.assertEqual(citation.title, "Article")

    def test_missing_title_preserves_existing_title(self):
        citation = Citation(title="Existing")
        citation.raw["soup"] = BeautifulSoup("<p>text</p>", "html.parser")
        Title().apply(citation)
        self.assertEqual(citation.title, "Existing")

    def test_missing_soup_is_ignored(self):
        citation = Citation()
        self.assertIs(Title().apply(citation), citation)
