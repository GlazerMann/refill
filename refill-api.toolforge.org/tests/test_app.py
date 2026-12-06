import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import app as backend


class TestAPI(unittest.TestCase):
    def setUp(self):
        self.client = backend.app.test_client()

    @patch("app.fixWikipage.delay")
    def test_submitting_page_queues_task_with_defaults(self, delay):
        delay.return_value = SimpleNamespace(id="task-123")
        response = self.client.post("/fixWikipage", json={"page": "Example"})
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json["taskId"], "task-123")
        self.assertEqual(response.json["taskName"], "fixWikipage")
        # TODO: Expected a valid fixWikipage status URL, but it uses fixWikicode; investigate and fix?
        self.assertTrue(
            response.json["statusUrl"].endswith("/status/fixWikicode/task-123")
        )
        self.assertEqual(self.client.get(response.json["statusUrl"]).status_code, 400)
        delay.assert_called_once_with(
            page="Example",
            fam="wikipedia",
            code="en",
            wikicode="",
            preferences={"dateFormat": {"en": "mdy"}, "addAccessDates": False},
        )

    @patch("app.fixWikipage.delay")
    def test_missing_page_is_rejected_without_submitting_task(self, delay):
        response = self.client.post("/fixWikipage", json={"page": ""})
        self.assertEqual(response.status_code, 400)
        delay.assert_not_called()

    @patch("app.fixWikipage.delay")
    def test_explicit_preferences_and_wikicode_are_passed_through(self, delay):
        delay.return_value = SimpleNamespace(id="task-123")
        response = self.client.post(
            "/fixWikipage",
            json={
                "page": "Example",
                "fam": "wiktionary",
                "code": "fr",
                "wikicode": "text",
                "preferences": {"addAccessDates": True},
            },
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(delay.call_args[1]["fam"], "wiktionary")
        self.assertEqual(delay.call_args[1]["code"], "fr")
        self.assertEqual(delay.call_args[1]["wikicode"], "text")
        self.assertTrue(delay.call_args[1]["preferences"]["addAccessDates"])

    def test_unknown_task_name_is_rejected(self):
        self.assertEqual(self.client.get("/status/not-a-task/id").status_code, 400)
        self.assertEqual(
            self.client.get("/statusStream/not-a-task/id").status_code, 400
        )

    def test_status_returns_state_and_metadata(self):
        task = Mock()
        task.AsyncResult.return_value = SimpleNamespace(
            state="SUCCESS", info={"result": "done"}
        )
        with patch.dict(backend.TASK_MAPPING, {"test": task}):
            response = self.client.get("/status/test/id")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json, {"state": "SUCCESS", "info": {"result": "done"}}
        )
        task.AsyncResult.assert_called_once_with("id")

    def test_status_stream_terminates_after_success(self):
        task = Mock()
        task.AsyncResult.return_value = SimpleNamespace(
            state="SUCCESS", info={"result": "done"}
        )
        with patch.dict(backend.TASK_MAPPING, {"test": task}):
            response = self.client.get("/statusStream/test/id")
            self.assertEqual(
                response.json,
                [
                    {"state": "SUCCESS", "info": {"result": "done"}},
                    {"flag": "END"},
                ],
            )

    def test_status_stream_sends_original_page_only_once(self):
        task = Mock()
        result = SimpleNamespace(
            state="PROGRESS",
            info={"origWikicode": "original", "wikipage": {"page": "Example"}},
        )
        task.AsyncResult.return_value = result

        def finish(_seconds):
            result.state = "SUCCESS"

        with patch.dict(backend.TASK_MAPPING, {"test": task}), patch(
            "app.time.sleep", side_effect=finish
        ):
            response = self.client.get("/statusStream/test/id")
            self.assertEqual(
                response.json,
                [
                    {
                        "state": "PROGRESS",
                        "info": {
                            "origWikicode": "original",
                            "wikipage": {"page": "Example"},
                        },
                    },
                    {"state": "SUCCESS", "info": {}},
                    {"flag": "END"},
                ],
            )

    def test_missing_task_result_is_404(self):
        task = Mock()
        task.AsyncResult.return_value = None
        with patch.dict(backend.TASK_MAPPING, {"test": task}):
            self.assertEqual(self.client.get("/status/test/id").status_code, 404)
            self.assertEqual(self.client.get("/statusStream/test/id").status_code, 404)
