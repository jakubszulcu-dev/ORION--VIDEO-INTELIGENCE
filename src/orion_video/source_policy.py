"""Strict URL intake policy for supported public video sources.

This module validates the user-supplied entry URL only. It is not, by itself,
an SSRF boundary for a downloader: redirects, manifests, and media segment
requests must be independently constrained by the network transport.
"""

import ipaddress
import socket
from collections.abc import Callable
from urllib.parse import urlsplit, urlunsplit

SUPPORTED_SOURCE_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
        "vimeo.com",
        "www.vimeo.com",
        "dailymotion.com",
        "www.dailymotion.com",
        "dai.ly",
    }
)
MAX_SOURCE_URL_LENGTH = 2048

AddressResolver = Callable[..., list[tuple]]


class SourceURLPolicyError(ValueError):
    """Raised when a source URL violates the public-source intake policy."""


def _resolve_addresses(hostname: str) -> list[tuple]:
    return socket.getaddrinfo(hostname, 443, type=socket.SOCK_STREAM)


def validate_source_url(
    url: str,
    *,
    allowed_hosts: frozenset[str] = SUPPORTED_SOURCE_HOSTS,
    resolver: AddressResolver = _resolve_addresses,
) -> str:
    """Validate and normalize a public HTTPS video page URL.

    Every DNS answer must be globally routable. IP-literal hosts, credentials,
    non-HTTPS schemes, non-default ports, unsupported hosts, and malformed
    URLs are rejected. The resolver is injectable for deterministic tests.

    Important: this is entry-URL validation, not redirect or media-request
    protection. Do not pass the returned URL to a network downloader until
    its complete outbound request path is protected against SSRF.
    """
    if not isinstance(url, str) or not url or len(url) > MAX_SOURCE_URL_LENGTH:
        raise SourceURLPolicyError("Source URL is empty or exceeds 2048 characters.")
    if url != url.strip() or any(ord(char) < 32 or ord(char) == 127 for char in url):
        raise SourceURLPolicyError("Source URL contains whitespace or control characters.")

    try:
        parsed = urlsplit(url)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError as exc:
        raise SourceURLPolicyError("Source URL is malformed.") from exc

    if parsed.scheme.lower() != "https":
        raise SourceURLPolicyError("Only HTTPS source URLs are supported.")
    if not hostname or parsed.username is not None or parsed.password is not None:
        raise SourceURLPolicyError("Source URL must contain a hostname and no credentials.")
    if port not in (None, 443):
        raise SourceURLPolicyError("Non-standard URL ports are not supported.")
    if "#" in url:
        raise SourceURLPolicyError("URL fragments are not supported.")

    if hostname.endswith(".."):
        raise SourceURLPolicyError("Source hostname has an invalid trailing-dot sequence.")
    host_without_root_dot = hostname[:-1] if hostname.endswith(".") else hostname
    try:
        normalized_host = host_without_root_dot.encode("idna").decode("ascii").lower()
    except UnicodeError as exc:
        raise SourceURLPolicyError("Source hostname is invalid.") from exc

    try:
        ipaddress.ip_address(normalized_host)
    except ValueError:
        pass
    else:
        raise SourceURLPolicyError("IP-literal source URLs are not supported.")

    normalized_allowlist = {host.lower() for host in allowed_hosts}
    if normalized_host not in normalized_allowlist:
        raise SourceURLPolicyError("This video source host is not allowlisted.")

    try:
        answers = resolver(normalized_host)
    except (OSError, socket.gaierror) as exc:
        raise SourceURLPolicyError("Source hostname could not be resolved safely.") from exc

    if not answers:
        raise SourceURLPolicyError("Source hostname returned no IP addresses.")

    for answer in answers:
        try:
            address = ipaddress.ip_address(answer[4][0].split("%", 1)[0])
        except (ValueError, IndexError, TypeError) as exc:
            raise SourceURLPolicyError("Source hostname returned an invalid IP address.") from exc
        if not address.is_global:
            raise SourceURLPolicyError("Source hostname resolves to a non-public IP address.")

    netloc = normalized_host
    if parsed.port == 443:
        netloc = f"{netloc}:443"
    return urlunsplit(("https", netloc, parsed.path or "/", parsed.query, ""))
