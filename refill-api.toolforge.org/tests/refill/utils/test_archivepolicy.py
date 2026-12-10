import unittest
from unittest.mock import patch

from refill.utils.archivepolicy import DeprecatedArchiveError, is_deprecated_archive
from refill.utils.http import CitationHTTP
from requests import Response


class TestArchivePolicy(unittest.TestCase):
    def test_hostname_matching(self):
        for url in (
            "https://archive.is:443/a",
            "https://WWW.ARCHIVE.TODAY./a",
            "//archive.vn/a",
            "https://example.org@archive.ph/a",
        ):
            with self.subTest(url=url):
                self.assertTrue(is_deprecated_archive(url))

        for url in (
            "",
            "https://[invalid",
            "https://archive.is@example.org/a",
            "https://archive.is.example.org/a",
            "https://web.archive.org/",
        ):
            with self.subTest(url=url):
                self.assertFalse(is_deprecated_archive(url))

    def test_direct_request_is_not_sent(self):
        session = CitationHTTP()
        self.addCleanup(session._adapter.close)
        with patch.object(session._adapter, "send") as send:
            with self.assertRaises(DeprecatedArchiveError):
                session.get("https://archive.md/abc")
            send.assert_not_called()

    def test_redirect_is_not_sent(self):
        def redirect(request, **kwargs):
            response = Response()
            response.status_code = 302
            response.url = request.url
            response.request = request
            response.headers["Location"] = "https://archive.ph/abc"
            response._content = b""
            response._content_consumed = True
            return response

        session = CitationHTTP()
        self.addCleanup(session._adapter.close)
        with patch.object(session._adapter, "send", side_effect=redirect) as send:
            with self.assertRaises(DeprecatedArchiveError):
                session.get("https://example.org/source")
            self.assertEqual(send.call_count, 1)
            self.assertEqual(send.call_args.args[0].url, "https://example.org/source")

    def test_reference_scan_recognizes_url_parameters_in_markup(self):
        import mwparserfromhell
        from refill.utils.archivepolicy import reference_has_deprecated_archive

        for source in (
            "{{Cite web|url=//archive.today/abc|title=Title}}",
            "{{Cite web|archive-url=//archive.today/abc|title=Title}}",
        ):
            with self.subTest(source=source):
                self.assertTrue(
                    reference_has_deprecated_archive(mwparserfromhell.parse(source))
                )
