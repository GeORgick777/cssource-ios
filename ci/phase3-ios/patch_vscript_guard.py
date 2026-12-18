#!/usr/bin/env python3
"""Guard Portal-only script-instance code for non-Portal Source targets."""

from pathlib import Path
import sys


def transform(source: Path) -> bool:
    """Restrict the VM-backed body of ``CBaseEntity::GetScriptInstance()``.

    ``game/shared/baseentity_shared.cpp`` defines ``CBaseEntity::GetScriptInstance()``
    for every target. Only the server branch talks to ``g_pScriptVM``, which the
    pinned tree defines in the Portal 2-only unit ``game/shared/portal2/vscript_shared.cpp``.
    The function itself and its client branch stay unchanged.

    Returns True when the file was rewritten, False when the guard already exists.
    """
    data = source.read_bytes()
    function_start = data.find(b"HSCRIPT CBaseEntity::GetScriptInstance()")
    marker = b"#ifndef CLIENT_DLL"
    replacement = b"#if !defined(CLIENT_DLL) && defined(PORTAL2)"
    marker_position = data.find(marker, function_start)
    if function_start < 0:
        raise RuntimeError(f"expected one script-instance implementation in {source}")

    if marker_position < 0:
        if data.find(replacement, function_start) >= 0:
            return False
        raise RuntimeError(f"expected one script-instance implementation in {source}")

    if data.count(marker, function_start) != 1:
        raise RuntimeError(f"expected one script-instance implementation in {source}")

    source.write_bytes(data[:marker_position] + replacement + data[marker_position + len(marker):])
    return True


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2

    try:
        changed = transform(Path(sys.argv[1]) / "game/shared/baseentity_shared.cpp")
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if changed:
        print("Guarded Portal-only script-instance implementation for non-Portal targets.")
    else:
        print("Portal-only script-instance guard is already present.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
