import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from refill.models import Context


class TestContext(unittest.TestCase):
    def setUp(self):
        self.context = Context()
        self.addCleanup(self.context.executor.shutdown, wait=True)

    def test_preferences_and_date_template_override(self):
        self.context.attachPage(SimpleNamespace(site=SimpleNamespace(lang="en")))
        self.context.setPreferences({"dateFormat": {"en": "mdy"}})
        self.context.applyTransforms("{{Use dmy dates}} text")
        self.assertEqual(self.context.getDateFormat(), "dmy")
        self.context.applyTransforms("text")
        self.assertEqual(self.context.getDateFormat(), "mdy")

    def test_date_format_without_page_is_false(self):
        self.assertFalse(self.context.getDateFormat())

    def test_transform_reports_progress_and_preserves_existing_markers(self):
        context = self.context

        class AppendText:
            def apply(self, wikicode):
                wikicode.append("RFLc0LFR new")
                context.reportChange({"old": "old", "new": "new"})
                context.reportProgress("SUCCESS", 1, {})

        context.transforms = [AppendText()]
        context.applyTransforms("original RFLc7LFR ")
        result = context.getResult()
        self.assertEqual(result["wikicode"], "original RFLc7LFR  new")
        self.assertEqual(result["markedWikicode"], "original RFLc7LFR RFLc0LFR new")
        self.assertEqual(result["origWikicode"], "original RFLc7LFR ")
        self.assertEqual(result["overall"]["percentage"], 1)
        self.assertEqual(result["changes"][0]["transform"], "AppendText")

    def test_error_reporting_and_task_updates(self):
        context = self.context
        task = Mock()
        context.attachTask(task)

        class ReportError:
            def apply(self, wikicode):
                context.reportError({"type": "problem"})
                context.reportProgress("FAILED", 0.5, {"reason": "problem"})

        context.transforms = [ReportError()]
        context.applyTransforms("text")
        result = context.getResult()
        self.assertEqual(
            result["errors"], [{"type": "problem", "transform": "ReportError"}]
        )
        self.assertEqual(result["overall"]["percentage"], 0.5)
        self.assertEqual(task.update_state.call_args[1]["state"], "PROGRESS")

    def test_result_contains_page_and_site_metadata(self):
        context = self.context
        site = SimpleNamespace(
            family=SimpleNamespace(name="wikipedia"),
            code="en",
            lang="en",
            hostname=lambda: "en.wikipedia.org",
            path=lambda: "/w",
            protocol=lambda: "https",
            getcurrenttimestamp=lambda: "20200102030405",
        )
        page = SimpleNamespace(
            site=site,
            title=lambda underscore=False: "Example_Page"
            if underscore
            else "Example Page",
            latest_revision=SimpleNamespace(
                timestamp=SimpleNamespace(totimestampformat=lambda: "20200101000000")
            ),
        )
        context.attachPage(page)

        class Noop:
            def apply(self, wikicode):
                pass

        context.transforms = [Noop()]
        context.applyTransforms("text")
        self.assertEqual(
            context.getResult()["wikipage"],
            {
                "fam": "wikipedia",
                "code": "en",
                "lang": "en",
                "page": "Example Page",
                "upage": "Example_Page",
                "domain": "en.wikipedia.org",
                "path": "/w",
                "protocol": "https",
                "editTime": "20200101000000",
                "startTime": "20200102030405",
            },
        )
