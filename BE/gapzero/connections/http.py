"""HTTP for connection tests and discovery, with the failure kind people need to fix it.

- Only https. Redirects are not followed, so a token is never sent to another host.
- Addresses that must never be probed are refused before connecting: loopback,
  link-local (cloud instance metadata such as 169.254.169.254), multicast and
  unspecified addresses. Private company ranges stay allowed, because NetBox,
  Wazuh and Dependency-Track usually live there.
- Errors become a small set of kinds (dns, connect, timeout, tls, http) that the
  test steps translate into plain words. Response bodies are bounded.

Tests pass a ``transport`` instead of touching the network.
"""
from __future__ import annotations

import http.client
import ipaddress
import json
import socket
import ssl
from dataclasses import dataclass, field
from functools import partial
from typing import Any, Callable, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener, getproxies

MAX_BODY = 2_000_000
TIMEOUT = 10


@dataclass(frozen=True)
class HttpRequest:
    method: str
    url: str
    headers: Mapping[str, str] = field(default_factory=dict)
    body: bytes | None = None
    ca_bundle: str = ""
    address: str = ""  # the checked address to connect to, so a second DNS answer cannot point elsewhere


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes
    headers: Mapping[str, str] = field(default_factory=dict)

    def json(self) -> Any:
        try:
            return json.loads(self.body.decode("utf-8") or "null")
        except (UnicodeDecodeError, ValueError):
            return None


Transport = Callable[[HttpRequest], HttpResponse]


class ProbeError(Exception):
    """A connection failure with a kind: invalid_url, blocked, dns, connect, timeout, tls, header, http, response."""

    def __init__(self, kind: str, detail: str = "", status: int | None = None, body: Any = None):
        super().__init__(detail or kind)
        self.kind, self.detail, self.status, self.body = kind, detail, status, body


def check_url(url: str, *, resolve: Callable[[str], list[str]] | None = None) -> str:
    """Return the host of an https URL that may be probed, or raise ProbeError."""

    return checked(url, resolve=resolve)[0]


def checked(url: str, *, resolve: Callable[[str], list[str]] | None = None) -> tuple[str, str]:
    """(host, first allowed address) of an https URL that may be probed, or ProbeError."""

    try:
        parts = urlsplit(url)
    except ValueError:
        raise ProbeError("invalid_url", "주소 형식이 올바르지 않아요.") from None
    if parts.scheme != "https" or not parts.hostname:
        raise ProbeError("invalid_url", "https://로 시작하는 주소여야 해요.")
    if parts.username or parts.password:
        raise ProbeError("invalid_url", "주소에 계정이나 비밀번호를 넣지 마세요.")
    host = parts.hostname
    try:
        addresses = [str(ipaddress.ip_address(host))]  # an address literal is checked as written, without a lookup
    except ValueError:
        addresses = (resolve or _resolve)(host)
    if not addresses:
        raise ProbeError("dns", "주소의 이름을 찾지 못했어요.")
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%")[0])
        if ip.version == 6 and (ip.ipv4_mapped or ip.sixtofour):
            ip = ip.ipv4_mapped or ip.sixtofour
        if ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified or ip.is_reserved:
            raise ProbeError("blocked", "이 주소로는 연결 테스트를 하지 않아요(내부 관리 주소).")
    return host, addresses[0].split("%")[0]


def _resolve(host: str) -> list[str]:
    try:
        return sorted({info[4][0] for info in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)})
    except (socket.gaierror, UnicodeError):
        return []


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001 - urllib signature
        return None


def _context(ca_bundle: str) -> ssl.SSLContext:
    if not ca_bundle:
        return ssl.create_default_context()
    try:
        if "-----BEGIN CERTIFICATE-----" in ca_bundle:
            return ssl.create_default_context(cadata=ca_bundle)
        return ssl.create_default_context(cafile=ca_bundle)
    except (OSError, ssl.SSLError, ValueError):
        raise ProbeError("tls", "인증서 묶음을 읽지 못했어요. PEM 형식인지 확인해요.") from None


class _PinnedConnection(http.client.HTTPSConnection):
    """Connect to the address that passed the check; the certificate is still verified for the host name."""

    def __init__(self, *args: Any, pinned: str, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self._pinned = pinned

    def connect(self) -> None:
        sock = socket.create_connection((self._pinned, self.port or 443), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _PinnedHandler(HTTPSHandler):
    def __init__(self, context: ssl.SSLContext, pinned: str):
        super().__init__(context=context)
        self._pinned = pinned

    def https_open(self, req: Request) -> Any:
        return self.do_open(partial(_PinnedConnection, pinned=self._pinned), req, context=self._context)


def urllib_transport(request: HttpRequest) -> HttpResponse:
    context = _context(request.ca_bundle)
    if request.address and not getproxies().get("https"):
        opener = build_opener(_NoRedirect(), ProxyHandler({}), _PinnedHandler(context, request.address))
    else:  # an outbound proxy resolves the name itself
        opener = build_opener(_NoRedirect(), HTTPSHandler(context=context))
    raw = Request(request.url, data=request.body, headers=dict(request.headers), method=request.method)
    try:
        with opener.open(raw, timeout=TIMEOUT) as response:
            return HttpResponse(response.status, response.read(MAX_BODY + 1)[:MAX_BODY], dict(response.headers))
    except HTTPError as error:
        try:
            body = error.read(64_000)
        except OSError:
            body = b""
        return HttpResponse(error.code, body, dict(error.headers or {}))
    except URLError as error:
        reason = error.reason
        if isinstance(reason, ssl.SSLError) or "CERTIFICATE" in str(reason).upper():
            raise ProbeError("tls", "서버 인증서를 믿을 수 없어요.") from None
        if isinstance(reason, socket.timeout) or "timed out" in str(reason):
            raise ProbeError("timeout", "응답을 기다리다 시간이 지났어요.") from None
        if isinstance(reason, socket.gaierror):
            raise ProbeError("dns", "주소의 이름을 찾지 못했어요.") from None
        raise ProbeError("connect", "그 서버에 연결이 닿지 않아요.") from None
    except ssl.SSLError:
        raise ProbeError("tls", "서버 인증서를 믿을 수 없어요.") from None
    except (TimeoutError, socket.timeout):
        raise ProbeError("timeout", "응답을 기다리다 시간이 지났어요.") from None
    except OSError:
        raise ProbeError("connect", "그 서버에 연결이 닿지 않아요.") from None
    except (ValueError, http.client.HTTPException):
        # e.g. "Invalid header value b'Bearer <token>\n'": the message carries the value, so it is dropped
        # here and the new error is raised outside this block (no chained context to log).
        pass
    raise ProbeError("header", "값에 쓸 수 없는 글자가 들어 있어요.")


@dataclass
class Client:
    """One test's HTTP client: URL checks, a transport, and JSON helpers."""

    transport: Transport | None = None
    resolve: Callable[[str], list[str]] | None = None
    contacted: list[str] = field(default_factory=list)  # host names this client sent requests to (kept in history)

    def send(self, method: str, url: str, *, headers: Mapping[str, str] | None = None, body: bytes | None = None,
             ca_bundle: str = "", check: bool = True) -> HttpResponse:
        address = ""
        if check:
            address = checked(url, resolve=self.resolve)[1]
        elif not url.startswith("https://"):
            raise ProbeError("invalid_url", "https://로 시작하는 주소여야 해요.")
        self.contacted.append(urlsplit(url).hostname or "")
        request = HttpRequest(method, url, dict(headers or {}), body, ca_bundle, address)
        return (self.transport or urllib_transport)(request)

    def json(self, method: str, url: str, **kwargs: Any) -> Any:
        """JSON body of a 2xx answer; any other status raises ProbeError('http')."""
        response = self.send(method, url, **kwargs)
        if not 200 <= response.status < 300:
            raise ProbeError("http", f"HTTP {response.status}", status=response.status, body=response.json())
        payload = response.json()
        if payload is None:
            raise ProbeError("response", "응답을 읽지 못했어요.")
        return payload
