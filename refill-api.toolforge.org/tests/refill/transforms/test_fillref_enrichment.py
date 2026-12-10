from unittest.mock import patch

from refill.dataparsers import ArXiv, Citoid, Download, Title
from refill.transforms import FillRef
from refill.utils import Utils
from requests import RequestException

from ._helpers import ContextTestCase


class TestFillRefEnrichment(ContextTestCase):
    def test_optional_failure_rolls_back_metadata_and_later_provider_continues(self):
        def add_title(citation):
            citation.title = "Earlier title"
            citation.authors = [["Original", "Author"]]
            citation.raw["nested"] = {"parts": ["original"]}

        def fail(citation):
            citation.title = "Discard this title"
            citation.authors[0][0] = "Discard this name"
            citation.raw["ris"] = "Discard this RIS"
            citation.raw["nested"]["parts"].append("discard")
            raise RequestException("provider unavailable")

        def add_website(citation):
            self.assertNotIn("ris", citation.raw)
            self.assertEqual(citation.raw["nested"], {"parts": ["original"]})
            citation.website = "Later provider"

        chain = [Title(), Citoid(), ArXiv()]
        with (
            patch("refill.transforms.fillref.DefaultChain", chain),
            patch.object(chain[0], "apply", side_effect=add_title),
            patch.object(chain[1], "apply", side_effect=fail),
            patch.object(chain[2], "apply", side_effect=add_website),
        ):
            result = self.apply(FillRef(self.context), "<ref>https://example.org</ref>")

        self.assertEqual(
            Utils.unmarkWikicode(result),
            "<ref>{{Cite web|url=https://example.org|title=Earlier title"
            "|first=Original|last=Author|website=Later provider}}</ref>",
        )
        self.assertEqual(self.context.errors, [])

    def test_required_download_failure_is_reported(self):
        download = Download()
        reference = "[https://example.org Title]"
        with (
            patch("refill.transforms.fillref.DefaultChain", [download]),
            patch.object(download, "apply", side_effect=ValueError("fetch failed")),
        ):
            result = self.apply(FillRef(self.context), f"<ref>{reference}</ref>")

        self.assertIn(f"<ref>RFLe0LFR{reference}</ref>", result)
        self.assertEqual(self.context.errors[0]["type"], "ValueError")

    def test_optional_provider_defect_surfaces_as_a_reference_error(self):
        provider = Citoid()
        reference = "[https://example.org Title]"
        with (
            patch("refill.transforms.fillref.DefaultChain", [provider]),
            patch.object(provider, "apply", side_effect=TypeError("provider defect")),
        ):
            result = self.apply(FillRef(self.context), f"<ref>{reference}</ref>")
        self.assertIn(f"<ref>RFLe0LFR{reference}</ref>", result)
        self.assertEqual(self.context.errors[0]["type"], "TypeError")

    def test_optional_provider_data_error_preserves_original_reference_metadata(self):
        provider = Citoid()

        def fail(citation):
            citation.title = "Discard this title"
            raise ValueError("Invalid provider data")

        with (
            patch("refill.transforms.fillref.DefaultChain", [provider]),
            patch.object(provider, "apply", side_effect=fail),
        ):
            result = self.apply(
                FillRef(self.context), "<ref>[https://example.org Example]</ref>"
            )
        self.assertEqual(
            Utils.unmarkWikicode(result),
            "<ref>{{Cite web|url=https://example.org|title=Example}}</ref>",
        )
        self.assertEqual(self.context.errors, [])
