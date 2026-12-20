"""Connections to Volcengine: reused between turns, and optionally sent around a VPN.

Beijing is far from most VPN exits, and a new TLS connection costs several round trips, so
clients here keep connections open for minutes. With VOLC_DIRECT_IFACE=en0 only these sockets
use that network interface instead of the system route (macOS only); nothing else changes.
Names are then looked up through that network too: a VPN's lookup returns servers near the VPN
exit (from Hong Kong via a US VPN: 526 ms per request instead of 93 ms). TLS still verifies
the real host name, so a wrong address cannot impersonate the service."""
from __future__ import annotations

import socket
import subprocess
import time
from functools import lru_cache
from urllib.parse import urlsplit

import httpx

from .config import SETTINGS


@lru_cache(maxsize=1)
def _local_address() -> str | None:
    """This Mac's address on the chosen interface. Connecting from it makes macOS use that
    interface's own route. (A socket option would not do: httpx applies those after connecting.)"""
    if not (iface := SETTINGS.volc.direct_iface):
        return None
    ip = subprocess.run(["ipconfig", "getifaddr", iface], capture_output=True, text=True).stdout.strip()
    if not ip:
        raise RuntimeError(f"VOLC_DIRECT_IFACE={iface} has no network connection")
    return ip


_ADDRESSES: dict[str, tuple[float, str]] = {}  # host -> (looked up at, address)


def _run(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=4).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _nearby(host: str, ip: str) -> str:
    """host's address according to the interface's own DNS server; the name itself if that fails."""
    at, found = _ADDRESSES.get(host, (0.0, ""))
    if found and time.monotonic() - at < 300:
        return found
    dns = _run("ipconfig", "getoption", SETTINGS.volc.direct_iface, "domain_name_server").strip()
    answer = _run("dig", "+short", "+time=2", "+tries=1", "-b", ip, f"@{dns}", host, "A") if dns else ""
    for line in answer.splitlines():
        try:
            socket.inet_aton(line)
        except OSError:
            continue  # CNAME lines
        if line.count(".") == 3:
            _ADDRESSES[host] = (time.monotonic(), line)
            return line
    return host


class _DirectTransport(httpx.HTTPTransport):
    def handle_request(self, request: httpx.Request) -> httpx.Response:
        host = request.url.host
        address = _nearby(host, _local_address())
        if address != host:  # connect to the address; Host header and TLS keep the real name
            request.extensions = {**request.extensions, "sni_hostname": host}
            request.url = request.url.copy_with(host=address)
        return super().handle_request(request)


@lru_cache(maxsize=None)
def http_client() -> httpx.Client:
    kind = _DirectTransport if SETTINGS.volc.direct_iface else httpx.HTTPTransport
    transport = kind(local_address=_local_address(), retries=1,
                     limits=httpx.Limits(max_keepalive_connections=8, keepalive_expiry=300))
    return httpx.Client(transport=transport, timeout=httpx.Timeout(60, connect=6))


def open_socket(url: str, timeout: float = 15) -> socket.socket | None:
    """A connected socket on the chosen interface for a WebSocket client (None = default route)."""
    if not (ip := _local_address()):
        return None
    parts = urlsplit(url)
    s = socket.create_connection((_nearby(parts.hostname, ip), parts.port or (443 if parts.scheme == "wss" else 80)),
                                 timeout=timeout, source_address=(ip, 0))
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    return s


def warm_http(url: str) -> None:
    """Open (or keep alive) a connection to url's host; the response does not matter."""
    parts = urlsplit(url)
    http_client().get(f"{parts.scheme}://{parts.netloc}/", timeout=15)
