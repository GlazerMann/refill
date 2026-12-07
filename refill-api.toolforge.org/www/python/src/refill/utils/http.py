"""Bounded HTTP retrieval for citation metadata."""

import ipaddress
import socket
import time
from threading import Thread
from urllib.parse import urljoin, urlsplit

from requests import Request, RequestException
from requests.adapters import HTTPAdapter
from requests.utils import default_headers
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.connectionpool import HTTPConnectionPool, HTTPSConnectionPool
from urllib3.exceptions import ConnectTimeoutError, NewConnectionError

from .useragent import USER_AGENT

CONNECT_TIMEOUT = 5
READ_TIMEOUT = 10
MAX_RESPONSE_SECONDS = 30
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
MAX_REDIRECTS = 10
CHUNK_SIZE = 64 * 1024
IPV6_GLOBAL_UNICAST = ipaddress.ip_network("2000::/3")


class CitationHTTPError(RequestException):
    """The requested URL or response exceeded the citation fetch policy."""


class CitationResponseTooLarge(CitationHTTPError):
    """A response body exceeded the citation fetch byte limit."""


class CitationResponseTimeout(CitationHTTPError):
    """A response body exceeded the citation fetch deadline."""


def _is_public(address):
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.ipv4_mapped:
            ip = ip.ipv4_mapped
        elif ip not in IPV6_GLOBAL_UNICAST or ip.sixtofour or ip.teredo:
            return False
    return ip.is_global and not ip.is_multicast


class _PublicConnection:
    def _new_conn(self):
        # Connect directly to a checked sockaddr. Let the original connection
        # class use the hostname for the Host header and TLS verification.
        try:
            addresses = socket.getaddrinfo(
                self._dns_host, self.port, type=socket.SOCK_STREAM
            )
        except OSError as error:
            raise NewConnectionError(self, "Could not resolve citation host") from error

        public = [address for address in addresses if _is_public(address[4][0])]
        if not public:
            raise NewConnectionError(self, "Citation host has no public address")

        deadline = time.monotonic() + self.timeout
        last_error = None
        for family, socket_type, protocol, _, address in public:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            connection = socket.socket(family, socket_type, protocol)
            try:
                for option in self.socket_options or ():
                    connection.setsockopt(*option)
                connection.settimeout(remaining)
                if self.source_address:
                    connection.bind(self.source_address)
                connection.connect(address)
            except OSError as error:
                last_error = error
                connection.close()
            else:
                return connection

        if isinstance(last_error, TimeoutError) or time.monotonic() >= deadline:
            raise ConnectTimeoutError(
                self, "Citation connection timed out"
            ) from last_error
        raise NewConnectionError(
            self, "Could not connect to citation host"
        ) from last_error


class _PublicHTTPConnection(_PublicConnection, HTTPConnection):
    pass


class _PublicHTTPSConnection(_PublicConnection, HTTPSConnection):
    pass


class _PublicHTTPPool(HTTPConnectionPool):
    ConnectionCls = _PublicHTTPConnection


class _PublicHTTPSPool(HTTPSConnectionPool):
    ConnectionCls = _PublicHTTPSConnection


class _PublicAdapter(HTTPAdapter):
    def init_poolmanager(self, connections, maxsize, block=False, **kwargs):
        super().init_poolmanager(connections, maxsize, block=block, **kwargs)
        self.poolmanager.pool_classes_by_scheme = {
            "http": _PublicHTTPPool,
            "https": _PublicHTTPSPool,
        }


class CitationHTTP:
    """Share the connection pool without sharing cookies or request state."""

    def __init__(self):
        self.headers = default_headers()
        self.headers["User-Agent"] = USER_AGENT
        self._adapter = _PublicAdapter(pool_connections=20, pool_maxsize=10)

    def get(self, url, *, headers=None, params=None, wants_body=None):
        request_headers = self.headers.copy()
        request_headers.update(headers or {})
        for _ in range(MAX_REDIRECTS + 1):
            parts = urlsplit(url)
            if parts.scheme not in {"http", "https"} or not parts.hostname:
                raise CitationHTTPError("Citation URL must use HTTP or HTTPS")
            if parts.username is not None or parts.password is not None:
                raise CitationHTTPError("Credentials are not allowed in citation URLs")
            request = Request(
                "GET", url, headers=request_headers, params=params
            ).prepare()
            params = None
            response = self._adapter.send(
                request,
                stream=True,
                timeout=(CONNECT_TIMEOUT, READ_TIMEOUT),
                verify=True,
                proxies={},
            )
            if response.is_redirect:
                with response:
                    url = urljoin(response.url, response.headers["Location"])
                continue
            try:
                read_body = wants_body is None or wants_body(response)
            except Exception:
                response.close()
                raise
            if read_body:
                self._consume(response)
            else:
                response.close()
                response._content = b""
                response._content_consumed = True
            return response

        raise CitationHTTPError("Citation URL exceeded the redirect limit")

    @staticmethod
    def _consume(response):
        deadline = time.monotonic() + MAX_RESPONSE_SECONDS
        errors = []

        def read_and_close():
            try:
                with response:
                    response._content = CitationHTTP._read_body(response, deadline)
                    response._content_consumed = True
            except Exception as error:
                errors.append(error)

        # The socket inactivity timeout alone permits a slow body to occupy
        # the caller indefinitely. Keep response cleanup owned by the reader.
        reader = Thread(target=read_and_close, daemon=True)
        reader.start()
        reader.join(max(0, deadline - time.monotonic()))
        if reader.is_alive():
            try:
                response.raw.shutdown()
            except (OSError, RuntimeError, ValueError):
                # The connection can finish and return to the pool concurrently.
                pass
            raise CitationResponseTimeout("Citation response exceeded the time limit")
        if errors:
            raise errors[0]

    @staticmethod
    def _read_body(response, deadline):
        declared_size = response.headers.get("Content-Length", "")
        if declared_size.isascii() and declared_size.isdigit():
            if len(declared_size.lstrip("0")) > len(str(MAX_RESPONSE_BYTES)):
                raise CitationResponseTooLarge(
                    "Citation response exceeded the byte limit"
                )
            if int(declared_size.lstrip("0") or "0") > MAX_RESPONSE_BYTES:
                raise CitationResponseTooLarge(
                    "Citation response exceeded the byte limit"
                )

        body = bytearray()
        for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
            if time.monotonic() >= deadline:
                raise CitationResponseTimeout(
                    "Citation response exceeded the time limit"
                )
            if len(body) + len(chunk) > MAX_RESPONSE_BYTES:
                raise CitationResponseTooLarge(
                    "Citation response exceeded the byte limit"
                )
            body.extend(chunk)
        return bytes(body)
