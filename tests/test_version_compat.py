"""Regression tests for the Python runtime compatibility policy."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.version_compat import is_python_version_compatible, parse_major_minor

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    ("recorded", "runtime"),
    [
        ("3.12.13", "3.12.13"),  # exact
        ("3.12.13", "3.12.16"),  # patch update (the CI case)
        ("3.12.13", "3.12.0"),   # older patch
        ("3.12.13", "3.12.16rc1"),  # pre-release of the same minor
        ("3.12", "3.12.16"),     # short form
    ],
)
def test_compatible_python_versions(recorded, runtime):
    assert is_python_version_compatible(recorded, runtime)


@pytest.mark.parametrize(
    ("recorded", "runtime"),
    [
        ("3.12.13", "3.13.0"),  # minor change
        ("3.12.13", "3.11.9"),  # older minor
        ("3.12.13", "4.0.0"),   # major change
        ("3.12.13", "2.7.18"),  # very old
    ],
)
def test_incompatible_python_versions(recorded, runtime):
    assert not is_python_version_compatible(recorded, runtime)


@pytest.mark.parametrize("version", ["", "not-a-version", "python3", None])
def test_malformed_versions_are_rejected(version):
    with pytest.raises(ValueError):
        parse_major_minor(version)


def test_artifact_metadata_keeps_the_exact_training_version():
    metadata = json.loads((PROJECT_ROOT / "artifacts" / "model_metadata.json").read_text())

    # The metadata records the exact environment that produced the artifact;
    # compatibility policy applies at comparison time, not by rewriting it.
    assert metadata["versions"]["python"] == "3.12.13"
