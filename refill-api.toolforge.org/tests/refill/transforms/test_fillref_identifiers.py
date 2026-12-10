from unittest.mock import patch

from refill.transforms import FillRef
from refill.utils import Utils

from ._helpers import ContextTestCase


class TestFillRefIdentifiers(ContextTestCase):
    def test_titled_citations_can_use_identifiers_without_urls(self):
        self.context.setPreferences({"addAccessDates": True})
        for identifier in ("doi=10.1234/test", "pmid=123456", "pmc=123456"):
            with self.subTest(identifier=identifier):
                text = f"<ref>{{{{Cite journal|{identifier}|title=Example}}}}</ref>"
                with patch("refill.transforms.fillref.DefaultChain", []):
                    result = self.apply(FillRef(self.context), text)
                self.assertIn("RFLc", result)
                self.assertEqual(
                    Utils.unmarkWikicode(result),
                    f"<ref>{{{{Cite journal|title=Example|{identifier}" + "}}</ref>",
                )

    def test_identifier_still_requires_title(self):
        reference = "{{Cite journal|doi=10.1234/test}}"
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(FillRef(self.context), f"<ref>{reference}</ref>")
        self.assertIn(f"<ref>RFLe0LFR{reference}</ref>", result)
        self.assertEqual(self.context.errors[0]["type"], "NoTitleError")

    def test_cite_web_without_url_is_preserved(self):
        reference = "{{Cite web|doi=10.1234/test|title=Example}}"
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(FillRef(self.context), f"<ref>{reference}</ref>")
        self.assertEqual(result, f"<ref>RFLe0LFR{reference}</ref>")
        self.assertEqual(self.context.errors[0]["type"], "NoTitleError")
