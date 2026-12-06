import unittest
from unittest.mock import Mock, patch

from refill.utils.http import CitationHTTP, CitationHTTPError
from requests import Response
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
                    with self.assertRaises(CitationHTTPError):
                        self.client.get(reply.url)
                reply.raw.close.assert_called_once()

    def test_connections_use_the_vetted_socket_address_and_keep_the_hostname(self):
        import socket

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
