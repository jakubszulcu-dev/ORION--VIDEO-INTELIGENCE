from __future__ import annotations

import socket

import pytest

from orion_video.source_policy import SourceURLPolicyError, validate_source_url


def public_resolver(hostname, *args, **kwargs):
    return [
        (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
    ]


@pytest.mark.parametrize(
    "url",
    [
        "http://www.youtube.com/watch?v=abc",
        "file:///etc/passwd",
        "ftp://www.youtube.com/video",
        "https://user:pass@www.youtube.com/watch?v=abc",
        "https://www.youtube.com:8443/watch?v=abc",
        "https://127.0.0.1/video",
        "https://localhost/video",
        "https://example.com/video",
        "https://www.youtube.com.evil.example/video",
        "https://www.youtube.com/watch?v=abc#t=10",
        "https://www.youtube.com/watch?v=abc#",
        "https://www.youtube.com../watch?v=abc",
    ],
)
def test_rejects_unsafe_or_unsupported_urls(url):
    with pytest.raises(SourceURLPolicyError):
        validate_source_url(url, resolver=public_resolver)


def test_normalizes_supported_https_url():
    result = validate_source_url(
        "https://WWW.YouTube.com/watch?v=abc",
        resolver=public_resolver,
    )
    assert result == "https://www.youtube.com/watch?v=abc"


def test_rejects_private_dns_answer():
    def private_resolver(hostname, *args, **kwargs):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
        ]

    with pytest.raises(SourceURLPolicyError, match="non-public"):
        validate_source_url("https://www.youtube.com/watch?v=abc", resolver=private_resolver)


def test_rejects_mixed_public_and_private_dns_answers():
    def mixed_resolver(hostname, *args, **kwargs):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443)),
        ]

    with pytest.raises(SourceURLPolicyError, match="non-public"):
        validate_source_url("https://www.youtube.com/watch?v=abc", resolver=mixed_resolver)


def test_rejects_dns_failure():
    def failing_resolver(hostname, *args, **kwargs):
        raise socket.gaierror("DNS failure")

    with pytest.raises(SourceURLPolicyError, match="could not be resolved"):
        validate_source_url("https://www.youtube.com/watch?v=abc", resolver=failing_resolver)


def test_rejects_empty_dns_answers():
    with pytest.raises(SourceURLPolicyError, match="no IP addresses"):
        validate_source_url("https://www.youtube.com/watch?v=abc", resolver=lambda *a, **k: [])


def test_rejects_oversized_and_whitespace_urls():
    with pytest.raises(SourceURLPolicyError, match="2048"):
        validate_source_url("https://www.youtube.com/" + "a" * 2048, resolver=public_resolver)
    with pytest.raises(SourceURLPolicyError, match="whitespace"):
        validate_source_url(" https://www.youtube.com/watch?v=abc", resolver=public_resolver)


def test_rejects_malformed_port_and_credentials():
    for url in (
        "https://www.youtube.com:bad/watch?v=abc",
        "https://user@www.youtube.com/watch?v=abc",
    ):
        with pytest.raises(SourceURLPolicyError):
            validate_source_url(url, resolver=public_resolver)



def test_normalizes_single_fully_qualified_host_dot():
    result = validate_source_url(
        "https://WWW.YouTube.com./watch?v=abc",
        resolver=public_resolver,
    )
    assert result == "https://www.youtube.com/watch?v=abc"


def test_rejects_private_ipv6_dns_answer():
    def private_ipv6_resolver(hostname, *args, **kwargs):
        return [
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("fd00::1", 443, 0, 0)),
        ]

    with pytest.raises(SourceURLPolicyError, match="non-public"):
        validate_source_url("https://www.youtube.com/watch?v=abc", resolver=private_ipv6_resolver)


def test_rejects_mixed_public_ipv4_and_private_ipv6_answers():
    def mixed_resolver(hostname, *args, **kwargs):
        return [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET6, socket.SOCK_STREAM, 6, "", ("::1", 443, 0, 0)),
        ]

    with pytest.raises(SourceURLPolicyError, match="non-public"):
        validate_source_url("https://www.youtube.com/watch?v=abc", resolver=mixed_resolver)



def test_rejects_internal_whitespace_in_url():
    for url in (
        "https://www.youtube.com/watch?v=abc def",
        "https://www.youtube.com/watch?v=abc\tdef",
    ):
        with pytest.raises(SourceURLPolicyError, match="whitespace"):
            validate_source_url(url, resolver=public_resolver)
