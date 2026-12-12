#!/usr/bin/env python3
"""Remove the pinned waf manifest's unconditional reference to absent vscript."""

from pathlib import Path
import re
import sys


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2

    root = Path(sys.argv[1])
    manifest = root / "wscript"
    vscript = root / "vscript"
    if vscript.exists():
        print(f"ERROR: expected vscript directory to be absent: {vscript}", file=sys.stderr)
        return 1

    data = manifest.read_bytes()
    entry = re.compile(rb"(?m)^        'vscript',\r?\n")
    if len(entry.findall(data)) != 1:
        print(f"ERROR: expected exactly one unconditional vscript entry in {manifest}", file=sys.stderr)
        return 1

    manifest.write_bytes(entry.sub(b"", data, count=1))
    print("Removed unconditional vscript manifest entry; conditional Portal entries remain unchanged.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
