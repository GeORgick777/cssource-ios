#!/usr/bin/env python3
"""Use the existing util.h helper instead of the duplicate devshot definition."""

from pathlib import Path
import re
import sys


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2

    source = Path(sys.argv[1]) / "game/server/point_devshot_camera.cpp"
    data = source.read_bytes()
    old = re.compile(
        rb"(?m)^static CBasePlayer \* UTIL_GetLocalPlayerOrListenServerHost\( void \)\r?\n"
        rb"\{\r?\n"
        rb"\tif \( gpGlobals->maxClients > 1 \)\r?\n"
        rb"\t\{\r?\n"
        rb"\t\tif \( engine->IsDedicatedServer\(\) \)\r?\n"
        rb"\t\t\{\r?\n"
        rb"\t\t\treturn NULL;\r?\n"
        rb"\t\t\}\r?\n\r?\n"
        rb"\t\treturn UTIL_GetListenServerHost\(\);\r?\n"
        rb"\t\}\r?\n\r?\n"
        rb"\treturn UTIL_GetLocalPlayer\(\);\r?\n"
        rb"\}\r?\n"
    )
    matches = list(old.finditer(data))
    if not matches and b"UTIL_GetLocalPlayerOrListenServerHost" in data:
        print("Duplicate devshot helper is already absent.")
        return 0
    if len(matches) != 1:
        print(f"ERROR: expected one duplicate devshot helper in {source}", file=sys.stderr)
        return 1

    source.write_bytes(data[:matches[0].start()] + data[matches[0].end():])
    print("Removed duplicate devshot helper; game/server/util.h provides the inline implementation.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
