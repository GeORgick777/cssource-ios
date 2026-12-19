#!/usr/bin/env python3
"""Generate the synthetic M2.2 filesystem probe in a new staging directory.

Copy its cstrike directory into a separate, clean app Documents container. This
fixture contains no game data and is only for a filesystem probe, not gameplay.
"""

from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import struct
import sys
import zlib

GAME_DIR = "cstrike"
ARCHIVE_NAME = "cssource_ios_probe_dir.vpk"
SENTINEL_PATH = "cssource_ios_probe/sentinel.txt"
SENTINEL_BYTES = b"CSSource-iOS M2.2 VPK probe\n"

GAMEINFO = f'''"GameInfo"
{{
    "game" "CSSource-iOS M2.2 VPK probe"
    "FileSystem"
    {{
        "SearchPaths"
        {{
            "Game" "|gameinfo_path|{ARCHIVE_NAME}"
        }}
    }}
}}
'''


def vpk_bytes() -> bytes:
    # See vpklib/packedstore_internal.h and packedstore.cpp (Write, ReadData)
    # at efda7d36c57215bcb0f1e676341e77c448b91a90. The embedded-data reader
    # adds sizeof(VPKDirHeader_t) (28 bytes), so use v2 for this fixture.
    directory, filename = SENTINEL_PATH.split("/")
    basename, extension = filename.rsplit(".", 1)
    tree = f"{extension}\0{directory}\0{basename}\0".encode("ascii")
    # CRC32, preload length, embedded archive index, offset, length, end marker.
    tree += struct.pack("<IHHIIH", zlib.crc32(SENTINEL_BYTES), 0, 0x7FFF,
                        0, len(SENTINEL_BYTES), 0xFFFF)
    tree += b"\0\0\0"  # End files, directories and extensions.

    # There are no numbered chunks and no signature. Use the v2 writer's
    # checksum sections, including the digest of the empty chunk-hash section.
    header = struct.pack("<7I", 0x55AA1234, 2, len(tree), len(SENTINEL_BYTES), 0, 48, 0)
    checksums = hashlib.md5(tree, usedforsecurity=False).digest()
    checksums += hashlib.md5(b"", usedforsecurity=False).digest()
    body = header + tree + SENTINEL_BYTES + checksums
    return body + hashlib.md5(body, usedforsecurity=False).digest()


def make_fixture(output: Path) -> Path:
    """Write a new staging tree without merging into an existing directory."""
    files = {ARCHIVE_NAME: vpk_bytes(), "gameinfo.txt": GAMEINFO.encode("ascii")}
    output.mkdir()  # Exclusive mkdir: refuse even an empty existing directory.
    game_dir = output / GAME_DIR
    game_dir.mkdir()
    for name, content in files.items():
        with (game_dir / name).open("xb") as stream:
            stream.write(content)
    return game_dir


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path,
                        help="new staging directory under an existing parent")
    args = parser.parse_args(argv)
    try:
        game_dir = make_fixture(args.output)
    except FileExistsError as error:
        print(f"ERROR: path already exists: {error.filename}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(f"Copy {game_dir} to a clean app Documents directory as cstrike.")
    print(f"GAME:{SENTINEL_PATH}: {len(SENTINEL_BYTES)} bytes, hex={SENTINEL_BYTES.hex()}")
    print(f"Negative control: move {ARCHIVE_NAME} out of Documents and relaunch.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
