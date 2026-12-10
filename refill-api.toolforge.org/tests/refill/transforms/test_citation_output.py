import json
from datetime import date
from io import BytesIO
from unittest.mock import patch
from urllib.parse import quote_plus

from refill.dataparsers import Citoid
from refill.transforms import FillRef
from refill.utils import session
from requests import Response
from urllib3 import HTTPResponse

from ._helpers import ContextTestCase


class TestCitationOutput(ContextTestCase):
    def test_html_and_citoid_rewrites_preserve_the_failed_reference(self):
        web = "https://example.com/report"
        journal = "https://example.com/journal"
        missing = "https://example.invalid/article"
        citoid = Citoid.ENDPOINT + "/mediawiki/"
        html_type = "text/html; charset=utf-8"
        json_type = "application/json"
        upstream = {
            (web, True): (200, html_type, "<title>Café report</title>".encode()),
            (journal, True): (200, html_type, b"<title>Publisher title</title>"),
            (missing, True): (404, html_type, b""),
            (citoid + quote_plus(web), False): (404, json_type, b"{}"),
            (citoid + quote_plus(missing), False): (404, json_type, b"{}"),
            (citoid + quote_plus(journal), False): (
                200,
                json_type,
                json.dumps(
                    [
                        {
                            "itemType": "journalArticle",
                            "url": journal,
                            "title": "Journal article",
                            "publicationTitle": "Fixture Journal",
                            "PMCID": "7784226",
                        }
                    ]
                ).encode(),
            ),
        }

        def get(url, *, stream=False):
            status, content_type, body = upstream[url, stream]
            response = Response()
            response.status_code = status
            response.url = url
            response.headers["Content-Type"] = content_type
            response.encoding = "utf-8"
            if stream:
                response.raw = HTTPResponse(body=BytesIO(body), preload_content=False)
            else:
                response._content = body
                response._content_consumed = True
            return response

        self.context.setPreferences({"addAccessDates": True})
        with (
            patch.object(session, "get", side_effect=get),
            patch.object(self.context, "getDateFormat", return_value="mdy"),
            patch("refill.transforms.fillref.date") as calendar,
        ):
            calendar.today.return_value = date(2026, 1, 2)
            self.apply(
                FillRef(self.context),
                f"<ref>{web}</ref>\n<ref>{missing}</ref>\n<ref>{journal}</ref>",
            )

        result = self.context.getResult()
        self.assertEqual(
            result["wikicode"],
            f"<ref>{{{{Cite web|url={web}|title=Café report|accessdate=January 2, 2026}}}}</ref>\n"
            f"<ref>{missing}</ref>\n"
            f"<ref>{{{{Cite journal|url={journal}|title=Journal article|journal=Fixture Journal"
            "|accessdate=January 2, 2026|pmc=7784226}}</ref>",
        )
        self.assertEqual(len(result["changes"]), 2)
        self.assertEqual(
            [error["type"] for error in result["errors"]], ["NoTitleError"]
        )
        self.assertIn(f"<ref>RFLe0LFR{missing}</ref>", result["markedWikicode"])
