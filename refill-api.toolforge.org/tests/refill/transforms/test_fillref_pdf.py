from unittest.mock import Mock, patch

from refill.dataparsers import Citoid, Download, ParseURL, Title
from refill.transforms import FillRef
from refill.utils import Utils

from ._helpers import ContextTestCase

DOC_URL = "https://example.org/medal-results.pdf"


class TestFillRefPdf(ContextTestCase):
    def fill_pdf(self, reference, content_type, citoid):
        document = Mock(
            status_code=200,
            url=DOC_URL,
            headers={"Content-Type": content_type},
            content=b"%PDF-1.7",
        )
        document.raw.read.return_value = document.content
        chain = [ParseURL(), Download(), Title(), Citoid()]
        with (
            patch("refill.transforms.fillref.DefaultChain", chain),
            patch("refill.utils.session.get", side_effect=[document, citoid]),
        ):
            return self.apply(FillRef(self.context), reference)

    def test_untitled_pdf_keeps_reference_and_reports_missing_pdf_title(self):
        reference = f"<ref>{DOC_URL} {{{{Bare URL PDF|date=October 2026}}}}</ref>"
        unsupported = Mock(status_code=415)
        unsupported.json.return_value = {"contentType": "application/pdf"}
        cases = (
            ("application/pdf", Mock(status_code=503)),
            ("application/octet-stream", unsupported),
        )
        for content_type, citoid in cases:
            with self.subTest(content_type=content_type):
                result = self.fill_pdf(reference, content_type, citoid)
                self.assertEqual(Utils.unmarkWikicode(result), reference)
                self.assertIn("RFLe", result)
                self.assertEqual(
                    self.context.errors[-1]["type"], "MissingPdfTitleError"
                )
                self.assertEqual(self.context.changes, [])

    def test_pdf_uses_authored_title_or_title_from_metadata(self):
        citoid = Mock(status_code=200)
        citoid.json.return_value = [
            {"itemType": "webpage", "title": "Title from provider"}
        ]
        for reference, title in (
            (f"<ref>[{DOC_URL} Official results]</ref>", "Official results"),
            (f"<ref>{DOC_URL}</ref>", "Title from provider"),
        ):
            with self.subTest(reference=reference):
                result = self.fill_pdf(reference, "application/pdf", citoid)
                self.assertEqual(
                    Utils.unmarkWikicode(result),
                    f"<ref>{{{{Cite web|url={DOC_URL}|title={title}}}}}</ref>",
                )
                self.assertEqual(self.context.errors, [])

    def test_pdf_suffix_alone_leaves_generic_missing_title(self):
        reference = f"<ref>{DOC_URL}</ref>"
        result = self.fill_pdf(reference, "text/html", Mock(status_code=503))
        self.assertEqual(Utils.unmarkWikicode(result), reference)
        self.assertEqual(self.context.errors[0]["type"], "NoTitleError")
