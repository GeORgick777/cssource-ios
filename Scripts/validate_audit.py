#!/usr/bin/env python3
"""Keep private documentation out of the historical archive branch."""

from pathlib import Path


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    documents = sorted(root.rglob("*.md"))
    if documents:
        for path in documents:
            print(f"Unexpected document in the historical branch: {path.relative_to(root)}")
        raise SystemExit(1)
    print("No private documentation in the historical tree.")
