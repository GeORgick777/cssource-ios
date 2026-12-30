#!/usr/bin/env python3
"""Validate the public documentation in a source archive.

This script validates project metadata only. It does not download upstream
repositories, inspect game assets, or claim that an iOS build exists.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


PUBLIC_DOCUMENTS = (
    "README.md",
    "README.en.md",
    "docs/README.md",
    "docs/PLAYER_GUIDE.md",
    "docs/ARCHITECTURE.md",
    "docs/LEGAL_AND_LICENSES.md",
)
PRIVATE_ROOTS = ("research", ".opencode", "AGENTS.md", "PROJECT_PLAN.md", "ENGINE_RESEARCH.md")


PINNED_INPUTS = (
    "efda7d36c57215bcb0f1e676341e77c448b91a90",
    "c5b901ecef515ea068fa8b8a19ca5cd5353905cb",
    "101f37d3d45c760e95e20176f758b9d309c23885",
)


def load_documents(root: Path) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    documents: list[str] = []

    for relative_path in PUBLIC_DOCUMENTS:
        path = root / relative_path
        if not path.is_file():
            errors.append(f"missing required file: {relative_path}")
            continue

        try:
            content = path.read_text(encoding="utf-8")
        except UnicodeDecodeError as exc:
            errors.append(f"not valid UTF-8: {relative_path} ({exc})")
            continue

        if "\ufffd" in content:
            errors.append(f"replacement character found: {relative_path}")
        if re.search(r"(?m)[ \t]+$", content):
            errors.append(f"trailing whitespace found: {relative_path}")
        documents.append(content)

    return documents, errors


def validate_evidence(documents: list[str]) -> list[str]:
    combined = "\n".join(documents)
    errors: list[str] = []

    for commit in PINNED_INPUTS:
        if commit not in combined:
            errors.append(f"pinned input is missing from documentation: {commit}")

    for marker in ("VERIFIED", "UNKNOWN", "LIKELY"):
        if marker not in combined:
            errors.append(f"required status marker is missing: {marker}")

    if "GameData" not in combined or "Documents" not in combined:
        errors.append("documentation does not mention the external GameData/user-data boundary")
    if "source-engine-ios-render-build" not in combined:
        errors.append("documentation does not mention the selected iOS render candidate")
    if "nillerusr/source-engine" not in combined:
        errors.append("documentation does not mention the nillerusr candidate")

    return errors


def validate_public_paths(root: Path) -> list[str]:
    """Check the archive before any local input or dependency is added."""
    candidates = set(root.glob("*.md")) | set((root / "docs").rglob("*"))
    candidates.update(root / name for name in PRIVATE_ROOTS)
    return [
        f"unexpected file in public documentation: {relative}"
        for path in sorted(candidates)
        if (path.is_file() or path.is_symlink() or (path.parent == root and path.name in PRIVATE_ROOTS and path.exists()))
        if (relative := path.relative_to(root).as_posix()) not in PUBLIC_DOCUMENTS
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path(__file__).resolve().parents[1],
        help="project root (default: the repository containing this script)",
    )
    args = parser.parse_args()

    root = args.root.resolve()
    documents, errors = load_documents(root)
    errors.extend(validate_public_paths(root))
    errors.extend(validate_evidence(documents))

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(f"Public documentation validated ({len(PUBLIC_DOCUMENTS)} files).")
    print("This validates documentation metadata only; it is not an iOS build test.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
