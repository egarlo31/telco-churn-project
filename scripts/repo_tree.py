#!/usr/bin/env python
"""Print the repository architecture without generated or local directories.

Non-destructive: it only reads directory entries.
"""

from __future__ import annotations

from pathlib import Path

# Generated dependencies, caches, build outputs and local configuration.
PRUNED_NAMES = {
    ".git",
    ".venv",
    ".tools",
    ".idea",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    "__pycache__",
    "cache",
    "node_modules",
    "dist",
    "coverage",
    "target",
    ".terraform",
    "catboost_info",
    "test-results",
    "playwright-report",
}


def walk(directory: Path, prefix: str = "") -> None:
    entries = [
        entry
        for entry in sorted(directory.iterdir(), key=lambda item: (item.is_file(), item.name))
        if entry.name not in PRUNED_NAMES and not entry.name.endswith(".pyc")
    ]

    for index, entry in enumerate(entries):
        last = index == len(entries) - 1
        connector = "└── " if last else "├── "
        suffix = "/" if entry.is_dir() else ""
        print(f"{prefix}{connector}{entry.name}{suffix}")
        if entry.is_dir():
            walk(entry, prefix + ("    " if last else "│   "))


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    print(f"{root.name}/")
    walk(root)


if __name__ == "__main__":
    main()
