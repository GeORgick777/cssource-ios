#!/usr/bin/env python3
"""Exclude Portal VScript-only server code from non-Portal game targets."""

from pathlib import Path
import re
import sys


def guard_once(data: bytes, pattern: bytes, label: str, path: Path) -> bytes:
    matches = list(re.finditer(pattern, data, re.MULTILINE))
    if len(matches) != 1:
        raise RuntimeError(f"expected one {label} block in {path}; found {len(matches)}")
    match = matches[0]
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    body = match.group(0)
    if body.startswith(b"#ifdef PORTAL2"):
        raise RuntimeError(f"{label} block is already guarded in {path}")
    return data[:match.start()] + b"#ifdef PORTAL2" + newline + body + b"#endif // PORTAL2" + newline + data[match.end():]


def replace_once(data: bytes, old: bytes, new: bytes, label: str, path: Path) -> bytes:
    if data.count(old) != 1:
        raise RuntimeError(f"expected one {label} in {path}")
    return data.replace(old, new, 1)


def transform(root: Path) -> None:
    newline = b"\r\n" if b"\r\n" in (root / "game/server/baseentity.h").read_bytes() else b"\n"

    header = root / "game/server/baseentity.h"
    data = header.read_bytes()
    data = guard_once(
        data,
        rb"(?ms)^public:\r?\n    HSCRIPT m_hScriptInstance;.*?^\tstatic ScriptClassDesc_t \*GetScriptDesc\(\);\r?\n",
        "base entity script members",
        header,
    )
    header.write_bytes(data)

    source = root / "game/server/baseentity.cpp"
    data = source.read_bytes()
    start = data.find(b"// --- VScript Global VM & Description ---")
    if start < 0:
        raise RuntimeError(f"expected base entity VScript implementation in {source}")
    if data[:start].endswith(b"#ifdef PORTAL2" + newline):
        raise RuntimeError(f"base entity VScript implementation is already guarded in {source}")
    data = data[:start] + b"#ifdef PORTAL2" + newline + data[start:] + b"#endif // PORTAL2" + newline
    source.write_bytes(data)

    template_header = root / "game/server/point_template.h"
    data = template_header.read_bytes()
    data = guard_once(
        data,
        rb"(?ms)^void ScriptInstallPreSpawnHook\(\);\r?\n"
        rb"bool ScriptPreInstanceSpawn\(.*?\r?\n"
        rb"void ScriptPostSpawn\(.*?\r?\n",
        "point-template script declarations",
        template_header,
    )
    template_header.write_bytes(data)

    template_source = root / "game/server/point_template.cpp"
    data = template_source.read_bytes()
    data = replace_once(
        data,
        b"\tScriptInstallPreSpawnHook();" + newline,
        b"#ifdef PORTAL2" + newline + b"\tScriptInstallPreSpawnHook();" + newline + b"#endif" + newline,
        "point-template spawn hook",
        template_source,
    )
    data = replace_once(
        data,
        b"( Templates_IndexRequiresEntityIOFixup( iTemplateIndex ) || m_ScriptScope.IsInitialized() )",
        b"( Templates_IndexRequiresEntityIOFixup( iTemplateIndex )" + newline
        + b"#ifdef PORTAL2" + newline
        + b"\t\t\t|| m_ScriptScope.IsInitialized()" + newline
        + b"#endif" + newline
        + b"\t\t)",
        "point-template script-scope name fixup",
        template_source,
    )
    spawn_start = b"\t\tif ( ScriptPreInstanceSpawn( &m_ScriptScope, pEntity, Templates_FindByIndex( iTemplateIndex ) ) )"
    spawn_end = b"\t\tpSpawnList[i].m_nDepth = 0;"
    start = data.find(spawn_start)
    end = data.find(spawn_end, start)
    if start < 0 or end < 0:
        raise RuntimeError(f"expected point-template script spawn block in {template_source}")
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    old_block = data[start:end]
    new_block = (
        b"#ifdef PORTAL2" + newline + old_block +
        b"#else" + newline + b"\t\tpSpawnList[i].m_pEntity = pEntity;" + newline +
        b"#endif // PORTAL2" + newline
    )
    data = data[:start] + new_block + data[end:]
    data = replace_once(
        data,
        b"\tScriptPostSpawn( &m_ScriptScope, (CBaseEntity **)entities.Base(), entities.Count() );" + newline,
        b"#ifdef PORTAL2" + newline + b"\tScriptPostSpawn( &m_ScriptScope, (CBaseEntity **)entities.Base(), entities.Count() );" + newline + b"#endif" + newline,
        "point-template post-spawn hook",
        template_source,
    )
    script_functions_start = data.find(b"void ScriptInstallPreSpawnHook()")
    if script_functions_start < 0:
        raise RuntimeError(f"expected point-template Portal script functions in {template_source}")
    if not data[:script_functions_start].endswith(b"#ifdef PORTAL2" + newline):
        script_functions = data[script_functions_start:]
        data = data[:script_functions_start] + b"#ifdef PORTAL2" + newline + script_functions + b"#endif // PORTAL2" + newline
    template_source.write_bytes(data)

    scene_header = root / "game/server/sceneentity.h"
    data = scene_header.read_bytes()
    data = replace_once(
        data,
        b"HSCRIPT ScriptCreateSceneEntity( const char *pszSceneName );" + newline,
        b"#ifdef PORTAL2" + newline + b"HSCRIPT ScriptCreateSceneEntity( const char *pszSceneName );" + newline + b"#endif" + newline,
        "scene entity script declaration",
        scene_header,
    )
    scene_header.write_bytes(data)

    scene_source = root / "game/server/sceneentity.cpp"
    data = scene_source.read_bytes()
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    data = guard_once(
        data,
        rb"(?ms)^inline HSCRIPT ToHScript\( CBaseEntity \*pEnt \).*?^}\r?\n",
        "scene entity script conversion helper",
        scene_source,
    )
    scene_function_start = data.find(b"HSCRIPT ScriptCreateSceneEntity( const char *pszSceneName )")
    if scene_function_start < 0:
        raise RuntimeError(f"expected scene entity script factory in {scene_source}")
    if not data[:scene_function_start].endswith(b"#ifdef PORTAL2" + newline):
        function_end = data.find(b"\treturn NULL;" + newline + b"}" + newline, scene_function_start)
        if function_end < 0:
            raise RuntimeError(f"expected scene entity script factory end in {scene_source}")
        function_end += len(b"\treturn NULL;" + newline + b"}" + newline)
        data = data[:scene_function_start] + b"#ifdef PORTAL2" + newline + data[scene_function_start:function_end] + b"#endif // PORTAL2" + newline + data[function_end:]
    scene_source.write_bytes(data)


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2
    try:
        transform(Path(sys.argv[1]))
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Guarded Portal VScript-only server code for non-Portal targets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
