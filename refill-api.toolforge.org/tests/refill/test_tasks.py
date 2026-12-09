import unittest
from unittest.mock import patch

from celery.exceptions import Ignore
from refill import tasks
from refill.utils.useragent import PYWIKIBOT_USER_AGENT_FORMAT


class TestTasks(unittest.TestCase):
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
