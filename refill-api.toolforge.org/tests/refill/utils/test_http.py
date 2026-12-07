import socket
import ssl
import unittest
from threading import Event
from unittest.mock import Mock, patch

from refill.utils.http import (
    CitationHTTP,
    CitationResponseTimeout,
    CitationResponseTooLarge,
)
from requests import Response
from requests.exceptions import ConnectionError, SSLError
from requests.structures import CaseInsensitiveDict


def response(url, *, status=200, headers=None, chunks=()):
    result = Response()
    result.url = url
    result.status_code = status
    result.headers = CaseInsensitiveDict(headers or {})
    result.raw = Mock()
    result.raw.stream.return_value = iter(chunks)
    return result


class TestCitationHTTP(unittest.TestCase):
    def setUp(self):
        self.client = CitationHTTP()

    def test_follows_relative_redirect_and_ignores_redirect_body(self):
        first = response(
            "https://example.org/start", status=302, headers={"Location": "/end"}
        )
        last = response("https://example.org/end", chunks=(b"hello", b" world"))
        with patch.object(
            self.client._adapter, "send", side_effect=[first, last]
        ) as send:
            self.assertEqual(self.client.get(first.url).text, "hello world")
        first.raw.stream.assert_not_called()
        first.raw.close.assert_called_once()
        self.assertEqual(send.call_args.args[0].url, last.url)
        self.assertTrue(send.call_args.kwargs["verify"])

    def test_rejects_declared_or_decoded_body_above_limit(self):
        for headers, chunks in (({"Content-Length": "5"}, ()), ({}, (b"123", b"45"))):
            with self.subTest(headers=headers), patch(
                "refill.utils.http.MAX_RESPONSE_BYTES", 4
            ):
                reply = response("https://example.org/", headers=headers, chunks=chunks)
                with patch.object(self.client._adapter, "send", return_value=reply):
                    with self.assertRaises(CitationResponseTooLarge):
                        self.client.get(reply.url)
                reply.raw.close.assert_called_once()

    def test_connections_use_the_vetted_socket_address_and_keep_the_hostname(self):
        from refill.utils.http import _PublicHTTPSConnection

        connection = _PublicHTTPSConnection("example.org", port=443, timeout=1)
        address = ("93.184.216.34", 443)
        with patch(
            "refill.utils.http.socket.getaddrinfo",
            return_value=[
                (socket.AF_INET, socket.SOCK_STREAM, socket.IPPROTO_TCP, "", address)
            ],
        ) as resolve, patch("refill.utils.http.socket.socket") as create_socket:
            self.assertIs(connection._new_conn(), create_socket.return_value)
        resolve.assert_called_once_with("example.org", 443, type=socket.SOCK_STREAM)
        create_socket.return_value.connect.assert_called_once_with(address)
        self.assertEqual(connection.host, "example.org")

    def test_body_deadline_interrupts_and_closes_a_blocked_response(self):
        reply = response("https://example.org/")
        release = Event()
        closed = Event()
        self.addCleanup(release.set)
        reply.raw.shutdown.side_effect = release.set
        reply.raw.close.side_effect = closed.set

        def wait_for_shutdown(_chunk_size, *, decode_content):
            self.assertTrue(decode_content)
            release.wait(5)
            yield b"late"

        reply.raw.stream.side_effect = wait_for_shutdown
        with (
            patch.object(self.client._adapter, "send", return_value=reply),
            patch("refill.utils.http.MAX_RESPONSE_SECONDS", 0.1),
        ):
            with self.assertRaises(CitationResponseTimeout):
                self.client.get(reply.url)
        reply.raw.shutdown.assert_called_once_with()
        self.assertTrue(closed.wait(2))

    def test_redirect_resolving_to_nonpublic_address_is_rejected_before_connect(self):
        first = response(
            "http://example.org/start",
            status=302,
            headers={"Location": "http://blocked.example.org/end"},
        )
        original_send = self.client._adapter.send

        def send(request, **options):
            if request.url == first.url:
                return first
            return original_send(request, **options)

        with (
            patch.object(self.client._adapter, "send", side_effect=send),
            patch("refill.utils.http.socket.getaddrinfo") as resolve,
            patch("refill.utils.http.socket.socket") as create_socket,
        ):
            resolve.return_value = [
                (
                    socket.AF_INET,
                    socket.SOCK_STREAM,
                    socket.IPPROTO_TCP,
                    "",
                    ("127.0.0.1", 80),
                )
            ]
            with self.assertRaisesRegex(ConnectionError, "no public address"):
                self.client.get(first.url)
        resolve.assert_called_once_with(
            "blocked.example.org", 80, type=socket.SOCK_STREAM
        )
        create_socket.assert_not_called()
        first.raw.close.assert_called_once()

    def test_certificate_verification_failure_is_fatal(self):
        with (
            patch("refill.utils.http._PublicHTTPSConnection._new_conn"),
            patch("urllib3.connection.ssl_wrap_socket", autospec=True) as wrap,
        ):
            wrap.side_effect = ssl.SSLCertVerificationError(
                "fixture certificate rejected"
            )
            with self.assertRaisesRegex(SSLError, "certificate rejected"):
                self.client.get("https://example.org/")
        options = wrap.call_args.kwargs
        self.assertEqual(options["server_hostname"], "example.org")
        self.assertEqual(options["ssl_context"].verify_mode, ssl.CERT_REQUIRED)
