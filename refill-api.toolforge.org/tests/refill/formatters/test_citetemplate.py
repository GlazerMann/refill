import unittest
from datetime import date
from unittest.mock import Mock

from refill.formatters import CiteTemplate
from refill.models import Citation


class TestCiteTemplate(unittest.TestCase):
    def setUp(self):
        context = Mock()
        context.getPage.return_value = False
        context.getDateFormat.return_value = "dmy"
        self.formatter = CiteTemplate(context)

    def test_web_citation_includes_title_url_and_formatted_date(self):
        citation = Citation(
            url="https://example.org", title="Example", date=date(2001, 2, 3)
        )
        self.assertEqual(
            self.formatter.format(citation),
            "{{Cite web|url=https://example.org|title=Example|date=3 February 2001}}",
        )

    def test_default_format_applies_to_all_citation_dates(self):
        self.formatter._ctx.getPage.return_value = Mock(site=Mock(lang="hr"))
        self.formatter._ctx.getDateFormat.return_value = False
        citation = Citation(
            title="Example",
            date=date(2015, 6, 17),
            archivedate=date(2016, 1, 5),
            accessdate=date(2025, 5, 1),
        )
        self.assertEqual(
            self.formatter.format(citation),
            "{{Cite web|title=Example|date=2015-06-17"
            "|archive-date=2016-01-05|access-date=2025-05-01}}",
        )

    def test_article_includes_multiple_authors_and_archive(self):
        citation = Citation(
            type="journalArticle",
            title="Paper",
            authors=["Alice", "Bob"],
            archiveurl="https://archive.org/a",
            journal="Journal",
        )
        result = self.formatter.format(citation)
        self.assertEqual(
            result,
            "{{Cite journal|archive-url=https://archive.org/a|title=Paper"
            "|author1=Alice|author2=Bob|journal=Journal}}",
        )

    def test_unknown_type_uses_web_fallback(self):
        citation = Citation(type="unknown", title="Title")
        self.assertEqual(self.formatter.format(citation), "{{Cite web|title=Title}}")

    def test_name_pairs_and_editors(self):
        citation = Citation(authors=[["Jane", "Smith"]], editors=["Editor"])
        self.assertEqual(
            self.formatter.format(citation),
            "{{Cite web|first=Jane|last=Smith|editor=Editor}}",
        )

    def test_explicit_live_archive_and_short_editor_name(self):
        citation = Citation(
            type="magazineArticle",
            title="Article",
            archiveurl="https://archive.org/a",
            deadurl=False,
            editors=[["Jane"]],
        )
        result = self.formatter.format(citation)
        self.assertTrue(result.startswith("{{Cite news|"))
        self.assertIn("|url-status=live", result)
        self.assertIn("|editor-first=Jane", result)
