#!/usr/bin/env python3
"""Apply the minimal iOS adaptation required by the pinned Tier1 sources."""

from pathlib import Path
import sys


def replace_once(path: Path, old: bytes, new: bytes) -> None:
    data = path.read_bytes()
    occurrences = data.count(old)
    if occurrences != 1:
        raise RuntimeError(f"expected one occurrence of {old!r} in {path}, found {occurrences}")
    path.write_bytes(data.replace(old, new, 1))


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2

    root = Path(sys.argv[1])
    replace_once(
        root / "public/tier1/fileio.h",
        b"#ifdef OSX",
        b"#if defined(OSX) || defined(IOS)",
    )

    source = root / "tier1/fileio.cpp"
    data = source.read_bytes()
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    declaration = newline.join(
        (
            b"//-----------------------------------------------------------------------------",
            b"// Purpose: used by callback functions to push a file onto the list",
            b"//-----------------------------------------------------------------------------",
            b"void CDirWatcher::AddFileToChangeList",
        )
    )
    guard = b"#if defined(WIN32) || defined(OSX) || defined(LINUX) || defined(IOS)" + newline
    if data.count(declaration) != 1:
        raise RuntimeError(f"expected one AddFileToChangeList definition in {source}")
    data = data.replace(declaration, guard + declaration, 1)

    end = newline.join(
        (
            b"",
            b"}",
            b"",
            b"",
            b"//-----------------------------------------------------------------------------",
            b"// Purpose: retrieve any changes",
        )
    )
    if data.count(end) != 1:
        raise RuntimeError(f"expected one AddFileToChangeList end marker in {source}")
    replacement = newline.join(
        (
            b"",
            b"}",
            b"#endif",
            b"",
            b"",
            b"//-----------------------------------------------------------------------------",
            b"// Purpose: retrieve any changes",
        )
    )
    data = data.replace(end, replacement, 1)
    source.write_bytes(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
