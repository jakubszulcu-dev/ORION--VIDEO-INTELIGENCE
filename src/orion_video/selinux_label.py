"""Strict parsing of a two-category SELinux context from kernel diagnostics."""

from __future__ import annotations

import re

_CONTEXT = re.compile(
    r"[a-zA-Z0-9_]+:[a-zA-Z0-9_]+:([a-z_]+):s0:c([0-9]{1,4})([,.])c([0-9]{1,4})",
)


class LabelError(RuntimeError):
    """A private two-category context could not be established."""


def parse_private_categories(label: str, expected_type: str) -> frozenset[int]:
    """Accept an optional trailing NUL and a range only if it denotes exactly two categories."""
    context = label.strip(" \t\r\n").removesuffix("\x00")
    match = _CONTEXT.fullmatch(context)
    if match is None or match[1] != expected_type:
        raise LabelError(f"No private MCS pair observed for {expected_type}.")
    first, last = int(match[2]), int(match[4])
    if not (0 <= first <= 1023 and 0 <= last <= 1023 and first != last):
        raise LabelError("Expected two distinct MCS categories.")
    if match[3] == "." and last != first + 1:
        raise LabelError("The MCS range must contain exactly two categories.")
    return frozenset((first, last))
