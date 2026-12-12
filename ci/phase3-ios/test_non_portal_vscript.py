#!/usr/bin/env python3
"""Regression tests for the non-Portal VScript source transformation."""

from pathlib import Path
import shutil
import tempfile
import unittest

import patch_non_portal_vscript
import patch_point_template_portal_apis


UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
SOURCE_FILES = (
    "game/server/baseentity.h",
    "game/server/baseentity.cpp",
    "game/server/point_template.h",
    "game/server/point_template.cpp",
    "game/server/sceneentity.h",
    "game/server/sceneentity.cpp",
)


class NonPortalVScriptPatchTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary_directory.name)
        for relative_path in SOURCE_FILES:
            target = self.root / relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(UPSTREAM / relative_path, target)
        patch_point_template_portal_apis.transform(self.root)
        patch_non_portal_vscript.transform(self.root)

    def tearDown(self) -> None:
        self.temporary_directory.cleanup()

    def test_base_entity_vscript_symbols_are_portal_guarded(self) -> None:
        header = (self.root / "game/server/baseentity.h").read_text(encoding="utf-8")
        source = (self.root / "game/server/baseentity.cpp").read_text(encoding="utf-8")
        self.assertIn("#ifdef PORTAL2\npublic:\n    HSCRIPT m_hScriptInstance;", header)
        self.assertIn("#ifdef PORTAL2\n// --- VScript Global VM & Description ---", source)
        self.assertIn("#endif // PORTAL2", source)

    def test_point_template_keeps_regular_spawn_path_without_script_scope(self) -> None:
        source = (self.root / "game/server/point_template.cpp").read_text(encoding="utf-8")
        self.assertIn("#ifdef PORTAL2\n\t\tif ( ScriptPreInstanceSpawn", source)
        self.assertIn("#else\n\t\tpSpawnList[i].m_pEntity = pEntity;", source)
        self.assertIn("#ifdef PORTAL2\n\tScriptPostSpawn", source)
        self.assertIn("#ifdef PORTAL2\nvoid ScriptInstallPreSpawnHook()", source)
        self.assertIn("GetEntityName().ToCStr()", source)

    def test_scene_script_factory_and_conversion_are_portal_guarded(self) -> None:
        source = (self.root / "game/server/sceneentity.cpp").read_text(encoding="utf-8")
        header = (self.root / "game/server/sceneentity.h").read_text(encoding="utf-8")
        self.assertIn("#ifdef PORTAL2\ninline HSCRIPT ToHScript", source)
        self.assertIn("#ifdef PORTAL2\nHSCRIPT ScriptCreateSceneEntity", source)
        self.assertIn("#ifdef PORTAL2\nHSCRIPT ScriptCreateSceneEntity", header)


if __name__ == "__main__":
    unittest.main()
