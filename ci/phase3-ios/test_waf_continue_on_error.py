#!/usr/bin/env python3
"""Regression tests for the waf ``--keep`` build-script transformation.

The tests export ``scripts/ios/package-ipa.sh`` and the self-contained ``waf`` binary from
the pinned upstream commit, apply the transformation to a temporary copy and decode the
waflib archive that ``waf`` embeds to prove the option exists and keeps the build failing.
"""

from __future__ import annotations

import bz2
import io
import os
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

import patch_waf_continue_on_error

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

SCRIPT = "scripts/ios/package-ipa.sh"
WAF = "waf"


def pinned(*arguments: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(UPSTREAM), *arguments],
        check=True,
        capture_output=True,
    ).stdout


def embedded_waflib(waf: bytes, names: tuple[str, ...]) -> dict[str, bytes]:
    """Return the requested modules from the bz2/tar archive stored inside the waf file."""
    lines = waf.split(b"\n")
    start = lines.index(b"#==>")
    if lines[start + 2] != b"#<==":
        raise ValueError("unexpected waf archive framing")
    encoded = lines[start + 1][1:].replace(b"#_", b"\n").replace(b"#V", b"\r").replace(b"#2", b"\x00")
    archive = tarfile.open(fileobj=io.BytesIO(bz2.decompress(encoded)))
    modules = {member.name: archive.extractfile(member).read() for member in archive.getmembers() if member.name in names}
    missing = set(names) - set(modules)
    if missing:
        raise ValueError(f"waflib modules not found in waf: {sorted(missing)}")
    return modules


class WafContinueOnErrorPatchTest(unittest.TestCase):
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
        cls.pristine = pinned("show", f"HEAD:{SCRIPT}")
        target = cls.root / SCRIPT
        target.parent.mkdir(parents=True)
        target.write_bytes(cls.pristine)
        cls.changed = patch_waf_continue_on_error.transform(target)
        cls.patched = target.read_bytes()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def test_only_the_build_command_changed(self) -> None:
        self.assertTrue(self.changed)
        newline = b"\r\n" if b"\r\n" in self.pristine else b"\n"
        build = b"\n./waf build" + newline
        kept = b"\n./waf build --keep" + newline
        self.assertEqual(self.pristine.count(build), 1)
        self.assertEqual(self.patched.count(kept), 1)
        self.assertNotIn(build, self.patched)
        self.assertEqual(self.patched.replace(kept, build, 1), self.pristine)

    def test_configure_install_and_failure_handling_are_unchanged(self) -> None:
        for fragment in (b"set -euo pipefail", b"./waf configure -T", b"./waf install", b'--build-games="$GAME"'):
            self.assertEqual(self.patched.count(fragment), self.pristine.count(fragment), fragment)
            self.assertGreater(self.patched.count(fragment), 0, fragment)

    def test_transformation_is_idempotent(self) -> None:
        self.assertFalse(patch_waf_continue_on_error.transform(self.root / SCRIPT))
        self.assertEqual((self.root / SCRIPT).read_bytes(), self.patched)

    def test_pinned_waf_implements_keep_and_still_fails_the_build(self) -> None:
        modules = embedded_waflib(
            pinned("show", f"HEAD:{WAF}"),
            ("waflib/Options.py", "waflib/Runner.py", "waflib/Build.py", "waflib/Errors.py"),
        )
        # The command-line parser of the exact waf binary the script runs registers the option ...
        self.assertIn(b"p('-k', '--keep'", modules["waflib/Options.py"])
        # ... the build context stores it ...
        self.assertIn(b"self.keep = Options.options.keep", modules["waflib/Build.py"])
        # ... and the scheduler skips only the stop flag with it: every failed task is still recorded.
        runner = modules["waflib/Runner.py"].decode("utf-8")
        first = runner.index("\tdef error_handler(self, tsk):")
        handler = runner[first:runner.index("\tdef task_status(self, tsk):", first)]
        self.assertIn(
            "\t\tif not self.bld.keep:\n"
            "\t\t\tself.stop = True\n"
            "\t\tself.error.append(tsk)",
            handler,
        )
        # Recorded tasks fail the build after the scheduler returns, so the script still exits non-zero.
        build = modules["waflib/Build.py"].decode("utf-8")
        self.assertIn("\t\tif self.producer.error:\n\t\t\traise Errors.BuildError(self.producer.error)", build)
        self.assertIn(b"lst = ['Build failed']", modules["waflib/Errors.py"])


if __name__ == "__main__":
    unittest.main()
