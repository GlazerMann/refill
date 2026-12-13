import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import Mock, patch

from celery.exceptions import Ignore
from refill import tasks
from refill.dataparsers import Citoid, ParseURL
from refill.utils.useragent import PYWIKIBOT_USER_AGENT_FORMAT
from requests import Timeout


class TestTasks(unittest.TestCase):
    def run_article(self, text, parsers):
        with (
            patch("refill.tasks.pywikibot.Site"),
            patch("refill.tasks.pywikibot.Page", return_value=None),
            patch.object(tasks.fixWikipage, "update_state"),
            patch("refill.transforms.fillref.DefaultChain", parsers),
            patch("refill.transforms.fillexternal.DefaultChain", parsers),
        ):
            return tasks.fixWikipage.run("Example", wikicode=text)

    def test_merge_after_enrichment_preserves_authored_text_on_second_pass(self):
        before = (
            "Café <!-- RFLc7LFR --> {{lang|fr|été}}\n"
            "<nowiki><ref>https://example.org/ignored</ref></nowiki>"
            "<ref>{{cite journal|title=Original|last=Li|year=1999|doi=10.1/x}}</ref>"
        )
        after = '<ref name="source"/><ref group="notes" name="source">Other</ref>'
        inputWikitext = (
            before
            + '<ref name="source">[https://example.org/a Report]</ref>'
            + "<ref>{{Cite web|url=https://example.org/a|title=Report}}</ref>"
            + after
        )
        expectedWikitext = (
            before
            + '<ref name="source">{{Cite web|url=https://example.org/a|title=Report}}</ref>'
            + '<ref name="source"/>'
            + after
        )
        for text in (inputWikitext, expectedWikitext):
            with self.subTest(text=text):
                result = self.run_article(text, [])
                self.assertEqual(result["errors"], [])
                self.assertEqual(result["wikicode"], expectedWikitext)

    @patch("refill.dataparsers.citoid.session.get")
    def test_provider_failure_preserves_reference_and_repairs_neighbor(self, get):
        inputWikitext = (
            "{{Bare URLs}}<ref>https://example.org/a</ref> and "
            "<ref>[https://example.org/b Editor title]</ref>"
        )
        expectedWikitext = (
            "{{Bare URLs}}<ref>https://example.org/a</ref> and "
            "<ref>{{Cite web|url=https://example.org/b|title=Editor title}}</ref>"
        )
        malformed = Mock(status_code=200)
        malformed.json.side_effect = ValueError("Invalid JSON")
        for response in (Mock(status_code=429), malformed):
            with self.subTest(response=response):
                get.reset_mock()
                get.return_value = response
                result = self.run_article(inputWikitext, [ParseURL(), Citoid()])
                self.assertEqual(get.call_count, 2)
                self.assertEqual(len(result["changes"]), 1)
                self.assertEqual(
                    [e["type"] for e in result["errors"]], ["NoTitleError"]
                )
                self.assertEqual(result["wikicode"], expectedWikitext)

    @patch("refill.dataparsers.citoid.session.get")
    def test_citoid_adds_authors_without_replacing_editor_fields(self, get):
        inputWikitext = (
            "<ref>{{Cite journal|url=https://example.org/a|title=Editor title"
            "|doi=10.1000/original}}</ref>"
        )
        expectedWikitext = (
            "<ref>{{Cite journal|url=https://example.org/a|title=Editor title"
            "|first1=Renée|last1=Li|author2=Research Group"
            "|journal=Journal of Tests|doi=10.1000/original}}</ref>"
        )
        get.return_value.status_code = 200
        get.return_value.json.return_value = [
            {
                "itemType": "journalArticle",
                "url": "https://example.org/replacement",
                "title": "Provider title",
                "DOI": "10.1000/replacement",
                "author": [["Renée", "Li"], "Research Group"],
                "publicationTitle": "Journal of Tests",
            }
        ]
        result = self.run_article(inputWikitext, [ParseURL(), Citoid()])
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["wikicode"], expectedWikitext)
        repeated = self.run_article(result["wikicode"], [ParseURL(), Citoid()])
        get.assert_called_once()
        self.assertEqual(repeated["changes"], [])
        self.assertEqual(repeated["wikicode"], expectedWikitext)

    @patch("refill.dataparsers.citoid.session.get")
    def test_timeout_does_not_discard_an_editor_supplied_title(self, get):
        inputWikitext = "<ref>[https://example.org/a Saved title]</ref>"
        expectedWikitext = (
            "<ref>{{Cite web|url=https://example.org/a|title=Saved title}}</ref>"
        )
        get.side_effect = Timeout("Citoid did not respond")
        result = self.run_article(inputWikitext, [ParseURL(), Citoid()])
        get.assert_called_once()
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["wikicode"], expectedWikitext)

    @patch("refill.dataparsers.citoid.session.get")
    def test_wrong_response_shapes_leave_bare_reference_for_review(self, get):
        inputWikitext = "{{Bare URLs}}<ref>https://example.org/a</ref>"
        get.return_value.status_code = 200
        for body in (None, [], {}, [None], [{"title": "Missing type"}]):
            with self.subTest(body=body):
                get.reset_mock()
                get.return_value.json.return_value = body
                result = self.run_article(inputWikitext, [ParseURL(), Citoid()])
                get.assert_called_once()
                self.assertEqual(result["changes"], [])
                self.assertEqual(
                    [e["type"] for e in result["errors"]], ["NoTitleError"]
                )
                self.assertEqual(result["wikicode"], inputWikitext)

    def test_duplicate_and_unknown_parameters_are_left_alone(self):
        protected = (
            "<ref>{{Cite web|url=https://example.org/a|title=A|title=B}}</ref>"
            "<ref>{{Cite web|url=https://example.org/b|custom={{lang|fr|été}}}}</ref>"
        )
        inputWikitext = protected + "<ref>[https://example.org/c Good]</ref>"
        expectedWikitext = (
            protected + "<ref>{{Cite web|url=https://example.org/c|title=Good}}</ref>"
        )
        result = self.run_article(inputWikitext, [])
        self.assertEqual(result["errors"], [])
        self.assertEqual(len(result["changes"]), 1)
        self.assertEqual(result["wikicode"], expectedWikitext)

    def test_named_references_keep_group_and_template_bindings(self):
        protected = (
            '<ref group="notes" name="long">Same</ref>'
            '<ref group="notes" name="s">Same</ref>{{r|long|group=notes}}'
        )
        inputWikitext = (
            protected + '<ref name="long">Same</ref><ref name="s">Same</ref>'
            '<ref name="long"/>'
        )
        expectedWikitext = (
            protected + '<ref name="s">Same</ref><ref name="s"/><ref name="s"/>'
        )
        result = self.run_article(inputWikitext, [])
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["wikicode"], expectedWikitext)
        self.assertEqual(
            self.run_article(result["wikicode"], [])["wikicode"], expectedWikitext
        )

    def test_successful_repairs_clear_banner_and_leave_labeled_links_untouched(self):
        inputWikitext = (
            "{{Bare URLs}}<ref>https://example.org/a</ref>\n"
            "https://example.org/b and [https://example.org/c Editor label]"
        )
        expectedWikitext = (
            "<ref>{{Cite web|url=https://example.org/a|title=Report}}</ref>\n"
            "[https://example.org/b Report] and [https://example.org/c Editor label]"
        )

        def add_title(citation):
            citation.title = "Report"

        parser = Mock()
        parser.apply.side_effect = add_title
        result = self.run_article(inputWikitext, [parser])
        self.assertEqual(parser.apply.call_count, 2)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["wikicode"], expectedWikitext)

    def test_pywikibot_is_configured_with_the_tool_user_agent(self):
        self.assertEqual(
            tasks.pywikibot.config.user_agent_format, PYWIKIBOT_USER_AGENT_FORMAT
        )

    @patch("refill.tasks.FillExternal")
    @patch("refill.tasks.FillRef")
    @patch("refill.tasks.MergeRef")
    @patch("refill.tasks.Context")
    @patch("refill.tasks.pywikibot.Page")
    @patch("refill.tasks.pywikibot.Site")
    def test_explicit_wikicode_runs_transforms_without_fetching_page(
        self, site, page, context, merge, fill_ref, fill_external
    ):
        context.return_value.getResult.return_value = {"wikicode": "result"}
        result = tasks.fixWikipage.run(
            "Example",
            fam="wikipedia",
            code="en",
            wikicode="source",
            preferences={"addAccessDates": True},
        )
        site.assert_called_once_with(fam="wikipedia", code="en")
        page.assert_called_once_with(site.return_value, "Example")
        page.return_value.get.assert_not_called()
        context.return_value.attachPage.assert_called_once_with(
            page.return_value, allow_missing_revision=True
        )
        context.return_value.setPreferences.assert_called_once_with(
            {"addAccessDates": True}
        )
        context.return_value.applyTransforms.assert_called_once_with("source")
        self.assertEqual(result, {"wikicode": "result"})
        self.assertEqual(
            context.return_value.transforms,
            [
                merge.return_value,
                fill_ref.return_value,
                merge.return_value,
                fill_external.return_value,
            ],
        )
        self.assertEqual(merge.call_count, 2)
        context.return_value.executor.shutdown.assert_called_once_with(
            wait=False, cancel_futures=True
        )

    def test_task_returns_with_stalled_citation_and_external_workers(self):
        blocked = {"reference": Event(), "external": Event()}
        release = Event()
        parser = Mock()

        def provide_title(citation):
            name = citation.url.rsplit("/", 1)[-1]
            if name in blocked:
                blocked[name].set()
                release.wait(5)
            citation.title = "Fetched title"

        parser.apply.side_effect = provide_title
        page = Mock(return_value="Example")
        page.site.lang = "en"
        inputWikitext = (
            "<ref>https://example.org/fast</ref>"
            "<ref>https://example.org/reference</ref> https://example.org/external"
        )
        expectedWikitext = (
            "<ref>{{Cite web|url=https://example.org/fast|title=Fetched title}}</ref>"
            "<ref>https://example.org/reference</ref> https://example.org/external"
        )
        with (
            patch("refill.tasks.pywikibot.Site"),
            patch("refill.tasks.pywikibot.Page", return_value=page),
            patch.object(tasks.fixWikipage, "update_state"),
            patch("refill.transforms.fillref.DefaultChain", [parser]),
            patch("refill.transforms.fillexternal.DefaultChain", [parser]),
            patch("refill.transforms.fillref.FILL_TIMEOUT_SECONDS", 0.5),
            patch("refill.transforms.fillexternal.FILL_TIMEOUT_SECONDS", 0.5),
            ThreadPoolExecutor(max_workers=1) as worker,
        ):
            job = worker.submit(
                tasks.fixWikipage.run, "Example", wikicode=inputWikitext
            )
            try:
                for started in blocked.values():
                    self.assertTrue(started.wait(2))
                result = job.result(timeout=2)
                self.assertEqual(result["overall"]["percentage"], 1)
                self.assertEqual(len(result["changes"]), 1)
                self.assertEqual(
                    [error["type"] for error in result["errors"]],
                    ["TimeoutError", "TimeoutError"],
                )
                self.assertIn(
                    "<ref>RFLe0LFRhttps://example.org/reference</ref>",
                    result["markedWikicode"],
                )
                self.assertEqual(result["wikicode"], expectedWikitext)
            finally:
                release.set()
        self.assertEqual(len(result["changes"]), 1)
        self.assertEqual(len(result["errors"]), 2)

    @patch("refill.tasks.FillExternal")
    @patch("refill.tasks.FillRef")
    @patch("refill.tasks.MergeRef")
    @patch("refill.tasks.Context")
    @patch("refill.tasks.pywikibot.Page")
    @patch("refill.tasks.pywikibot.Site")
    def test_missing_wikicode_fetches_page(
        self, site, page, context, merge, fill_ref, fill_external
    ):
        page.return_value.get.return_value = "fetched"
        tasks.fixWikipage.run("Example")
        page.return_value.get.assert_called_once_with()
        context.return_value.applyTransforms.assert_called_once_with("fetched")

    @patch("refill.tasks.pywikibot.Page")
    @patch("refill.tasks.pywikibot.Site")
    def test_page_fetch_failure_propagates(self, site, page):
        page.return_value.get.side_effect = ValueError("page unavailable")
        with self.assertRaisesRegex(ValueError, "page unavailable"):
            tasks.fixWikipage.run("Example")

    def test_failure_and_revocation_update_state_and_stop(self):
        for task, state in ((tasks.fail, "FAILURE"), (tasks.revoke, "REVOKED")):
            with self.subTest(state=state), patch.object(
                task, "update_state"
            ) as update:
                with self.assertRaises(Ignore):
                    task.run()
                update.assert_called_once_with(state=state)
