#!/usr/bin/env python3
"""Reject invalid UTF-8 and replacement-question runs in reachable Git commits."""

from __future__ import annotations

import re
import subprocess
import sys


def main() -> int:
    try:
        commits = subprocess.run(
            ["git", "rev-list", "--all"],
            check=True,
            capture_output=True,
            text=True,
            encoding="ascii",
        ).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"ERROR: cannot enumerate Git commits: {exc}", file=sys.stderr)
        return 2

    errors: list[str] = []
    for commit in commits:
        result = subprocess.run(
            ["git", "cat-file", "commit", commit],
            capture_output=True,
        )
        if result.returncode:
            errors.append(f"cannot read commit object {commit}")
            continue

        _, separator, message = result.stdout.partition(b"\n\n")
        if not separator:
            errors.append(f"commit object has no message separator: {commit}")
            continue

        try:
            decoded = message.decode("utf-8", errors="strict")
        except UnicodeDecodeError as exc:
            errors.append(f"commit message is not valid UTF-8: {commit} ({exc})")
            continue

        if re.search(r"\?{3,}", decoded):
            errors.append(f"commit message contains a run of replacement question marks: {commit}")

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(f"Commit message validation passed ({len(commits)} reachable commits).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
