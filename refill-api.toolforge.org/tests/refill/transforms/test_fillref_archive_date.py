from datetime import date
from unittest.mock import Mock, patch

from refill.transforms import FillRef

from ._helpers import ContextTestCase


class TestFillRefArchiveDate(ContextTestCase):
    def test_missing_capture_date_preserves_reference(self):
        reference = (
            "[https://example.org/a A] {{Webarchive|url=https://web.archive.org/a}}"
        )
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(
                FillRef(self.context),
                f"<ref>{reference}</ref><ref>[https://example.org/b B]</ref>",
            )
        self.assertIn(f"<ref>RFLe0LFR{reference}</ref>", result)
        self.assertIn("{{Cite web|url=https://example.org/b|title=B}}", result)
        self.assertEqual(self.context.errors[0]["type"], "MissingArchiveDateError")

    def test_malformed_capture_date_keeps_cleanup_banner(self):
        reference = (
            "[https://example.org/a A] "
            "{{Webarchive|url=https://web.archive.org/a|date=2024}}"
        )
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(
                FillRef(self.context),
                f"{{{{Linkrot}}}}<ref>{reference}</ref><ref>[https://example.org/b B]</ref>",
            )
        self.assertIn("{{Linkrot}}", result)
        self.assertIn(f"<ref>RFLe0LFR{reference}</ref>", result)
        self.assertIn("{{Cite web|url=https://example.org/b|title=B}}", result)
        self.assertEqual(self.context.errors[0]["type"], "MissingArchiveDateError")

    def test_identifier_only_archive_requires_capture_date(self):
        reference = (
            "{{Cite journal|doi=10.1234/test|title=Example}} "
            "{{Webarchive|url=https://web.archive.org/a}}"
        )
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(FillRef(self.context), f"<ref>{reference}</ref>")
        self.assertIn(f"<ref>RFLe0LFR{reference}</ref>", result)
        self.assertEqual(self.context.errors[0]["type"], "MissingArchiveDateError")

    def test_capture_date_from_wikitext_or_provider_is_accepted(self):
        for source in ("wikitext", "provider"):
            with self.subTest(source=source):
                archive = "https://web.archive.org/a"
                date_parameter = "|date=2024-01-02" if source == "wikitext" else ""
                reference = (
                    "[https://example.org/a A] "
                    f"{{{{Webarchive|url={archive}{date_parameter}}}}}"
                )
                provider = Mock()

                def supply_archive_evidence(citation):
                    # Keep the status determination independent of the date source.
                    citation.raw["url_status_observation"] = (
                        citation.url,
                        citation.url,
                        410,
                    )
                    if source == "provider":
                        citation.archivedate = date(2024, 1, 2)

                provider.apply.side_effect = supply_archive_evidence
                with patch("refill.transforms.fillref.DefaultChain", [provider]):
                    result = self.apply(
                        FillRef(self.context), f"<ref>{reference}</ref>"
                    )
                self.assertIn(f"|archiveurl={archive}", result)
                self.assertIn("|archivedate=2024-01-02", result)
                self.assertIn("RFLc", result)

    def test_relative_or_partial_dates_are_not_capture_dates(self):
        for value in ("today", "January 2024", "invalid-date"):
            with self.subTest(date=value):
                self.context.errors.clear()
                reference = (
                    "[https://example.org/a A] "
                    "{{Webarchive|url=https://web.archive.org/a|date=" + value + "}}"
                )
                with patch("refill.transforms.fillref.DefaultChain", []):
                    result = self.apply(
                        FillRef(self.context), f"<ref>{reference}</ref>"
                    )
                self.assertEqual(result, f"<ref>RFLe0LFR{reference}</ref>")
                self.assertEqual(
                    self.context.errors[0]["type"], "MissingArchiveDateError"
                )
