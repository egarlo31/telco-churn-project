"""Python runtime compatibility policy for serialized model artifacts.

Policy
------
The **major.minor** version recorded at training time must match the runtime.
Patch releases may differ: CPython keeps backwards compatibility within a
minor series, so 3.12.13 (training) and 3.12.16 (CI) are compatible, while
3.12 vs 3.13 is not.

scikit-learn and LightGBM are intentionally *not* covered by this policy: their
exact versions are still compared, because their serialization formats and
numerical behavior can change between patch releases.
"""

from __future__ import annotations

import re

_VERSION_PATTERN = re.compile(r"^\s*(\d+)\.(\d+)")


def parse_major_minor(version: str) -> tuple[int, int]:
    """Return ``(major, minor)`` from a version string.

    Trailing patch numbers and pre-release suffixes (``3.12.16rc1``) are
    ignored. Raises ``ValueError`` for strings without a major.minor prefix.
    """
    match = _VERSION_PATTERN.match(version or "")
    if not match:
        raise ValueError(f"Not a valid Python version string: {version!r}")
    return int(match.group(1)), int(match.group(2))


def is_python_version_compatible(recorded: str, runtime: str) -> bool:
    """True when the runtime shares the recorded major.minor version."""
    return parse_major_minor(recorded) == parse_major_minor(runtime)
