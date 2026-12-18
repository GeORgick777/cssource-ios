#!/usr/bin/env python3
"""Exclude the Portal VScript runtime from game targets built without ``PORTAL2``.

Pinned upstream (``efda7d36c57215bcb0f1e676341e77c448b91a90``) carries a Portal-only
VScript back-port inside shared server base files that ``server_base.vpc`` compiles
for every game:

* ``game/server/baseentity.cpp`` ends with code that reads ``g_pScriptVM`` and calls
  the static member ``CBaseEntity::GetScriptDesc()``, which ``baseentity.h`` declares
  but nothing defines. The only definition of ``g_pScriptVM`` is the Portal 2-only
  unit ``game/shared/portal2/vscript_shared.cpp``.
* ``CScriptScopeT`` in ``public/vscript/ivscript.h`` is inline and its destructor
  reaches ``g_pScriptVM`` through ``CDefScriptScopeBase::GetVM()``. A ``CScriptScope``
  member therefore makes ``CBaseEntity::~CBaseEntity()`` reference ``_g_pScriptVM``.
* ``point_template.cpp`` and ``sceneentity.cpp`` call VM-backed spawn hooks and
  script conversions.

For targets configured without ``PORTAL2`` (``hl2``, ``cstrike``) the transformation:

* keeps every ``CBaseEntity`` declaration except the ``m_ScriptScope`` member and its
  accessor. ``CBaseEntity::GetScriptInstance()`` stays declared because
  ``game/shared/baseentity_shared.cpp`` defines it for every target
  (``patch_vscript_guard.py`` removes its VM use).
* compiles the VM-backed ``baseentity.cpp`` implementation only under ``PORTAL2`` and
  defines VM-free ``ValidateScriptScope()`` / ``RunPrecacheScripts()`` otherwise. The
  latter is virtual, so a definition is required for every vtable.
* guards the point-template and scene-entity call sites that need the VM.

Nothing is fabricated: no ``g_pScriptVM`` value and no ``GetScriptDesc`` definition is
introduced. Under ``PORTAL2`` every touched line preprocesses exactly as upstream.
"""

from pathlib import Path
import re
import sys

PORTAL2_IFDEF = b"#ifdef PORTAL2"
PORTAL2_ENDIF = b"#endif // PORTAL2"
TAIL_MARKER = b"// --- VScript Global VM & Description ---"
EXPECTED_TAIL = (
    b"extern IScriptVM *g_pScriptVM;",
    b'BEGIN_SCRIPTDESC_ROOT( CBaseEntity, "Base entity class" )',
    b"END_SCRIPTDESC()",
    b"bool CBaseEntity::ValidateScriptScope()",
    b"HSCRIPT CBaseEntity::GetScriptInstance()",
    b"void CBaseEntity::RunPrecacheScripts()",
)
NON_PORTAL_IMPLEMENTATION = (
    b"// Targets built without VScript own no script VM, so the entity scope can never be",
    b'// initialized. Upstream already treats a NULL g_pScriptVM as "no scope".',
    b"bool CBaseEntity::ValidateScriptScope()",
    b"{",
    b"\treturn false;",
    b"}",
    b"",
    b"void CBaseEntity::RunPrecacheScripts()",
    b"{",
    b"}",
)


def newline_of(data: bytes) -> bytes:
    return b"\r\n" if b"\r\n" in data else b"\n"


def assert_guardable(data: bytes, start: int, label: str, path: Path) -> bytes:
    newline = newline_of(data)
    if data[:start].endswith(PORTAL2_IFDEF + newline):
        raise RuntimeError(f"{label} is already guarded in {path}")
    return newline


def guard_range(data: bytes, start: int, end: int, label: str, path: Path, fallback: bytes = b"") -> bytes:
    """Keep ``data[start:end]`` for PORTAL2 builds and compile ``fallback`` otherwise."""
    newline = assert_guardable(data, start, label, path)
    body = data[start:end]
    if not body.endswith(b"\n"):
        if data[end:end + len(newline)] == newline:
            # Take the line ending that follows the range instead of adding a blank line.
            end += len(newline)
            body = data[start:end]
        else:
            body += newline
    guarded = PORTAL2_IFDEF + newline + body
    if fallback:
        if not fallback.endswith(b"\n"):
            fallback += newline
        guarded += b"#else" + newline + fallback
    return data[:start] + guarded + PORTAL2_ENDIF + newline + data[end:]


def guard_line(data: bytes, pattern: bytes, label: str, path: Path) -> bytes:
    """Guard the single line matching ``pattern``."""
    matches = list(re.finditer(pattern, data, re.MULTILINE))
    if len(matches) != 1:
        raise RuntimeError(f"expected one {label} in {path}; found {len(matches)}")
    match = matches[0]
    return guard_range(data, match.start(), match.end(), label, path)


def guard_statement(data: bytes, statement: bytes, label: str, path: Path, fallback: bytes = b"") -> bytes:
    """Guard the single ``statement`` (with its line ending) that needs the script VM."""
    if data.count(statement) != 1:
        raise RuntimeError(f"expected one {label} in {path}")
    start = data.index(statement)
    newline = assert_guardable(data, start, label, path)
    guarded = PORTAL2_IFDEF + newline + statement
    if fallback:
        if not fallback.endswith(b"\n"):
            fallback += newline
        guarded += b"#else" + newline + fallback
    return data[:start] + guarded + PORTAL2_ENDIF + newline + data[start + len(statement):]


def function_end(data: bytes, start: int) -> int:
    """Return the offset just past the closing brace of the function at ``start``."""
    brace = data.find(b"{", start)
    if brace < 0:
        raise RuntimeError(f"expected a function body at offset {start}")
    depth = 0
    for position in range(brace, len(data)):
        if data[position] == 0x7B:  # {
            depth += 1
        elif data[position] == 0x7D:  # }
            depth -= 1
            if depth == 0:
                return position + 1
    raise RuntimeError("unbalanced function body")


def line_start(data: bytes, offset: int) -> int:
    return data.rfind(b"\n", 0, offset) + 1


def transform_base_entity_header(header: Path) -> None:
    data = header.read_bytes()
    data = guard_line(
        data,
        rb"^[ \t]*CScriptScope[ \t]+m_ScriptScope;[ \t]*\r?\n",
        "base entity script scope member",
        header,
    )
    data = guard_line(
        data,
        rb"^[ \t]*CScriptScope\*[ \t]+GetScriptScope\(\)[ \t]*\{[ \t]*return[ \t]*&m_ScriptScope;[ \t]*\}[ \t]*\r?\n",
        "base entity script scope accessor",
        header,
    )
    header.write_bytes(data)


def transform_base_entity_source(source: Path) -> None:
    data = source.read_bytes()
    if data.count(TAIL_MARKER) != 1:
        raise RuntimeError(f"expected one VScript block in {source}")
    start = line_start(data, data.index(TAIL_MARKER))
    tail = data[start:]
    for expected in EXPECTED_TAIL:
        if tail.count(expected) != 1:
            raise RuntimeError(f"expected one {expected!r} in {source}")
    end = function_end(tail, tail.rfind(b"void CBaseEntity::RunPrecacheScripts()"))
    if tail[end:].strip():
        raise RuntimeError(f"unexpected code after the VScript block in {source}")
    newline = newline_of(data)
    data = guard_range(
        data,
        start,
        len(data),
        "base entity VScript implementation",
        source,
        newline.join(NON_PORTAL_IMPLEMENTATION) + newline,
    )
    source.write_bytes(data)


def transform_point_template(template_header: Path, template_source: Path) -> None:
    data = guard_line(
        template_header.read_bytes(),
        rb"(?s)^void ScriptInstallPreSpawnHook\(\);\r?\n.*?^void ScriptPostSpawn\(.*?\r?\n",
        "point-template script declarations",
        template_header,
    )
    template_header.write_bytes(data)

    data = template_source.read_bytes()
    newline = newline_of(data)
    data = guard_statement(data, b"\tScriptInstallPreSpawnHook();" + newline, "point-template spawn hook", template_source)
    # The script-scope term is the Portal back-port; the HL2 condition is the fallback.
    data = guard_statement(
        data,
        b"\t\tif ( AllowNameFixup() && ( Templates_IndexRequiresEntityIOFixup( iTemplateIndex ) || m_ScriptScope.IsInitialized() ) )" + newline,
        "point-template name fixup condition",
        template_source,
        b"\t\tif ( AllowNameFixup() && Templates_IndexRequiresEntityIOFixup( iTemplateIndex ) )",
    )
    # Without a script VM ScriptPreInstanceSpawn() returns true unconditionally, so the
    # VM-free branch keeps the spawned entity exactly like the upstream success path.
    spawn_if = b"\t\tif ( ScriptPreInstanceSpawn( &m_ScriptScope, pEntity, Templates_FindByIndex( iTemplateIndex ) ) )"
    spawn_next = b"\t\tpSpawnList[i].m_nDepth = 0;"
    start = data.find(spawn_if)
    end = data.find(spawn_next, start)
    if start < 0 or end < 0:
        raise RuntimeError(f"expected point-template script spawn block in {template_source}")
    data = guard_range(
        data,
        start,
        end,
        "point-template script spawn block",
        template_source,
        b"\t\tpSpawnList[i].m_pEntity = pEntity;",
    )
    data = guard_statement(
        data,
        b"\tScriptPostSpawn( &m_ScriptScope, (CBaseEntity **)entities.Base(), entities.Count() );" + newline,
        "point-template post-spawn hook",
        template_source,
    )
    definitions = data.find(b"void ScriptInstallPreSpawnHook()")
    if definitions < 0:
        raise RuntimeError(f"expected point-template Portal script functions in {template_source}")
    if not data[:line_start(data, definitions)].endswith(PORTAL2_IFDEF + newline):
        raise RuntimeError(
            "point-template Portal script functions must be guarded by "
            "patch_point_template_portal_apis before this patch"
        )
    template_source.write_bytes(data)


def transform_scene_entity(scene_header: Path, scene_source: Path) -> None:
    newline = newline_of(scene_header.read_bytes())
    data = guard_statement(
        scene_header.read_bytes(),
        b"HSCRIPT ScriptCreateSceneEntity( const char *pszSceneName );" + newline,
        "scene entity script declaration",
        scene_header,
    )
    scene_header.write_bytes(data)

    data = guard_line(
        scene_source.read_bytes(),
        rb"(?s)^inline HSCRIPT ToHScript\( CBaseEntity \*pEnt \).*?^}\r?\n",
        "scene entity script conversion helper",
        scene_source,
    )
    factory = data.find(b"HSCRIPT ScriptCreateSceneEntity( const char *pszSceneName )")
    if factory < 0:
        raise RuntimeError(f"expected scene entity script factory in {scene_source}")
    start = line_start(data, factory)
    scene_source.write_bytes(guard_range(data, start, function_end(data, start), "scene entity script factory", scene_source))


def transform(root: Path) -> None:
    server = root / "game/server"
    transform_base_entity_header(server / "baseentity.h")
    transform_base_entity_source(server / "baseentity.cpp")
    transform_point_template(server / "point_template.h", server / "point_template.cpp")
    transform_scene_entity(server / "sceneentity.h", server / "sceneentity.cpp")


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2
    try:
        transform(Path(sys.argv[1]))
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print("Guarded Portal VScript-only server code for targets built without PORTAL2.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
