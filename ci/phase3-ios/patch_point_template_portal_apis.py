#!/usr/bin/env python3
"""Guard Portal-only point-template APIs absent from the pinned CS:S target."""

from pathlib import Path
import re
import sys


def replace_once(data: bytes, old: bytes, new: bytes, source: Path) -> bytes:
    if data.count(old) != 1:
        raise RuntimeError(f"expected one matching Source fragment in {source}")
    return data.replace(old, new, 1)


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2

    source = Path(sys.argv[1]) / "game/server/point_template.cpp"
    data = source.read_bytes()
    name_purge = re.compile(
        rb"(?m)^\t\tif\( AllowNameFixup\(\) \)\r?\n"
        rb"\t\t\{\r?\n"
        rb"\t\t\tpEntity->MarkNeedsNamePurge\(\);\r?\n"
        rb"\t\t\}\r?\n"
    )
    matches = list(name_purge.finditer(data))
    if len(matches) != 1:
        raise RuntimeError(f"expected one matching name-purge fragment in {source}")
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    replacement = newline.join((
        b"#ifdef PORTAL2",
        b"\t\tif( AllowNameFixup() )",
        b"\t\t{",
        b"\t\t\tpEntity->MarkNeedsNamePurge();",
        b"\t\t}",
        b"#endif",
        b"",
    ))
    match = matches[0]
    data = data[:match.start()] + replacement + data[match.end():]
    script_start = data.index(b"void ScriptInstallPreSpawnHook()")
    script_end = len(data)
    script_block = data[script_start:script_end]
    if b"#ifdef PORTAL2" in script_block:
        raise RuntimeError(f"Portal script block was already transformed in {source}")
    if not script_block.endswith(newline):
        raise RuntimeError(f"unexpected line endings at end of {source}")
    guarded = b"#ifdef PORTAL2" + newline + script_block + b"#else" + newline + b'''void ScriptInstallPreSpawnHook()
{
}

bool ScriptPreInstanceSpawn( CScriptScope *, CBaseEntity *, string_t )
{
\treturn true;
}

void ScriptPostSpawn( CScriptScope *, CBaseEntity **, int )
{
}

#endif // PORTAL2

'''.replace(b"\n", newline)
    data = data[:script_start] + guarded + data[script_end:]
    data = replace_once(
        data,
        b"ppEntities[i]->GetEntityNameAsCStr()",
        b"ppEntities[i]->GetEntityName().ToCStr()",
        source,
    )
    source.write_bytes(data)
    print("Guarded Portal-only point-template APIs and adapted entity-name access.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        raise SystemExit(1)
