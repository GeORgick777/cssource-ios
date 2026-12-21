#!/usr/bin/env python3
"""Regression tests for three build scripts that no test imported.

The renderer workflow applies them to the pinned upstream before every build:
patch_waf_missing_vscript.py (the manifest names the absent vscript directory),
generate_spawn_helper_header.py (point_template.cpp includes a header the tree
does not ship) and patch_devshot_local_player.py (a helper defined twice). No
test read them, so a change that broke one was seen only after a macOS runner
had spent its time on the build. The tests export the files each script reads
from the pinned commit, run its main() on a temporary copy and compare the
result with the pristine bytes.
"""

from __future__ import annotations

import contextlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import generate_spawn_helper_header
import patch_devshot_local_player
import patch_waf_missing_vscript

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

MANIFEST = "wscript"
CAMERA = "game/server/point_devshot_camera.cpp"
UTIL_H = "game/server/util.h"
POINT_TEMPLATE = "game/server/point_template.cpp"
SCRIPT = "game/server/spawn_helper.nut"
HEADER = "game/server/spawn_helper_nut.h"


def pinned(*arguments: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(UPSTREAM), *arguments],
        check=True,
        capture_output=True,
    ).stdout


class PinnedUpstreamCase(unittest.TestCase):
    """A temporary tree with the pristine bytes of the pinned commit in it."""

    @classmethod
    def setUpClass(cls) -> None:
        if not (UPSTREAM / ".git").exists():
            if REQUIRE_UPSTREAM:
                raise RuntimeError(f"pinned upstream checkout is required: {UPSTREAM}")
            raise unittest.SkipTest(f"pinned upstream checkout is not available: {UPSTREAM}")
        head = pinned("rev-parse", "HEAD").decode().strip()
        if head != PINNED_UPSTREAM:
            raise RuntimeError(f"upstream checkout is at {head}, expected {PINNED_UPSTREAM}")

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)

    @staticmethod
    def pristine(name: str) -> bytes:
        return pinned("show", f"HEAD:{name}")

    def export(self, name: str, data: bytes | None = None) -> Path:
        target = self.root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self.pristine(name) if data is None else data)
        return target

    def run_script(self, module, arguments: list[str]) -> tuple[int, str, str]:
        """main() of the script with the given command line: status, stdout, stderr."""
        out, err = io.StringIO(), io.StringIO()
        argv = [module.__file__, *arguments]
        with mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = module.main()
        return code, out.getvalue(), err.getvalue()


class WafMissingVscriptPatchTest(PinnedUpstreamCase):
    ENTRY = re.compile(rb"(?m)^        'vscript',\r?\n")
    CONDITIONAL = b"game_projects.append('vscript')"

    def test_the_pinned_manifest_names_vscript_once_unconditionally(self) -> None:
        manifest = self.pristine(MANIFEST)
        self.assertEqual(len(self.ENTRY.findall(manifest)), 1)
        # The two conditional entries of the Portal projects are not the patch's business.
        self.assertEqual(manifest.count(self.CONDITIONAL), 2)

    def test_the_pinned_tree_has_no_vscript_directory(self) -> None:
        self.assertEqual(pinned("ls-tree", "HEAD", "vscript"), b"")

    def test_the_patch_removes_the_entry_and_nothing_else(self) -> None:
        manifest = self.export(MANIFEST)
        pristine = manifest.read_bytes()
        code, out, err = self.run_script(patch_waf_missing_vscript, [str(self.root)])
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(manifest.read_bytes(), self.ENTRY.sub(b"", pristine, count=1))
        self.assertEqual(manifest.read_bytes().count(self.CONDITIONAL), 2)
        self.assertIn("Removed unconditional vscript manifest entry", out)

    def test_a_tree_with_a_vscript_directory_is_refused(self) -> None:
        manifest = self.export(MANIFEST)
        pristine = manifest.read_bytes()
        (self.root / "vscript").mkdir()
        code, out, err = self.run_script(patch_waf_missing_vscript, [str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("expected vscript directory to be absent", err)
        self.assertEqual(manifest.read_bytes(), pristine)

    def test_a_manifest_without_the_entry_is_refused(self) -> None:
        # The patch is not idempotent: a second run on a patched manifest fails.
        patched = self.ENTRY.sub(b"", self.pristine(MANIFEST), count=1)
        manifest = self.export(MANIFEST, patched)
        code, _, err = self.run_script(patch_waf_missing_vscript, [str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("expected exactly one unconditional vscript entry", err)
        self.assertEqual(manifest.read_bytes(), patched)

    def test_a_manifest_with_the_entry_twice_is_refused(self) -> None:
        doubled = self.ENTRY.sub(lambda match: match.group(0) * 2, self.pristine(MANIFEST), count=1)
        manifest = self.export(MANIFEST, doubled)
        code, _, err = self.run_script(patch_waf_missing_vscript, [str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("expected exactly one unconditional vscript entry", err)
        self.assertEqual(manifest.read_bytes(), doubled)

    def test_the_command_line(self) -> None:
        for arguments in ([], [str(self.root), "extra"]):
            with self.subTest(arguments=arguments):
                code, out, err = self.run_script(patch_waf_missing_vscript, arguments)
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err.startswith("usage: "), err)


class DevshotLocalPlayerPatchTest(PinnedUpstreamCase):
    SIGNATURE = b"static CBasePlayer * UTIL_GetLocalPlayerOrListenServerHost( void )"
    CALL = b"UTIL_GetLocalPlayerOrListenServerHost()"
    CALLS_IN_THE_PINNED_CAMERA = 4

    def definition(self, source: bytes) -> bytes:
        """The duplicate helper: from its signature to the newline behind its closing brace."""
        newline = b"\r\n" if b"\r\n" in source else b"\n"
        start = source.index(self.SIGNATURE + newline)
        end = source.index(newline + b"}" + newline, start) + 2 * len(newline) + 1
        return source[start:end]

    def test_the_pinned_camera_defines_the_helper_and_util_h_the_inline_one(self) -> None:
        camera = self.pristine(CAMERA)
        self.assertEqual(camera.count(self.SIGNATURE), 1)
        self.assertEqual(camera.count(self.CALL), self.CALLS_IN_THE_PINNED_CAMERA)
        inline = b"inline CBasePlayer *UTIL_GetLocalPlayerOrListenServerHost( void )"
        self.assertEqual(self.pristine(UTIL_H).count(inline), 1)

    def test_the_patch_removes_the_definition_and_keeps_every_call(self) -> None:
        camera = self.export(CAMERA)
        pristine = camera.read_bytes()
        code, out, err = self.run_script(patch_devshot_local_player, [str(self.root)])
        self.assertEqual((code, err), (0, ""))
        patched = camera.read_bytes()
        self.assertEqual(patched, pristine.replace(self.definition(pristine), b"", 1))
        self.assertNotIn(self.SIGNATURE, patched)
        self.assertEqual(patched.count(self.CALL), self.CALLS_IN_THE_PINNED_CAMERA)
        self.assertIn("Removed duplicate devshot helper", out)

    def test_the_second_run_reports_the_helper_absent(self) -> None:
        camera = self.export(CAMERA)
        pristine = camera.read_bytes()
        self.run_script(patch_devshot_local_player, [str(self.root)])
        patched = camera.read_bytes()
        code, out, err = self.run_script(patch_devshot_local_player, [str(self.root)])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("already absent", out)
        self.assertEqual(camera.read_bytes(), patched)
        self.assertNotIn(self.SIGNATURE, patched)
        self.assertIn(self.SIGNATURE, pristine)

    def test_a_file_that_defines_the_helper_twice_is_refused(self) -> None:
        pristine = self.pristine(CAMERA)
        definition = self.definition(pristine)
        doubled = pristine.replace(definition, definition + definition, 1)
        camera = self.export(CAMERA, doubled)
        code, _, err = self.run_script(patch_devshot_local_player, [str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("expected one duplicate devshot helper", err)
        self.assertEqual(camera.read_bytes(), doubled)

    def test_a_file_that_does_not_name_the_helper_is_refused(self) -> None:
        absent = b"// no helper here\n"
        camera = self.export(CAMERA, absent)
        code, _, err = self.run_script(patch_devshot_local_player, [str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("expected one duplicate devshot helper", err)
        self.assertEqual(camera.read_bytes(), absent)

    def test_the_command_line(self) -> None:
        for arguments in ([], [str(self.root), "extra"]):
            with self.subTest(arguments=arguments):
                code, out, err = self.run_script(patch_devshot_local_player, arguments)
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err.startswith("usage: "), err)


class SpawnHelperHeaderTest(PinnedUpstreamCase):
    VALUE = re.compile(rb"0x[0-9a-f]{2}")
    HEAD = b"static unsigned char g_Script_spawn_helper[] = {\n    "
    TAIL = b"\n};\n"

    def values(self, header: bytes) -> list[int]:
        return [int(value, 16) for value in self.VALUE.findall(header)]

    def test_the_pinned_tree_ships_the_script_and_not_the_header(self) -> None:
        self.assertTrue(self.pristine(SCRIPT))
        self.assertEqual(pinned("ls-tree", "HEAD", HEADER), b"")

    def test_the_pinned_point_template_includes_the_header_and_runs_the_array(self) -> None:
        template = self.pristine(POINT_TEMPLATE)
        self.assertEqual(template.count(b'#include "spawn_helper_nut.h"'), 1)
        self.assertEqual(template.count(b'g_pScriptVM->Run( g_Script_spawn_helper, "spawn_helper.nut" )'), 1)

    def test_the_header_is_the_script_and_a_terminating_zero(self) -> None:
        script = self.export(SCRIPT)
        code, out, err = self.run_script(generate_spawn_helper_header, [str(self.root)])
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Generated game/server/spawn_helper_nut.h", out)
        self.assertEqual(self.values((self.root / HEADER).read_bytes()), list(script.read_bytes()) + [0])

    def test_the_header_layout(self) -> None:
        script = self.export(SCRIPT)
        self.run_script(generate_spawn_helper_header, [str(self.root)])
        header = (self.root / HEADER).read_bytes()
        header.decode("ascii")
        self.assertNotIn(b"\r", header)
        self.assertTrue(header.startswith(self.HEAD))
        self.assertTrue(header.endswith(self.TAIL))
        rows = header[len(self.HEAD) : -len(self.TAIL)].split(b",\n    ")
        count = len(script.read_bytes()) + 1  # the script and the terminating zero
        expected = [16] * (count // 16) + ([count % 16] if count % 16 else [])
        self.assertEqual([len(self.VALUE.findall(row)) for row in rows], expected)

    def test_a_missing_script_is_an_error(self) -> None:
        code, out, err = self.run_script(generate_spawn_helper_header, [str(self.root)])
        self.assertEqual((code, out), (1, ""))
        self.assertIn("required pinned script is missing", err)
        self.assertFalse((self.root / HEADER).exists())

    def test_the_command_line(self) -> None:
        for arguments in ([], [str(self.root), "extra"]):
            with self.subTest(arguments=arguments):
                code, out, err = self.run_script(generate_spawn_helper_header, arguments)
                self.assertEqual((code, out), (2, ""))
                self.assertTrue(err.startswith("usage: "), err)


if __name__ == "__main__":
    unittest.main()
