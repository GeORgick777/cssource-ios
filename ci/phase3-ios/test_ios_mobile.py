import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from patch_ios_mobile_input import apply as apply_input
from patch_ios_performance import apply as apply_performance


UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", "research/upstream/source-engine-ios-render-build"))
INPUTS = (
    "public/inputsystem/InputEnums.h", "inputsystem/touch_sdl.cpp", "inputsystem/inputsystem.cpp",
    "inputsystem/inputsystem.h", "engine/sys_mainwind.cpp", "appframework/sdlmgr.cpp", "game/client/touch.cpp",
    "game/client/touch.h", "game/client/in_touch.cpp", "game/client/cdll_client_int.cpp",
    "engine/host.cpp", "engine/vgui_baseui_interface.cpp", "launcher_main/ios/Launchdiag.m",
)


class MobilePatchTest(unittest.TestCase):
    def test_both_patches_apply_to_the_pinned_tree_and_are_idempotent(self):
        pin = "efda7d36c57215bcb0f1e676341e77c448b91a90"
        with TemporaryDirectory() as temp:
            root = Path(temp)
            for name in INPUTS:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(subprocess.check_output(["git", "-C", str(UPSTREAM), "show", f"{pin}:{name}"]))
            sdl_view = Path("SDL-src/src/video/uikit/SDL_uikitview.m")
            path = root / "thirdparty" / sdl_view
            path.parent.mkdir(parents=True)
            path.write_bytes(subprocess.check_output([
                "git", "-C", str(UPSTREAM / "thirdparty"), "show",
                f"c5b901ecef515ea068fa8b8a19ca5cd5353905cb:{sdl_view.as_posix()}",
            ]))
            host = root / "materialsystem/shaderapidx9/d3d9metal/host.cpp"
            host.parent.mkdir(parents=True)
            host.write_bytes((Path(__file__).with_name("d3d9metal") / "host.cpp").read_bytes())
            apply_input(root)
            apply_performance(root)
            snapshot = {p: p.read_bytes() for p in root.rglob("*") if p.is_file()}
            apply_input(root)
            apply_performance(root)
            self.assertEqual(snapshot, {p: p.read_bytes() for p in root.rglob("*") if p.is_file()})
            self.assertIn(b"PollCSSourceTouch();", snapshot[root / "inputsystem/inputsystem.cpp"])
            self.assertIn(b"IE_CSSourceTouchReset", snapshot[root / "game/client/cdll_client_int.cpp"])
            self.assertIn(b"CSSourcePerfRender(_Host_RunFrame_Render);", snapshot[root / "engine/host.cpp"])
            self.assertIn(b"CSSourceLauncherArguments(args.text)", snapshot[root / "launcher_main/ios/Launchdiag.m"])
            self.assertIn(b"CSSourceUpdatePerformancePanels(panel)", snapshot[root / "engine/vgui_baseui_interface.cpp"])
            self.assertIn(b'"cssource_perf_dashboard"', snapshot[root / "game/client/cssource_touch_settings.inc"])
            self.assertIn(b"CSSourcePerformanceThermalState", snapshot[root / "thirdparty" / sdl_view.parent / "cssource_performance_apple.inc"])
