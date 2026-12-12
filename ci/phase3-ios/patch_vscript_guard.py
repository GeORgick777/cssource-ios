#!/usr/bin/env python3
"""Guard Portal-only script-instance code for non-Portal Source targets."""

from pathlib import Path
import sys


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2

    source = Path(sys.argv[1]) / "game/shared/baseentity_shared.cpp"
    data = source.read_bytes()
    function_start = data.find(b"HSCRIPT CBaseEntity::GetScriptInstance()")
    marker = b"#ifndef CLIENT_DLL"
    replacement = b"#if !defined(CLIENT_DLL) && defined(PORTAL2)"
    marker_position = data.find(marker, function_start)
    if function_start < 0:
        print(f"ERROR: expected one script-instance implementation in {source}", file=sys.stderr)
        return 1

    if marker_position < 0:
        if data.find(replacement, function_start) >= 0:
            print("Portal-only script-instance guard is already present.")
            return 0
        print(f"ERROR: expected one script-instance implementation in {source}", file=sys.stderr)
        return 1

    if data.count(marker, function_start) != 1:
        print(f"ERROR: expected one script-instance implementation in {source}", file=sys.stderr)
        return 1

    source.write_bytes(data[:marker_position] + replacement + data[marker_position + len(marker):])
    print("Guarded Portal-only script-instance implementation for non-Portal targets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
