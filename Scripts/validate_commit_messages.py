#!/usr/bin/env python3
"""Reject invalid UTF-8 and replacement-question runs in reachable Git commits."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request


def validate_message(commit: str, message: bytes) -> list[str]:
    errors: list[str] = []
    try:
        decoded = message.decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        return [f"commit message is not valid UTF-8: {commit} ({exc})"]

    if re.search(r"\?{3,}", decoded):
        errors.append(f"commit message contains a run of replacement question marks: {commit}")
    return errors


def github_commit_message(commit: str) -> bytes:
    repository = os.environ.get("GITHUB_REPOSITORY")
    token = os.environ.get("GH_TOKEN")
    if not repository:
        raise RuntimeError("git objects unavailable and GITHUB_REPOSITORY is not configured")
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "cssource-ios-commit-validator",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repository}/git/commits/{commit}",
        headers=headers,
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    return payload["message"].encode("utf-8")


def main() -> int:
    errors: list[str] = []
    try:
        commits = subprocess.run(
            ["git", "rev-list", "--all"],
            check=True,
            capture_output=True,
            text=True,
            encoding="ascii",
        ).stdout.splitlines()
    except (OSError, subprocess.CalledProcessError):
        commit = os.environ.get("GITHUB_SHA")
        if not commit:
            print("ERROR: cannot enumerate Git commits and GITHUB_SHA is not set", file=sys.stderr)
            return 2
        try:
            errors.extend(validate_message(commit, github_commit_message(commit)))
        except (OSError, RuntimeError, KeyError, urllib.error.URLError) as exc:
            print(f"ERROR: cannot read current GitHub commit message: {exc}", file=sys.stderr)
            return 2
        if errors:
            for error in errors:
                print(f"ERROR: {error}", file=sys.stderr)
            return 1
        print(f"Commit message validation passed (GitHub API: {commit}).")
        return 0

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

        errors.extend(validate_message(commit, message))

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(f"Commit message validation passed ({len(commits)} reachable commits).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
