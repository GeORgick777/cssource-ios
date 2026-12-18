#!/usr/bin/env python3
"""Regression tests for the non-Portal VScript source transformation.

The tests export the touched files from the pinned upstream commit with ``git show``,
apply the CI transformation chain to a temporary copy and inspect what a compiler
sees with and without ``PORTAL2``. Only conditional-inclusion directives are
interpreted; unsupported expressions keep their first branch.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import patch_non_portal_vscript
import patch_point_template_portal_apis
import patch_vscript_guard

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

SERVER_FILES = (
    "game/server/baseentity.h",
    "game/server/baseentity.cpp",
    "game/server/point_template.h",
    "game/server/point_template.cpp",
    "game/server/sceneentity.h",
    "game/server/sceneentity.cpp",
)
SHARED_FILE = "game/shared/baseentity_shared.cpp"
SOURCE_FILES = SERVER_FILES + (SHARED_FILE,)

COMMON_SERVER = {"GAME_DLL", "POSIX", "IOS", "SWDS"}
GAME_DEFINES = {
    "hl2": {"HL2_DLL", "USES_SAVERESTORE"},
    "cstrike": {"BOTS", "CSTRIKE_DLL", "NEXT_BOT", "USE_NAV_MESH"},
}
PORTAL2_DEFINES = {"PORTAL", "PORTAL2", "VSCRIPT_SUPPORT", "SEPARATE_VM", "HL2_DLL", "HL2_EPISODIC", "USES_SAVERESTORE"}
CLIENT_DEFINES = {"CLIENT_DLL", "NO_STRING_T", "POSIX", "IOS"}

CONDITIONAL = re.compile(r"^\s*#\s*(ifdef|ifndef|if|elif|else|endif)\b(.*)$")
TOKENS = re.compile(r"defined\s*\(?\s*[A-Za-z_]\w*\s*\)?|[A-Za-z_]\w*|\d+|&&|\|\||!|\(|\)|\S")
OPERATORS = {"!": " not ", "&&": " and ", "||": " or "}
BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
LINE_COMMENT = re.compile(r"//[^\n]*")
STRING_LITERAL = re.compile(r'"(?:[^"\\\n]|\\.)*"')

# Names that only exist together with the VScript runtime or with Portal 2 APIs
# absent from the pinned tree. None of them may survive in a build without PORTAL2.
VM_RUNTIME_NAMES = (
    "g_pScriptVM",
    r"GetVM\s*\(",
    "CScriptScope",
    "m_ScriptScope",
    r"GetScriptDesc\s*\(",
    "BEGIN_SCRIPTDESC",
    r"ToHScript\s*\(",
    "ScriptPreInstanceSpawn",
    "ScriptPostSpawn",
    "ScriptInstallPreSpawnHook",
    "ScriptCreateSceneEntity",
    "MarkNeedsNamePurge",
    "GetEntityNameAsCStr",
)
VM_RUNTIME_PATTERN = re.compile("|".join(fr"\b(?:{name})" for name in VM_RUNTIME_NAMES))
# Declared upstream, never defined, only reachable through the script VM. The
# declaration itself stays; any call to it must fail to link.
RETAINED_DECLARATIONS = ("static ScriptClassDesc_t *GetScriptDesc();",)


def pinned(*arguments: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(UPSTREAM), *arguments],
        check=True,
        capture_output=True,
    ).stdout


def decode(data: bytes) -> str:
    return data.decode("utf-8", errors="replace")


def blank_comments(text: str) -> str:
    """Remove comments while keeping every line break, as the compiler sees the code."""
    text = BLOCK_COMMENT.sub(lambda match: "\n" * match.group(0).count("\n"), text)
    return LINE_COMMENT.sub("", text)


def _condition(expression: str, defined: frozenset[str]) -> bool:
    """Evaluate a preprocessor expression; unknown macros count as undefined."""
    parts: list[str] = []
    for token in TOKENS.findall(expression):
        if token.startswith("defined"):
            parts.append(repr(token[len("defined"):].strip("( )") in defined))
        elif token.isidentifier():
            parts.append(repr(token in defined))
        elif token.isdigit():
            parts.append(repr(int(token) != 0))
        elif token in OPERATORS or token in ("(", ")"):
            parts.append(OPERATORS.get(token, token))
        else:
            return True
    try:
        return bool(eval("".join(parts), {"__builtins__": {}}, {}))  # noqa: S307 - tokens are whitelisted above
    except SyntaxError:
        return True


def conditional_view(text: str, defined: frozenset[str]) -> str:
    """Return the lines a compiler sees for ``defined``."""
    kept: list[str] = []
    stack: list[list[bool]] = []  # parent active, branch active, any branch taken
    code = blank_comments(text).splitlines()
    for line, source in zip(text.splitlines(), code, strict=True):
        match = CONDITIONAL.match(source)
        directive = match.group(1) if match else None
        operand = match.group(2).strip() if match else ""
        if directive in ("ifdef", "ifndef", "if"):
            if directive == "if":
                condition = _condition(operand, defined)
            else:
                condition = (operand in defined) == (directive == "ifdef")
            parent = all(frame[1] for frame in stack)
            stack.append([parent, parent and condition, condition])
        elif directive == "elif":
            if not stack:
                raise ValueError("#elif without #if")
            condition = _condition(operand, defined)
            frame = stack[-1]
            frame[1] = frame[0] and not frame[2] and condition
            frame[2] = frame[2] or condition
        elif directive == "else":
            if not stack:
                raise ValueError("#else without #if")
            frame = stack[-1]
            frame[1] = frame[0] and not frame[2]
            frame[2] = True
        elif directive == "endif":
            if not stack:
                raise ValueError("unbalanced #endif")
            stack.pop()
        elif all(frame[1] for frame in stack):
            kept.append(line)
    if stack:
        raise ValueError("unterminated conditional")
    return "\n".join(kept)


def surviving_runtime_names(text: str) -> list[str]:
    code = STRING_LITERAL.sub('""', blank_comments(text))
    for declaration in RETAINED_DECLARATIONS:
        code = code.replace(declaration, "")
    return sorted(set(match.group(0) for match in VM_RUNTIME_PATTERN.finditer(code)))


class NonPortalVScriptPatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not (UPSTREAM / ".git").exists():
            if REQUIRE_UPSTREAM:
                raise RuntimeError(f"pinned upstream checkout is required: {UPSTREAM}")
            raise unittest.SkipTest(f"pinned upstream checkout is not available: {UPSTREAM}")
        head = pinned("rev-parse", "HEAD").decode().strip()
        if head != PINNED_UPSTREAM:
            raise RuntimeError(f"upstream checkout is at {head}, expected {PINNED_UPSTREAM}")

        cls.directory = tempfile.TemporaryDirectory()
        cls.root = Path(cls.directory.name)
        cls.pristine = {path: pinned("show", f"HEAD:{path}") for path in SOURCE_FILES}
        for path, data in cls.pristine.items():
            target = cls.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        patch_point_template_portal_apis.transform(cls.root)
        cls.shared_guard_applied = patch_vscript_guard.transform(cls.root / SHARED_FILE)
        patch_non_portal_vscript.transform(cls.root)
        cls.patched = {path: (cls.root / path).read_bytes() for path in SOURCE_FILES}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def view(self, path: str, defined: set[str] | frozenset[str], patched: bool = True) -> str:
        source = self.patched if patched else self.pristine
        return conditional_view(decode(source[path]), frozenset(defined))

    def test_shared_script_instance_guard_is_applied(self) -> None:
        self.assertTrue(self.shared_guard_applied)
        self.assertFalse(patch_vscript_guard.transform(self.root / SHARED_FILE))

    def test_base_entity_keeps_declarations_used_by_shared_code(self) -> None:
        for game in GAME_DEFINES:
            defines = COMMON_SERVER | GAME_DEFINES[game]
            header = self.view("game/server/baseentity.h", defines)
            for declaration in (
                "HSCRIPT m_hScriptInstance;",
                "HSCRIPT          GetScriptInstance();",
                "bool             ValidateScriptScope();",
                "virtual void     RunPrecacheScripts();",
                *RETAINED_DECLARATIONS,
            ):
                self.assertIn(declaration, header, f"{declaration} missing for {game}")
            self.assertEqual(surviving_runtime_names(header), [], game)
            # Every virtual member stays, so the vtable layout is the upstream one.
            upstream = self.view("game/server/baseentity.h", defines, patched=False)
            self.assertEqual(header.count("virtual"), upstream.count("virtual"), game)
            self.assertIn("CScriptScope     m_ScriptScope;", self.view("game/server/baseentity.h", COMMON_SERVER | PORTAL2_DEFINES))
            self.assertIn("CScriptScope*    GetScriptScope() { return &m_ScriptScope; }", self.view("game/server/baseentity.h", COMMON_SERVER | PORTAL2_DEFINES))

    def test_base_entity_defines_every_declared_method_once(self) -> None:
        for game in GAME_DEFINES:
            source = self.view("game/server/baseentity.cpp", COMMON_SERVER | GAME_DEFINES[game])
            self.assertEqual(source.count("bool CBaseEntity::ValidateScriptScope()"), 1, game)
            self.assertEqual(source.count("void CBaseEntity::RunPrecacheScripts()"), 1, game)
            # game/shared/baseentity_shared.cpp owns the VM-free GetScriptInstance().
            self.assertEqual(source.count("HSCRIPT CBaseEntity::GetScriptInstance()"), 0, game)
            self.assertIn("bool CBaseEntity::ValidateScriptScope()\n{\n\treturn false;\n}", source, game)
            self.assertIn("void CBaseEntity::RunPrecacheScripts()\n{\n}", source, game)

    def test_shared_script_instance_has_no_vm_use_without_portal2(self) -> None:
        for game, defines in GAME_DEFINES.items():
            server = self.view(SHARED_FILE, COMMON_SERVER | defines)
            self.assertEqual(server.count("HSCRIPT CBaseEntity::GetScriptInstance()"), 1, game)
            self.assertEqual(surviving_runtime_names(server), [], game)
        client = self.view(SHARED_FILE, CLIENT_DEFINES)
        self.assertEqual(client.count("HSCRIPT CBaseEntity::GetScriptInstance()"), 1)
        self.assertEqual(surviving_runtime_names(client), [])

    def test_non_portal_sources_do_not_reference_vscript_runtime(self) -> None:
        for path in SOURCE_FILES:
            for game in GAME_DEFINES:
                view = self.view(path, COMMON_SERVER | GAME_DEFINES[game])
                self.assertEqual(surviving_runtime_names(view), [], f"{path} ({game})")

    def test_point_template_keeps_regular_spawn_path_without_script_scope(self) -> None:
        for game in GAME_DEFINES:
            source = self.view("game/server/point_template.cpp", COMMON_SERVER | GAME_DEFINES[game])
            self.assertEqual(source.count("pSpawnList[i].m_pEntity = pEntity;"), 1, game)
            self.assertIn("Precache();\n}\n\nvoid CPointTemplate::Precache()", source, game)
            self.assertIn("if ( AllowNameFixup() && Templates_IndexRequiresEntityIOFixup( iTemplateIndex ) )", source, game)
            self.assertEqual(surviving_runtime_names(self.view("game/server/point_template.h", COMMON_SERVER | GAME_DEFINES[game])), [], game)
        portal2 = self.view("game/server/point_template.cpp", COMMON_SERVER | PORTAL2_DEFINES)
        self.assertIn("ppEntities[i]->GetEntityName().ToCStr()", portal2)
        self.assertIn("pEntity->MarkNeedsNamePurge();", portal2)
        self.assertIn("if ( ScriptPreInstanceSpawn( &m_ScriptScope, pEntity, Templates_FindByIndex( iTemplateIndex ) ) )", portal2)

    def test_scene_script_factory_and_conversion_are_portal_guarded(self) -> None:
        for game in GAME_DEFINES:
            defines = COMMON_SERVER | GAME_DEFINES[game]
            self.assertEqual(surviving_runtime_names(self.view("game/server/sceneentity.cpp", defines)), [], game)
            self.assertEqual(surviving_runtime_names(self.view("game/server/sceneentity.h", defines)), [], game)
        portal2 = self.view("game/server/sceneentity.cpp", COMMON_SERVER | PORTAL2_DEFINES)
        self.assertIn("inline HSCRIPT ToHScript( CBaseEntity *pEnt )", portal2)
        self.assertIn("HSCRIPT ScriptCreateSceneEntity( const char *pszSceneName )\n{", portal2)
        self.assertIn("HSCRIPT ScriptCreateSceneEntity( const char *pszSceneName );", self.view("game/server/sceneentity.h", COMMON_SERVER | PORTAL2_DEFINES))

    def test_portal2_view_matches_pinned_upstream(self) -> None:
        # patch_point_template_portal_apis replaces the Portal 2 API name that the
        # pinned tree never declares with the equivalent GetEntityName().ToCStr().
        def normalize(text: str) -> str:
            return text.replace("GetEntityName().ToCStr()", "GetEntityNameAsCStr()")

        for path in SERVER_FILES:
            self.assertEqual(
                normalize(self.view(path, COMMON_SERVER | PORTAL2_DEFINES)),
                normalize(self.view(path, COMMON_SERVER | PORTAL2_DEFINES, patched=False)),
                path,
            )
        server = COMMON_SERVER | PORTAL2_DEFINES
        client = CLIENT_DEFINES | {"PORTAL", "PORTAL2", "VSCRIPT_SUPPORT", "HL2_EPISODIC", "HL2_CLIENT_DLL"}
        for defines, name in ((server, "server"), (client, "client")):
            self.assertEqual(self.view(SHARED_FILE, defines), self.view(SHARED_FILE, defines, patched=False), name)

    def test_transformation_rejects_already_guarded_sources(self) -> None:
        with self.assertRaises(RuntimeError):
            patch_non_portal_vscript.transform(self.root)


if __name__ == "__main__":
    unittest.main()
