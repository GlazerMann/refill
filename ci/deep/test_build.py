"""Serve the compiled frontend and intercept its API calls before they leave the browser."""

import os
import unittest
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


class BuildTests(unittest.TestCase):
    def test_submission_and_result(self):
        handler = partial(
            SimpleHTTPRequestHandler, directory="refill.toolforge.org/dist"
        )
        with (
            ThreadingHTTPServer(("127.0.0.1", 0), handler) as server,
            sync_playwright() as pw,
        ):
            origin = f"http://127.0.0.1:{server.server_port}"
            Thread(target=server.serve_forever, daemon=True).start()
            try:
                for engine in (pw.chromium, pw.firefox):
                    with self.subTest(browser=engine.name):
                        options = {}
                        if engine.name == "chromium" and os.getenv("CHROME_BIN"):
                            options["executable_path"] = os.environ["CHROME_BIN"]
                        with engine.launch(**options) as browser:
                            self.check_form(browser, origin)
            finally:
                server.shutdown()

    def check_form(self, browser, origin):
        page = browser.new_page(service_workers="block")
        submissions = []
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def intercept(route):
            request = route.request
            path = urlsplit(request.url).path
            headers = {
                "Access-Control-Allow-Origin": origin,
                "Access-Control-Allow-Headers": "Content-Type",
                "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
            }
            if request.method == "OPTIONS":
                route.fulfill(status=204, headers=headers)
            elif path == "/fixWikipage" and request.method == "POST":
                submissions.append(request.post_data_json["page"])
                route.fulfill(status=202, headers=headers, json={"taskId": "deep"})
            elif path == "/statusStream/fixWikipage/deep":
                info = {"origWikicode": "Before", "wikicode": "After", "wikipage": {}}
                route.fulfill(
                    headers=headers,
                    json=[{"state": "SUCCESS", "info": info}, {"flag": "END"}],
                )
            elif request.url.startswith(origin + "/"):
                route.continue_()
            else:
                route.abort()

        page.route("**/*", intercept)
        page.goto(origin)
        page.locator("#page-input").fill("Example")
        page.locator("#submit-btn").click()
        expect(page.locator("#result-wikicode")).to_have_value("After", timeout=15000)
        self.assertEqual(submissions, ["Example"])
        self.assertEqual(errors, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
