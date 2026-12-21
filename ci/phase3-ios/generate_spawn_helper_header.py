#!/usr/bin/env python3
"""Generate the byte-array header consumed by the pinned point_template.cpp."""

from pathlib import Path
import sys


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2

    root = Path(sys.argv[1])
    source = root / "game/server/spawn_helper.nut"
    target = root / "game/server/spawn_helper_nut.h"
    if not source.is_file():
        print(f"ERROR: required pinned script is missing: {source}", file=sys.stderr)
        return 1

    values = [f"0x{value:02x}" for value in source.read_bytes()]
    values.append("0x00")
    lines = [", ".join(values[index:index + 16]) for index in range(0, len(values), 16)]
    body = "static unsigned char g_Script_spawn_helper[] = {\n    " + ",\n    ".join(lines) + "\n};\n"
    target.write_text(body, encoding="ascii", newline="\n")
    print(f"Generated {target.relative_to(root).as_posix()} from pinned {source.relative_to(root).as_posix()}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
