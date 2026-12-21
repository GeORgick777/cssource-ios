"""Host checks for the synthetic fixture, not a test of iPhoneOS IFileSystem."""

from __future__ import annotations

import binascii
import hashlib
from pathlib import Path
import re
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import make_ios_vpk_probe as probe


class IOSVPKProbeTest(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.output = self.root / "staged fixture"

    def run_cli(self):
        return subprocess.run(
            [sys.executable, "-X", "utf8", str(Path(probe.__file__).resolve()),
             "--output", str(self.output)],
            cwd=self.root, capture_output=True, encoding="utf-8", check=False,
        )

    def test_vpk_v2_contains_one_embedded_sentinel(self):
        game_dir = probe.make_fixture(self.output)
        archive = (game_dir / "cssource_ios_probe_dir.vpk").read_bytes()
        magic, version, tree_size, data_size, chunk_hash_size, self_hash_size, sig_size = (
            struct.unpack_from("<7I", archive)
        )
        self.assertEqual((magic, version), (0x55AA1234, 2))
        self.assertEqual((chunk_hash_size, self_hash_size, sig_size), (0, 48, 0))
        tree_end = 28 + tree_size
        data_end = tree_end + data_size
        self.assertEqual(len(archive), data_end + self_hash_size)

        tree = archive[28:tree_end]
        extension, directory, basename, entry = tree.split(b"\0", 3)
        self.assertEqual((extension, directory, basename),
                         (b"txt", b"cssource_ios_probe", b"sentinel"))
        crc, preload, index, offset, length, terminator = struct.unpack_from("<IHHIIH", entry)
        self.assertEqual((preload, index, offset, terminator), (0, 0x7FFF, 0, 0xFFFF))
        self.assertEqual(entry[18:], b"\0\0\0")

        # CPackedStore::ReadData adds the v2 header and declared tree size for
        # archive index 0x7fff. The result must be exact, including the newline.
        content = archive[tree_end + offset:tree_end + offset + length]
        self.assertEqual(content, b"CSSource-iOS M2.2 VPK probe\n")
        self.assertEqual(length, data_size)
        self.assertEqual(crc, binascii.crc32(content))
        self.assertEqual(archive[data_end:data_end + 16],
                         hashlib.md5(tree, usedforsecurity=False).digest())
        self.assertEqual(archive[data_end + 16:data_end + 32],
                         bytes.fromhex("d41d8cd98f00b204e9800998ecf8427e"))
        self.assertEqual(archive[-16:], hashlib.md5(archive[:-16], usedforsecurity=False).digest())

    def test_gameinfo_mounts_only_the_archive_and_removal_leaves_no_fallback(self):
        game_dir = probe.make_fixture(self.output)
        self.assertEqual(list(self.output.iterdir()), [game_dir])
        self.assertEqual(game_dir.name, "cstrike")
        self.assertEqual({p.name for p in game_dir.iterdir()},
                         {"gameinfo.txt", "cssource_ios_probe_dir.vpk"})
        gameinfo = game_dir / "gameinfo.txt"
        config = gameinfo.read_text(encoding="ascii")
        # Read the only SearchPaths entry and resolve |gameinfo_path| as in
        # FileSystem_LoadSearchPaths, without needing the host's working dir.
        match = re.fullmatch(
            r'"GameInfo"\s*\{\s*"game"\s*"[^"]+"\s*"FileSystem"\s*\{\s*'
            r'"SearchPaths"\s*\{\s*"Game"\s*"\|gameinfo_path\|([^"/\\]+)"'
            r'\s*\}\s*\}\s*\}\s*', config,
        )
        self.assertIsNotNone(match)
        archive = gameinfo.parent / match[1]
        self.assertEqual(archive.name, "cssource_ios_probe_dir.vpk")
        self.assertTrue(archive.is_file())
        archive.rename(self.root / archive.name)
        self.assertEqual(list(game_dir.rglob("*")), [gameinfo])
        self.assertEqual(gameinfo.read_text(encoding="ascii"), config)

    def test_fixture_has_identical_bytes_in_another_staging_directory(self):
        first = probe.make_fixture(self.output)
        second = probe.make_fixture(self.root / "second")
        for path in first.iterdir():
            self.assertEqual(path.read_bytes(), (second / path.name).read_bytes())

    def test_cli_reports_the_payload_and_refuses_to_regenerate_in_place(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("GAME:cssource_ios_probe/sentinel.txt: 28 bytes", result.stdout)
        self.assertIn("hex=4353536f757263652d694f53204d322e322056504b2070726f62650a", result.stdout)
        gameinfo = self.output / "cstrike" / "gameinfo.txt"
        gameinfo.write_bytes(b"user's gameinfo")

        result = self.run_cli()
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(self.output), result.stderr)
        self.assertEqual(gameinfo.read_bytes(), b"user's gameinfo")

    def test_existing_empty_directory_is_not_used(self):
        self.output.mkdir()
        with self.assertRaises(FileExistsError):
            probe.make_fixture(self.output)
        self.assertEqual(list(self.output.iterdir()), [])

    def test_existing_file_is_not_overwritten(self):
        self.output.write_bytes(b"user file")
        with self.assertRaises(FileExistsError):
            probe.make_fixture(self.output)
        self.assertEqual(self.output.read_bytes(), b"user file")


if __name__ == "__main__":
    unittest.main()
