import threading
import time
from copy import deepcopy
from datetime import date
from unittest.mock import Mock, patch

from refill.dataparsers import Citoid, Download, Title
from refill.models import Citation
from refill.transforms import FillRef
from refill.utils import NoTitleError, Utils

from ._helpers import ContextTestCase


class TestFillRef(ContextTestCase):
    def test_croatian_reference_uses_iso_date(self):
        self.context.attachPage(Mock(site=Mock(lang="hr")))
        inputWikitext = "<ref>https://ravnododna.com/denis-katanec-pejotl/</ref>"
        expectedWikitext = (
            "<ref>{{Cite web|url=https://ravnododna.com/denis-katanec-pejotl/"
            "|title=Denis Katanec Pejotl|date=2015-06-17}}</ref>"
        )
        parser = Mock()

        def add_metadata(citation):
            citation.title = "Denis Katanec Pejotl"
            citation.date = date(2015, 6, 17)

        parser.apply.side_effect = add_metadata
        with patch("refill.transforms.fillref.DefaultChain", [parser]):
            result = self.apply(FillRef(self.context), inputWikitext)
        self.assertEqual(Utils.unmarkWikicode(result), expectedWikitext)

    def test_formats_citation_and_removes_cleanup_template(self):
        transform = FillRef(self.context)
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(
                transform, "{{bare URLs}} <ref>[https://example.org Example]</ref>"
            )
        self.assertNotIn("{{bare URLs}}", result)
        self.assertIn(
            "RFLc0LFR{{Cite web|url=https://example.org|title=Example}}", result
        )
        changes = self.context.getResult()["changes"]
        self.assertEqual(len(changes), 1)
        self.assertEqual(changes[0]["old"], "[https://example.org Example]")

    def test_preserves_authored_news_and_book_templates(self):
        text = (
            "<ref>{{Cite news|title=News|url=https://example.org/news}}</ref>"
            "<ref>{{Cite book|title=Book|url=https://example.org/book}}</ref>"
        )
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(FillRef(self.context), text)

        self.assertEqual(
            Utils.unmarkWikicode(result),
            "<ref>{{Cite news|url=https://example.org/news|title=News}}</ref>"
            "<ref>{{Cite book|url=https://example.org/book|title=Book}}</ref>",
        )
        self.assertEqual(len(self.context.changes), 2)

    def test_uses_news_and_book_types_from_provider(self):
        text = (
            "<ref>https://example.org/news</ref>" "<ref>https://example.org/book</ref>"
        )

        def supply_metadata(citation):
            if citation.url.endswith("/news"):
                citation.type = "newspaperArticle"
                citation.title = "News"
            else:
                citation.type = "book"
                citation.title = "Book"

        provider = Mock()
        provider.apply.side_effect = supply_metadata
        with patch("refill.transforms.fillref.DefaultChain", [provider]):
            result = self.apply(FillRef(self.context), text)

        self.assertEqual(
            Utils.unmarkWikicode(result),
            "<ref>{{Cite news|url=https://example.org/news|title=News}}</ref>"
            "<ref>{{Cite book|url=https://example.org/book|title=Book}}</ref>",
        )

    def test_missing_title_reports_error_and_keeps_cleanup_template(self):
        transform = FillRef(self.context)
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(
                transform, "{{bare URLs}} <ref>https://example.org</ref>"
            )
        self.assertIn("{{bare URLs}}", result)
        self.assertIn("RFLe0LFR", result)
        self.assertEqual(self.context.errors[0]["type"], "NoTitleError")

    def test_failed_references_count_as_processed_progress(self):
        inputWikitext = (
            "<ref>https://example.org/success</ref>"
            "<ref>https://example.org/failure</ref>"
        )
        parser = Mock()

        def add_title(citation):
            if citation.url.endswith("/success"):
                citation.title = "Example"

        parser.apply.side_effect = add_title
        with patch("refill.transforms.fillref.DefaultChain", [parser]), patch.object(
            self.context, "reportProgress", wraps=self.context.reportProgress
        ) as report_progress:
            self.apply(FillRef(self.context), inputWikitext)

        fetching = [
            call.args
            for call in report_progress.call_args_list
            if call.args[0] == "FETCHING"
        ]
        self.assertEqual([call[1] for call in fetching], [0.5, 1])
        self.assertEqual(fetching[-1][2]["count"], 1)
        self.assertEqual(len(self.context.errors), 1)

    def test_publishes_rewrites_and_markers_together(self):
        snapshots = []
        task = Mock()
        task.update_state.side_effect = lambda *, state, meta: snapshots.append(
            deepcopy(meta)
        )
        self.context.attachTask(task)
        failed_url = "https://example.org/bad"
        text = "<ref>[https://example.org/good Good]</ref>" f"<ref>{failed_url}</ref>"
        with patch("refill.transforms.fillref.DefaultChain", []):
            self.apply(FillRef(self.context), text)

        fetching = [
            meta
            for meta in snapshots
            if meta["transforms"].get("FillRef", {}).get("state") == "FETCHING"
        ]
        self.assertEqual([meta["overall"]["percentage"] for meta in fetching], [0.5, 1])
        for finished_count, meta in enumerate(fetching, 1):
            self.assertEqual(len(meta["changes"]) + len(meta["errors"]), finished_count)
            for index, change in enumerate(meta["changes"]):
                self.assertIn(f'RFLc{index}LFR{change["new"]}', meta["markedWikicode"])
            for index, error in enumerate(meta["errors"]):
                self.assertEqual(error["type"], "NoTitleError")
                self.assertIn(f"RFLe{index}LFR{failed_url}", meta["markedWikicode"])
            self.assertEqual(
                Utils.unmarkWikicode(meta["markedWikicode"]), meta["wikicode"]
            )

    def test_failing_optional_provider_does_not_replace_earlier_metadata(self):
        def earlier(citation):
            citation.title = "Earlier title"
            citation.authors = ["Original author"]

        def later(citation):
            citation.title = "Discard this partial title"
            citation.authors.append("Discard this partial author")
            raise ValueError("incomplete provider response")

        chain = [Title(), Citoid()]
        with (
            patch("refill.transforms.fillref.DefaultChain", chain),
            patch.object(chain[0], "apply", side_effect=earlier),
            patch.object(chain[1], "apply", side_effect=later),
        ):
            result = self.apply(FillRef(self.context), "<ref>https://example.org</ref>")
        self.assertEqual(
            Utils.unmarkWikicode(result),
            "<ref>{{Cite web|url=https://example.org|title=Earlier title"
            "|author=Original author}}</ref>",
        )

    def test_hung_reference_times_out_instead_of_stalling_the_job(self):
        inputWikitext = (
            "<ref>https://example.org/fast</ref><ref>https://example.org/hung</ref>"
        )
        release = threading.Event()
        self.addCleanup(release.set)
        parser = Mock()

        def add_title_or_hang(citation):
            if citation.url.endswith("/hung"):
                release.wait(30)
            else:
                citation.title = "Fast"

        parser.apply.side_effect = add_title_or_hang
        started = time.monotonic()
        with patch("refill.transforms.fillref.DefaultChain", [parser]), patch(
            "refill.transforms.fillref.FILL_TIMEOUT_SECONDS", 0.5
        ):
            result = self.apply(FillRef(self.context), inputWikitext)
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(len(self.context.changes), 1)
        self.assertEqual(len(self.context.errors), 1)
        self.assertEqual(self.context.errors[0]["type"], "TimeoutError")
        self.assertIn("RFLe0LFR", result)
        self.assertEqual(
            self.context.transformMetadata["FillRef"]["percentage"],
            1,
        )

    def test_retrieved_citations_are_not_changed(self):
        transform = FillRef(self.context)
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(
                transform, "<ref>Retrieved [https://example.org Example]</ref>"
            )
        self.assertEqual(result, "<ref>Retrieved [https://example.org Example]</ref>")
        self.assertEqual(self.context.changes, [])

    def test_parser_error_is_returned_by_fulfill(self):
        transform = FillRef(self.context)
        parser = Mock()
        parser.apply.side_effect = ValueError("bad data")
        citation = Citation(url="https://example.org")
        with patch("refill.transforms.fillref.DefaultChain", [parser]):
            result = transform._fulfill(citation)
        self.assertFalse(result["successful"])
        self.assertEqual(str(result["error"]), "bad data")

    def test_fulfill_without_title_returns_no_title_error(self):
        transform = FillRef(self.context)
        citation = Citation(url="https://example.org")
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = transform._fulfill(citation)
        self.assertIsInstance(result["error"], NoTitleError)

    def test_unparsed_reference_keeps_cleanup_banner(self):
        text = "{{ Linkrot }} <ref>See https://example.org/a</ref><ref>[https://example.org/b B]</ref>"
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(FillRef(self.context), text)
        self.assertIn("{{ Linkrot }}", result)

    def test_unresolved_urls_in_skipped_templates_keep_cleanup_banner(self):
        for reference in (
            "{{Cite web|url=https://example.org/a|title= |language=en}}",
            "{{Example|url=https://example.org/a}}",
            "{{Example|source={{Wrapper|https://example.org/a}}}}",
        ):
            with self.subTest(reference=reference):
                text = f"{{{{Linkrot}}}} <ref>{reference}</ref>"
                text += "<ref>[https://example.org/b B]</ref>"
                with patch("refill.transforms.fillref.DefaultChain", []):
                    result = self.apply(FillRef(self.context), text)
                self.assertIn("{{Linkrot}}", result)
                self.assertIn(f"<ref>{reference}</ref>", result)
                self.assertIn("{{Cite web|url=https://example.org/b|title=B}}", result)

    def test_titled_skipped_citation_allows_cleanup_banner_removal(self):
        text = (
            "{{Linkrot}} "
            "<ref>{{Cite news|url=https://example.org/a|title=A|language=en}}</ref>"
            "<ref>[https://example.org/b B]</ref>"
        )
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(FillRef(self.context), text)
        self.assertNotIn("{{Linkrot}}", result)

    def test_titled_reference_without_archive_date_reports_archive_error(self):
        reference = "[https://example.org/a A] {{Webarchive|url=https://archive.is/a}}"
        text = f"<ref>{reference}</ref><ref>[https://example.org/b B]</ref>"
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(FillRef(self.context), text)
        self.assertIn(f"<ref>RFLe0LFR{reference}</ref>", result)
        self.assertIn("{{Cite web|url=https://example.org/b|title=B}}", result)
        self.assertEqual(self.context.errors[0]["type"], "MissingArchiveDateError")

    def test_bad_archive_date_does_not_prevent_other_reference_changes(self):
        text = (
            "<ref>https://example.org/a {{Webarchive|url=https://archive.is/a|date=}}</ref>"
            "<ref>[https://example.org/b B]</ref>"
        )
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(FillRef(self.context), text)
        self.assertIn("RFLe0LFR", result)
        self.assertIn("{{Cite web|url=https://example.org/b|title=B}}", result)

    def test_identifier_only_reference_needs_no_url_or_unverified_access_date(self):
        self.context.setPreferences({"addAccessDates": True})
        text = "<ref>{{Cite journal|doi=10.1234/test|title=Example}}</ref>"
        with patch("refill.transforms.fillref.DefaultChain", []):
            result = self.apply(FillRef(self.context), text)
        self.assertIn("{{Cite journal|title=Example|doi=10.1234/test}}", result)
        self.assertNotIn("accessdate", result)
        self.assertNotIn("access-date", result)

    def test_access_date_requires_successful_direct_download(self):
        citation_text = "<ref>[https://example.org Example]</ref>"
        for status, add_access_dates, expected_field in (
            (200, True, "|accessdate=2026-01-15"),
            (403, True, ""),
            (200, False, ""),
        ):
            with self.subTest(status=status, add_access_dates=add_access_dates):
                self.context.setPreferences({"addAccessDates": add_access_dates})
                response = Mock(
                    status_code=status,
                    text="<title>Example</title>",
                    url="https://example.org/",
                )
                response.raw.read.return_value = b"<title>Example</title>"
                response.headers = {}
                response.content = response.raw.read.return_value
                with (
                    patch("refill.transforms.fillref.DefaultChain", [Download()]),
                    patch(
                        "refill.dataparsers.download.session.get", return_value=response
                    ),
                    patch("refill.transforms.fillref.date", wraps=date) as clock,
                ):
                    clock.today.return_value = date(2026, 1, 15)
                    result = self.apply(FillRef(self.context), citation_text)
                self.assertEqual(
                    Utils.unmarkWikicode(result),
                    "<ref>{{Cite web|url=https://example.org|title=Example"
                    + expected_field
                    + "}}</ref>",
                )

    def test_access_date_tracks_downloaded_url_after_metadata_changes(self):
        self.context.setPreferences({"addAccessDates": True})
        response = Mock(
            status_code=200, text="", url="https://example.org/redirect-target"
        )
        response.raw.read.return_value = b""
        response.headers = {}
        response.content = b""
        for url, expect_access_date in (
            (response.url, True),
            ("https://example.com/unrelated", False),
        ):
            with self.subTest(url=url):
                provider = Mock()

                def replace_url(citation):
                    citation.url = url

                provider.apply.side_effect = replace_url
                with (
                    patch(
                        "refill.transforms.fillref.DefaultChain", [Download(), provider]
                    ),
                    patch(
                        "refill.dataparsers.download.session.get", return_value=response
                    ),
                ):
                    result = self.apply(
                        FillRef(self.context), "<ref>[https://example.org/a A]</ref>"
                    )
                self.assertIn(f"|url={url}|title=A", result)
                self.assertEqual("|accessdate=" in result, expect_access_date)
