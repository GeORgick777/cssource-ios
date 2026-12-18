#!/usr/bin/env python3
"""Regression tests for the Simulator retarget of the pinned iOS build scripts.

The tests export the four files ``patch_ios_simulator.py`` edits, plus the wscript
and ``scripts/waifulib/xcompile.py`` that decide what the new waf flag means, from
the pinned upstream commit, apply the transformation to temporary copies and check
that every replacement hit exactly the number of occurrences it expects, that
nothing else changed, and that a second run leaves the tree alone. The retargeted
scripts themselves run only in the ``simulator-runtime`` job of the renderer
workflow; nothing here executes clang, cmake, waf or vtool.
"""

from __future__ import annotations

import os
import plistlib
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import check_simulator_runtime
import patch_ios_simulator
import patch_waf_continue_on_error
import verify_angle_assets

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = Path(__file__).resolve().parents[2] / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"

RETARGETS = patch_ios_simulator.RETARGETS
TOOLCHAIN = "scripts/ios/ios.toolchain.cmake"
BUILD_DEPS = "scripts/ios/build-deps.sh"
PACKAGE = "scripts/ios/package-ipa.sh"
INFO_PLIST = "launcher_main/ios/Info.plist"
XCOMPILE = "scripts/waifulib/xcompile.py"
WSCRIPT = "wscript"
FETCH_ANGLE = "scripts/ios/fetch-angle.sh"
DEVICE_SDK_QUERY = patch_ios_simulator.DEVICE_SDK_QUERY
SIMULATOR_SDK_QUERY = patch_ios_simulator.SIMULATOR_SDK_QUERY
DEVICE_TARGET = patch_ios_simulator.DEVICE_TARGET
SIMULATOR_TARGET = patch_ios_simulator.SIMULATOR_TARGET
DEVICE_PLATFORM = patch_ios_simulator.DEVICE_PLATFORM
SIMULATOR_PLATFORM = patch_ios_simulator.SIMULATOR_PLATFORM
WAF_DEVICE_FLAGS = patch_ios_simulator.WAF_DEVICE_FLAGS
WAF_SIMULATOR_FLAGS = patch_ios_simulator.WAF_SIMULATOR_FLAGS
ENTITLED_LAUNCHER = patch_ios_simulator.ENTITLED_LAUNCHER
PLAIN_LAUNCHER = patch_ios_simulator.PLAIN_LAUNCHER
ENTITLED_BUNDLE = patch_ios_simulator.ENTITLED_BUNDLE
PLAIN_BUNDLE = patch_ios_simulator.PLAIN_BUNDLE
# Case-sensitive spellings: Info.plist keeps the key ``LSRequiresIPhoneOS``.
DEVICE_MARKERS = (b"iphoneos", b"iPhoneOS", DEVICE_TARGET)

# ``vtool -show-build`` on the device bundle of run 50286426404 (reports/engine-mach-o.txt),
# reduced to the load command the gate reads.
DEVICE_BUILD_VERSION = "Load command 13\n      cmd LC_BUILD_VERSION\n  cmdsize 32\n platform IOS\n    minos 16.0\n      sdk 17.5\n"
# The same command for an ``aarch64-apple-ios-simulator`` build with the Xcode 16.4 SDK:
# ``vtool`` prints the platform name of LC_BUILD_VERSION platform 7 as ``IOSSIMULATOR``.
SIMULATOR_BUILD_VERSION = DEVICE_BUILD_VERSION.replace(" platform IOS\n", " platform IOSSIMULATOR\n").replace("minos 16.0", "minos 12.0").replace("sdk 17.5", "sdk 18.5")


def pinned(*arguments: str) -> bytes:
    return subprocess.run(
        ["git", "-C", str(UPSTREAM), *arguments],
        check=True,
        capture_output=True,
    ).stdout


def require_upstream() -> None:
    if not (UPSTREAM / ".git").exists():
        if REQUIRE_UPSTREAM:
            raise RuntimeError(f"pinned upstream checkout is required: {UPSTREAM}")
        raise unittest.SkipTest(f"pinned upstream checkout is not available: {UPSTREAM}")
    head = pinned("rev-parse", "HEAD").decode().strip()
    if head != PINNED_UPSTREAM:
        raise RuntimeError(f"upstream checkout is at {head}, expected {PINNED_UPSTREAM}")


def export(root: Path, relative: str) -> Path:
    """Write the pinned ``relative`` below ``root`` and return its path."""
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(pinned("show", f"HEAD:{relative}"))
    return target


def plist_values(data: bytes) -> dict:
    """Parse the keys and values of a plist, ignoring XML comments.

    The pinned ``launcher_main/ios/Info.plist`` has a ``--`` inside one comment, which strict
    XML rejects and Apple's plist reader accepts; the comment is compared as text instead.
    """
    return plistlib.loads(re.sub(rb"<!--.*?-->", b"", data, flags=re.DOTALL))


class SimulatorRetargetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        require_upstream()
        cls.directory = tempfile.TemporaryDirectory()
        cls.root = Path(cls.directory.name)
        cls.pristine = {relative: pinned("show", f"HEAD:{relative}") for relative in RETARGETS}
        for relative, data in cls.pristine.items():
            target = cls.root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        cls.changed = patch_ios_simulator.transform(cls.root)
        cls.patched = {relative: (cls.root / relative).read_bytes() for relative in RETARGETS}

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def expected(self, relative: str) -> bytes:
        data = self.pristine[relative]
        for original, replacement, _ in RETARGETS[relative]:
            data = data.replace(original, replacement)
        return data

    def test_every_listed_file_is_retargeted_once(self) -> None:
        self.assertEqual(tuple(RETARGETS), (TOOLCHAIN, BUILD_DEPS, PACKAGE, INFO_PLIST))
        self.assertEqual(self.changed, {relative: True for relative in RETARGETS})
        self.assertEqual(list(self.changed), list(RETARGETS))

    def test_each_replacement_hits_exactly_its_occurrences(self) -> None:
        for relative, replacements in RETARGETS.items():
            pristine, patched = self.pristine[relative], self.patched[relative]
            for original, replacement, count in replacements:
                with self.subTest(file=relative, original=original[:48]):
                    self.assertEqual(pristine.count(original), count)
                    self.assertEqual(pristine.count(replacement), 0)
                    self.assertEqual(patched.count(original), 0)
                    self.assertEqual(patched.count(replacement), count)

    def test_nothing_but_the_replacements_changed(self) -> None:
        for relative in RETARGETS:
            with self.subTest(file=relative):
                self.assertEqual(self.patched[relative], self.expected(relative))
                self.assertNotEqual(self.patched[relative], self.pristine[relative])

    def test_no_device_sdk_target_or_platform_is_left(self) -> None:
        for relative in RETARGETS:
            pristine, patched = self.pristine[relative], self.patched[relative]
            with self.subTest(file=relative):
                self.assertTrue(any(marker in pristine for marker in DEVICE_MARKERS))
                for marker in DEVICE_MARKERS:
                    self.assertNotIn(marker, patched)
                # The Simulator spellings stand where the device ones were.
                self.assertTrue(
                    SIMULATOR_SDK_QUERY in patched or SIMULATOR_TARGET in patched or SIMULATOR_PLATFORM in patched
                )

    def test_toolchain_points_cmake_at_the_simulator(self) -> None:
        toolchain = self.patched[TOOLCHAIN]
        self.assertIn(b"set(CMAKE_SYSTEM_NAME iOS)\n", toolchain)
        self.assertIn(b"set(CMAKE_OSX_SYSROOT iphonesimulator)\n", toolchain)
        self.assertIn(b'set(CMAKE_OSX_DEPLOYMENT_TARGET "12.0" CACHE STRING "")\n', toolchain)
        self.assertIn(b'set(CMAKE_C_FLAGS_INIT "' + SIMULATOR_TARGET + b'")\n', toolchain)
        self.assertIn(b'set(CMAKE_CXX_FLAGS_INIT "' + SIMULATOR_TARGET + b'")\n', toolchain)
        self.assertEqual(toolchain.count(b"-mios-simulator-version-min=12.0"), 2)
        # The static libs still land where wscript looks for them on every iOS build.
        self.assertIn(b"set(IOS TRUE)\nset(BUILD_SHARED_LIBS OFF CACHE BOOL \"\")\n", toolchain)
        # CMake 4.5.1 resolves the SDK name with ``xcrun -sdk <name> --show-sdk-path``
        # (Modules/Platform/Darwin-Initialize.cmake), accepts ``/iPhoneSimulator`` for
        # ``CMAKE_SYSTEM_NAME iOS`` (iOS-Initialize.cmake) and picks the matching deployment
        # flag ``-mios-simulator-version-min=`` itself (Apple-Clang.cmake), so the static
        # libraries are compiled with one platform and one deployment target.

    def test_dependency_script_uses_one_sdk_and_target_for_libraries_and_sdl(self) -> None:
        build = self.patched[BUILD_DEPS]
        self.assertIn(b'LIBDIR="$ROOT_DIR/lib/darwin/aarch64"\n', build)
        self.assertIn(b'TOOLCHAIN="$ROOT_DIR/scripts/ios/ios.toolchain.cmake"\n', build)
        self.assertGreater(build.count(b'-DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN"'), 1)
        self.assertEqual(
            build.count(b'-DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN"'),
            self.pristine[BUILD_DEPS].count(b'-DCMAKE_TOOLCHAIN_FILE="$TOOLCHAIN"'),
        )
        self.assertIn(b'SDKROOT="$(xcrun --sdk iphonesimulator --show-sdk-path)"\n', build)
        self.assertIn(
            b"\tclang -dynamiclib \\\n\t\t" + SIMULATOR_TARGET + b' -isysroot "$SDKROOT" \\\n\t\t-Wl,-force_load,"$SDL_STATIC_LIB" \\\n',
            build,
        )
        # Everything that is not a target stays: the frameworks SDL2 needs, its install name ...
        self.assertIn(
            b"\t\t-framework Foundation -framework UIKit -framework CoreGraphics \\\n"
            b"\t\t-framework QuartzCore -framework CoreAudio -framework AudioToolbox \\\n"
            b"\t\t-framework AVFoundation -framework CoreMotion -framework GameController \\\n"
            b"\t\t-framework CoreHaptics -framework OpenGLES -framework Metal \\\n"
            b"\t\t-framework CoreBluetooth -liconv \\\n"
            b'\t\t-install_name "@rpath/SDL2.framework/SDL2" \\\n',
            build,
        )
        # ... and the framework's own declared platform.
        self.assertIn(b"<key>CFBundleSupportedPlatforms</key><array><string>iPhoneSimulator</string></array>\n", build)
        self.assertNotIn(DEVICE_PLATFORM, build)
        self.assertIn(b"set -euo pipefail\n", build)

    def test_package_script_changes_only_the_sdk_query_the_waf_flags_and_the_signature(self) -> None:
        pristine, package = self.pristine[PACKAGE], self.patched[PACKAGE]
        self.assertIn(b'SDK_ROOT="$(xcrun --sdk iphonesimulator --show-sdk-path)"\n', package)
        self.assertIn(
            b'./waf configure -T "$BUILD_VARIANT" \\\n'
            b"\t--ios --simulator --togles --angle \\\n"
            b'\t--sdl2="$FRAMEWORKS_DIR/SDL2.framework" \\\n'
            b'\t--build-games="$GAME" \\\n'
            b'\t--prefix="$APP_DIR"\n',
            package,
        )
        # Reverting the replacements gives the original byte for byte.
        for original, replacement, count in RETARGETS[PACKAGE]:
            self.assertEqual(package.count(replacement), count)
            package = package.replace(replacement, original)
        self.assertEqual(package, pristine)
        for fragment in (
            b'set -euo pipefail\n',
            b'BUNDLE_ID="${BUNDLE_ID:-com.v0idx9.sourceengine.$GAME}"\n',
            b'for f in "$FRAMEWORKS_DIR/SDL2.framework/SDL2" "$FRAMEWORKS_DIR/libEGL.framework/libEGL" "$FRAMEWORKS_DIR/libGLESv2.framework/libGLESv2" "$ROOT_DIR/lib/darwin/aarch64/libz.a"; do\n',
            b'sudo cp -R "$FRAMEWORKS_DIR/libEGL.framework" "$SDK_FRAMEWORKS_DIR/"\n',
            b'cp -R "$FRAMEWORKS_DIR/SDL2.framework" "$APP_DIR/Frameworks/"\n',
            b'install_name_tool -id "@rpath/$fw.framework/$fw" "$fw_bin"\n',
            b'codesign --verify --deep --strict "$APP_DIR"\n',
            b'IPA_PATH="$ROOT_DIR/game-$BUNDLE_NAME-$GAME.ipa"\n',
        ):
            self.assertEqual(self.patched[PACKAGE].count(fragment), pristine.count(fragment), fragment)
            self.assertEqual(pristine.count(fragment), 1, fragment)

    def test_simulator_bundle_is_signed_without_entitlements(self) -> None:
        pristine, package = self.pristine[PACKAGE], self.patched[PACKAGE]
        # Run 50319061312: the host kernel killed this form of the signature at exec
        # (SIGKILL, Code Signature Invalid) before dyld ran.
        self.assertEqual(pristine.count(b'--entitlements "$ENTITLEMENTS"'), 2)
        self.assertIn(ENTITLED_LAUNCHER, pristine)
        self.assertIn(ENTITLED_BUNDLE, pristine)
        # The Simulator bundle takes the same two passes without the entitlements ...
        self.assertNotIn(b"--entitlements", package)
        self.assertIn(PLAIN_LAUNCHER, package)
        self.assertIn(PLAIN_BUNDLE, package)
        self.assertNotIn(ENTITLED_LAUNCHER, package)
        self.assertNotIn(ENTITLED_BUNDLE, package)
        self.assertLess(package.index(PLAIN_LAUNCHER), package.index(PLAIN_BUNDLE))
        self.assertLess(package.index(PLAIN_BUNDLE), package.index(b'codesign --verify --deep --strict "$APP_DIR"\n'))
        # ... and the entitlements are the device ones: get-task-allow and nothing else.
        entitlements = pinned("show", "HEAD:launcher_main/ios/entitlements-adhoc.plist")
        self.assertEqual(plistlib.loads(entitlements), {"get-task-allow": True})
        # The dylibs and the frameworks are signed exactly as before, in the same place.
        signing = b'codesign --force --sign - --timestamp=none "$dylib"\n'
        self.assertEqual(package.count(signing), pristine.count(signing))
        self.assertEqual(package.count(signing), 1)
        for framework in (b"SDL2.framework/SDL2", b"libEGL.framework/libEGL", b"libGLESv2.framework/libGLESv2"):
            line = b'codesign --force --sign - --timestamp=none "$APP_DIR/Frameworks/' + framework + b'"\n'
            self.assertEqual(package.count(line), pristine.count(line))
            self.assertEqual(package.count(line), 1)
        # The variable of the removed option stays; the script does not fail on it under set -u.
        self.assertIn(b'ENTITLEMENTS="$ROOT_DIR/launcher_main/ios/entitlements-adhoc.plist"\n', package)

    def test_info_plist_stays_valid_and_changes_only_the_platform(self) -> None:
        self.assertIn(b"we will crash when joining an online server\") -- voice chat needs it. -->\n", self.pristine[INFO_PLIST])
        self.assertEqual(self.pristine[INFO_PLIST].count(b"<!--"), 1)
        before = plist_values(self.pristine[INFO_PLIST])
        after = plist_values(self.patched[INFO_PLIST])
        self.assertEqual(before["CFBundleSupportedPlatforms"], ["iPhoneOS"])
        self.assertEqual(after["CFBundleSupportedPlatforms"], ["iPhoneSimulator"])
        self.assertEqual(after["CFBundleExecutable"], "hl2_launcher")
        self.assertEqual(after["MinimumOSVersion"], "12.0")
        self.assertEqual(after["CFBundleIdentifier"], "__BUNDLE_ID__")
        self.assertTrue(after["LSRequiresIPhoneOS"])
        self.assertEqual(after["UIDeviceFamily"], [1, 2])
        del before["CFBundleSupportedPlatforms"], after["CFBundleSupportedPlatforms"]
        self.assertEqual(after, before)
        self.assertIn(b"\t\t" + SIMULATOR_PLATFORM + b"\n", self.patched[INFO_PLIST])
        # LSRequiresIPhoneOS is a different word and is kept, like the comment around it.
        self.assertEqual(self.patched[INFO_PLIST].count(b"<key>LSRequiresIPhoneOS</key>"), 1)
        self.assertEqual(self.patched[INFO_PLIST].count(b"-->"), 1)

    def test_simulator_angle_asset_declares_the_platform_of_the_bundle(self) -> None:
        # The Simulator job takes the frameworks from the verified release asset, not from the
        # device download script, and the asset declares the platform written into Info.plist.
        asset, _, platform = verify_angle_assets.ASSETS["iphonesimulator"]
        self.assertEqual(asset, "angle-iphonesimulator-arm64.tar.gz")
        self.assertEqual(platform, "iPhoneSimulator")
        self.assertEqual(SIMULATOR_PLATFORM, f"<string>{platform}</string>".encode())
        self.assertNotEqual(verify_angle_assets.ASSETS["iphoneos"][2], platform)
        # fetch-angle.sh downloads the device archive only; it is not part of the retarget.
        self.assertNotIn(FETCH_ANGLE, RETARGETS)
        self.assertIn(b'ANGLE_ASSET="angle-iphoneos-arm64.tar.gz"', pinned("show", f"HEAD:{FETCH_ANGLE}"))

    def test_gate_expects_the_platform_of_the_retargeted_bundle(self) -> None:
        # check_simulator_runtime.py reads the LC_BUILD_VERSION platform of hl2_launcher. The
        # retarget makes clang record the Simulator there: ``-target aarch64-apple-ios-simulator``
        # is passed both by waf (xcompile.py) and by the toolchain file of the static libs.
        self.assertEqual(check_simulator_runtime.SIMULATOR_PLATFORM, "IOSSIMULATOR")
        self.assertIn(b"--target=aarch64-apple-ios-simulator", SIMULATOR_TARGET)
        simulator = check_simulator_runtime.evaluate(SIMULATOR_BUILD_VERSION, "", "", "", "", "")
        self.assertEqual(
            simulator["bundle"],
            {"platform": "IOSSIMULATOR", "minos": "12.0", "sdk": "18.5", "passed": True},
        )
        device = check_simulator_runtime.evaluate(DEVICE_BUILD_VERSION, "", "", "", "", "")
        self.assertEqual(device["bundle"]["platform"], "IOS")
        self.assertFalse(device["bundle"]["passed"])

    def test_retarget_composes_with_the_waf_keep_patch(self) -> None:
        # The Simulator job patches package-ipa.sh for --keep first and retargets it afterwards.
        with tempfile.TemporaryDirectory() as directory:
            target = export(Path(directory), PACKAGE)
            self.assertTrue(patch_waf_continue_on_error.transform(target))
            for original, replacement, count in RETARGETS[PACKAGE]:
                self.assertTrue(patch_ios_simulator.replace_exact(target, original, replacement, count))
            data = target.read_bytes()
            self.assertIn(b"\n./waf build --keep\n", data)
            self.assertIn(WAF_SIMULATOR_FLAGS, data)
            self.assertIn(SIMULATOR_SDK_QUERY, data)
            self.assertNotIn(DEVICE_SDK_QUERY, data)
            self.assertNotIn(WAF_DEVICE_FLAGS, data)
            self.assertFalse(patch_waf_continue_on_error.transform(target))
            self.assertEqual(target.read_bytes(), data)

    def test_pinned_waf_turns_the_flag_into_the_simulator_sdk_and_target(self) -> None:
        wscript = pinned("show", f"HEAD:{WSCRIPT}")
        xcompile = pinned("show", f"HEAD:{XCOMPILE}")
        # The option exists, defaults to off and is read together with --ios ...
        self.assertIn(
            b"\tgrp.add_option('--simulator', action = 'store_true', dest = 'IOSSIM', default = False,\n",
            wscript,
        )
        self.assertIn(
            b"\tgrp.add_option('--ios', action = 'store_true', dest = 'IOS', default = False,\n",
            wscript,
        )
        self.assertIn(
            b"\telif conf.options.IOS or conf.options.IOSSIM:\n"
            b"\t\tissim = True if conf.options.IOSSIM else False\n"
            b"\n"
            b"\t\tconf.ios = ios = iOS(conf, issim)\n",
            xcompile,
        )
        # ... and selects the Simulator SDK and the -simulator target suffix.
        self.assertIn(b"\tsdk = 'iphonesimulator' if issim else 'iphoneos'\n", xcompile)
        self.assertIn(b"\t\tself.sdkpath = ctx.cmd_and_log('xcrun --show-sdk-path --sdk %s' % sdk).strip()\n", xcompile)
        self.assertIn(
            b"\t\tself.target = '--target=aarch64-apple-ios'\n"
            b"\t\tif issim: self.target += '-simulator'\n",
            xcompile,
        )
        self.assertIn(
            b"\t\tconf.env.CFLAGS += ios.cflags()\n"
            b"\t\tconf.env.CXXFLAGS += ios.cflags()\n"
            b"\t\tconf.env.LINKFLAGS += ios.linkflags()\n"
            b"\t\tconf.env.IOS = 1\n",
            xcompile,
        )
        self.assertIn(
            b"\t\tcflags = [ '-isysroot' + self.sdkpath, self.target, '-mios-version-min=12.0' ]\n",
            xcompile,
        )
        self.assertIn(
            b"\t\tlinkflags = [ '-isysroot' + self.sdkpath, self.target, '-mios-version-min=12.0', '-liconv', "
            b"'-framework', 'CoreFoundation', '-L'+os.path.abspath('.')+'/lib/darwin/aarch64/' ]\n",
            xcompile,
        )
        # The package script passes --ios --simulator together, exactly as the option asks.
        self.assertIn(b"\t--ios --simulator --togles --angle \\\n", self.patched[PACKAGE])
        # xcompile.py is not retargeted: it already handles both SDKs, and has no other
        # device-only spelling left to replace.
        self.assertNotIn(XCOMPILE, RETARGETS)
        self.assertEqual(xcompile.count(b"iphoneos"), 1)
        self.assertNotIn(b"iPhoneOS", xcompile)
        # wscript defines the iOS framework set for --ios and --simulator alike.
        self.assertIn(b"\t\tconf.env.FRAMEWORK_SDL2 = \"SDL2\"\n", wscript)
        self.assertIn(b"\t\t\tconf.env.FRAMEWORK_OPENGLES = \"libEGL\"\n", wscript)

    def test_transformation_is_idempotent(self) -> None:
        self.assertEqual(patch_ios_simulator.transform(self.root), {relative: False for relative in RETARGETS})
        for relative in RETARGETS:
            self.assertEqual((self.root / relative).read_bytes(), self.patched[relative], relative)

    def test_changed_anchor_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative, replacements in RETARGETS.items():
                target = export(root, relative)
                for original, replacement, count in replacements:
                    message_original = rf"expected exactly {count} occurrence\(s\) of {re.escape(repr(original))} in "
                    message_replacement = rf"expected {count} occurrence\(s\) of {re.escape(repr(replacement))} in "

                    def refused(data: bytes, message: str) -> None:
                        """A file the script refuses must stay exactly as it was written."""
                        target.write_bytes(data)
                        with self.assertRaisesRegex(RuntimeError, message):
                            patch_ios_simulator.replace_exact(target, original, replacement, count)
                        self.assertEqual(target.read_bytes(), data)

                    with self.subTest(file=relative, original=original[:48]):
                        # The text to replace is gone and the replacement is not there in full.
                        refused(
                            self.pristine[relative].replace(original, b"changed\n" * original.count(b"\n")),
                            message_replacement,
                        )
                        if count > 1:
                            # The replacement is there, but not as often as the pinned text had the original.
                            refused(self.expected(relative).replace(replacement, b"", 1), message_replacement)
                        # Both spellings present at once: refuse instead of picking one.
                        refused(self.expected(relative) + original, message_original)
                        refused(self.pristine[relative].replace(original, original + replacement, 1), message_original)
                        # A missing file is reported, not a traceback.
                        target.unlink()
                        with self.assertRaisesRegex(RuntimeError, "cannot read"):
                            patch_ios_simulator.replace_exact(target, original, replacement, count)
                        self.assertFalse(target.exists())
                # Every refusal left the file untouched: the pristine text still retargets cleanly.
                export(root, relative)
                self.assertTrue(
                    all(
                        patch_ios_simulator.replace_exact(target, original, replacement, count)
                        for original, replacement, count in replacements
                    )
                )
                self.assertEqual(target.read_bytes(), self.patched[relative])

    def test_incomplete_tree_fails_and_the_next_run_finishes_it(self) -> None:
        # transform() rewrites file by file; when a later file is missing the earlier ones stay
        # retargeted, and the next run must only touch what is left.
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in RETARGETS:
                if relative != INFO_PLIST:
                    export(root, relative)
            with self.assertRaisesRegex(RuntimeError, "cannot read"):
                patch_ios_simulator.transform(root)
            for relative in RETARGETS:
                if relative != INFO_PLIST:
                    self.assertEqual((root / relative).read_bytes(), self.patched[relative], relative)
            export(root, INFO_PLIST)
            self.assertEqual(patch_ios_simulator.transform(root), {relative: relative == INFO_PLIST for relative in RETARGETS})
            for relative in RETARGETS:
                self.assertEqual((root / relative).read_bytes(), self.patched[relative], relative)

    def test_command_line_reports_every_file(self) -> None:
        script = str(Path(patch_ios_simulator.__file__))
        result = subprocess.run([sys.executable, script, str(self.root)], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [f"{relative}: already retargeted." for relative in RETARGETS])
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for relative in RETARGETS:
                export(root, relative)
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                result.stdout.splitlines(),
                [f"{relative}: retargeted at the Simulator SDK." for relative in RETARGETS],
            )
            for relative in RETARGETS:
                self.assertEqual((root / relative).read_bytes(), self.patched[relative], relative)
            # A file that differs from the pinned text makes the script exit non-zero with a message.
            (root / PACKAGE).write_bytes(self.pristine[PACKAGE].replace(DEVICE_SDK_QUERY, b"xcrun --sdk macosx --show-sdk-path"))
            result = subprocess.run([sys.executable, script, str(root)], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 1)
            self.assertIn("ERROR: expected 1 occurrence(s) of", result.stderr)
            self.assertIn(os.path.join(*PACKAGE.split("/")), result.stderr)
            self.assertNotIn("Traceback", result.stderr)
            # The files that were fine stay retargeted, the broken one is left alone.
            self.assertEqual(
                (root / PACKAGE).read_bytes(),
                self.pristine[PACKAGE].replace(DEVICE_SDK_QUERY, b"xcrun --sdk macosx --show-sdk-path"),
            )
            for relative in (TOOLCHAIN, BUILD_DEPS, INFO_PLIST):
                self.assertEqual((root / relative).read_bytes(), self.patched[relative], relative)
        for arguments in ([], [str(self.root), "extra"]):
            result = subprocess.run([sys.executable, script, *arguments], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 2)
            self.assertIn("usage:", result.stderr)

    def test_line_endings_and_size_follow_the_replacements(self) -> None:
        for relative, replacements in RETARGETS.items():
            pristine, patched = self.pristine[relative], self.patched[relative]
            with self.subTest(file=relative):
                self.assertNotIn(b"\r", pristine)
                self.assertNotIn(b"\r", patched)
                delta = sum((len(replacement) - len(original)) * count for original, replacement, count in replacements)
                # Longer for the SDK, the target and the waf flag; shorter for package-ipa.sh,
                # which loses the two "--entitlements" options.
                self.assertNotEqual(delta, 0)
                self.assertEqual(len(patched), len(pristine) + delta)
                self.assertEqual(pristine.count(b"\n"), patched.count(b"\n"))
                self.assertTrue(pristine.endswith(b"\n"))
                self.assertTrue(patched.endswith(b"\n"))


if __name__ == "__main__":
    unittest.main()
