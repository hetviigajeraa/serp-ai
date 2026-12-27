"""URL normalization and SSRF protection for the SERP AI crawler."""
from __future__ import annotations

import ipaddress
import re
import socket
from typing import Callable, Iterable
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit

ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "ip6-localhost", "ip6-loopback"}
BLOCKED_SUFFIXES = (".localhost", ".local", ".internal", ".home.arpa")
SKIP_SCHEMES = ("mailto:", "tel:", "javascript:", "data:", "sms:", "ftp:", "file:", "about:")
TRACKING_PARAMS = {"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "gclid", "fbclid"}


class UnsafeURLError(ValueError):
    """Raised when a URL is malformed or points at a forbidden destination."""


def normalize_url(raw: str, *, default_scheme: str = "https") -> str:
    """Normalize a user-supplied or discovered URL.

    - adds a scheme when missing, lower-cases scheme and host
    - removes fragments, default ports and tracking parameters
    - guarantees a path ("/")
    """
    if raw is None:
        raise UnsafeURLError("URL is empty")
    raw = raw.strip()
    if not raw:
        raise UnsafeURLError("URL is empty")
    if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*://", raw) is None:
        if raw.startswith("//"):
            raw = f"{default_scheme}:{raw}"
        else:
            raw = f"{default_scheme}://{raw}"
    parts = urlsplit(raw)
    scheme = parts.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise UnsafeURLError(f"Unsupported URL scheme: {scheme}")
    if parts.username or parts.password:
        raise UnsafeURLError("URLs containing credentials are not allowed")
    host = (parts.hostname or "").rstrip(".").lower()
    if not host:
        raise UnsafeURLError("URL has no host")
    try:
        host = host.encode("idna").decode("ascii")
    except UnicodeError as exc:
        raise UnsafeURLError(f"Invalid host name: {host}") from exc
    if not re.fullmatch(r"[a-z0-9.\-\[\]:]+", host):
        raise UnsafeURLError(f"Invalid host name: {host}")
    try:
        port = parts.port
    except ValueError as exc:
        raise UnsafeURLError("Invalid port") from exc
    netloc = host if ":" not in host else f"[{host}]"
    if port and not ((scheme == "http" and port == 80) or (scheme == "https" and port == 443)):
        netloc = f"{netloc}:{port}"
    path = parts.path or "/"
    path = re.sub(r"/{2,}", "/", path)
    query_pairs = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k.lower() not in TRACKING_PARAMS]
    query = urlencode(query_pairs, doseq=True)
    return urlunsplit((scheme, netloc, path, query, ""))


def normalize_link(base_url: str, href: str | None) -> str | None:
    """Resolve an href found on a page. Returns None for non-crawlable links."""
    if not href:
        return None
    href = href.strip()
    if not href or href.startswith("#"):
        return None
    if href.lower().startswith(SKIP_SCHEMES):
        return None
    try:
        return normalize_url(urljoin(base_url, href))
    except (UnsafeURLError, ValueError):
        return None


def url_key(url: str) -> str:
    """Canonical comparison key used for duplicate-URL detection."""
    p = urlsplit(url)
    host = (p.hostname or "").lower()
    if host.startswith("www."):
        host = host[4:]
    path = p.path.lower().rstrip("/") or "/"
    for suffix in ("/index.html", "/index.htm", "/index.php"):
        if path.endswith(suffix):
            path = path[: -len(suffix)] or "/"
    query = urlencode(sorted(parse_qsl(p.query, keep_blank_values=True)))
    return f"{host}{path}?{query}" if query else f"{host}{path}"


def same_site(url: str, root_host: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    a = host[4:] if host.startswith("www.") else host
    b = root_host[4:] if root_host.startswith("www.") else root_host
    return a == b


def is_ip_blocked(ip_text: str) -> bool:
    try:
        ip = ipaddress.ip_address(ip_text.split("%")[0])
    except ValueError:
        return True
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    if not ip.is_global:
        return True
    return ip.is_multicast or ip.is_reserved or ip.is_unspecified or ip.is_loopback or ip.is_link_local


Resolver = Callable[[str, int], Iterable[str]]


def default_resolver(host: str, port: int) -> list[str]:
    infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    return sorted({info[4][0] for info in infos})


def validate_public_url(url: str, *, resolver: Resolver | None = None, allow_private: bool = False) -> str:
    """Normalize the URL and make sure every resolved address is publicly routable.

    Called for the initial URL and again for every redirect hop.
    """
    normalized = normalize_url(url)
    parts = urlsplit(normalized)
    host = parts.hostname or ""
    if allow_private:
        return normalized
    if host in BLOCKED_HOSTNAMES or host.endswith(BLOCKED_SUFFIXES):
        raise UnsafeURLError(f"Host '{host}' is not allowed")
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        ipaddress.ip_address(host)
        addresses = [host]
    except ValueError:
        try:
            addresses = list((resolver or default_resolver)(host, port))
        except (socket.gaierror, OSError) as exc:
            raise UnsafeURLError(f"Could not resolve host '{host}'") from exc
    if not addresses:
        raise UnsafeURLError(f"Could not resolve host '{host}'")
    for addr in addresses:
        if is_ip_blocked(addr):
            raise UnsafeURLError(f"Host '{host}' resolves to a private or reserved address ({addr})")
    return normalized
