#!/usr/bin/env python3
"""Checks the wiring of the Simulator runtime gates in the renderer workflow.

The ``simulator-runtime`` job of ``.github/workflows/ios-milestone1b-renderer.yml``
needs Xcode, an iOS Simulator and about 40 minutes of a macOS runner, so it cannot
run here. What can be checked is that the job stays consistent with the scripts it
calls: both jobs apply the same patch sequence, the audits run before the
transformations that change the files they read, the Simulator build uses the
Simulator ANGLE asset and the retargeted scripts, both starts of the engine receive
the bundle ``package-ipa.sh`` creates, the lifecycle start gets the gameinfo.txt the
engine opens, and each gate reads exactly the files its start collected.

The workflow is read as text: the checks pin commands and their order, not the
structure of every block, so reformatting the YAML does not break them.
"""

from __future__ import annotations

import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import check_simulator_runtime
import patch_ios_fatal_error_markers
import patch_ios_unattended
# Only the runner: a TestCase imported here would be collected a second time.
from test_simulator_runtime_script import BashRunner

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORKFLOW = ROOT / ".github/workflows/ios-milestone1b-renderer.yml"
LIFECYCLE = HERE / "simulator_runtime.sh"

PINNED_UPSTREAM = "efda7d36c57215bcb0f1e676341e77c448b91a90"
DEFAULT_UPSTREAM = ROOT / "research/upstream/source-engine-ios-render-build"
UPSTREAM = Path(os.environ.get("CSSOURCE_UPSTREAM", DEFAULT_UPSTREAM)).resolve()
REQUIRE_UPSTREAM = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM") == "1"
PACKAGE = "scripts/ios/package-ipa.sh"

DEVICE_JOB = "renderer-build"
SIMULATOR_JOB = "simulator-runtime"
FETCH_STEP = "Fetch exact upstream and thirdparty sources"
BUILD_STEP = "Build pinned Source AppSystems and renderer for the iOS Simulator"
INSPECT_STEP = "Inspect the Simulator build"
# The Simulator job starts the engine twice: without game content, and with the
# gameinfo.txt of the lifecycle profile. Each start fills its own evidence directory and
# is judged by its own gate.
CONTENT_FREE_STEP = "Start the engine in an iOS Simulator without game content and collect the evidence"
CONTENT_FREE_GATE_STEP = "Evaluate the content-free Simulator runtime gate"
LIFECYCLE_STEP = "Start the engine in an iOS Simulator with the lifecycle gameinfo.txt and collect the evidence"
LIFECYCLE_GATE_STEP = "Evaluate the lifecycle Simulator runtime gate"
UPLOAD_STEP = "Upload Simulator build logs and runtime evidence"
EVIDENCE_DIRECTORIES = {
    CONTENT_FREE_STEP: "build/phase3/sim/runtime",
    LIFECYCLE_STEP: "build/phase3/sim/runtime-lifecycle",
}
GATE_REPORTS = {
    CONTENT_FREE_GATE_STEP: "simulator-runtime-gate",
    LIFECYCLE_GATE_STEP: "simulator-lifecycle-gate",
}
GAMEINFO_FIXTURE = "ci/phase3-ios/fixtures/hl2/gameinfo.txt"
LIFECYCLE_AUTOSTART_ARGS = "-gl_dump_strings -nomessagebox -nominidumps -profile"
LIFECYCLE_WAIT_SECONDS = "360"

# The patch sequence every build of the pinned tree goes through, in order.
COMMON = (
    "ci/tier1-ios/apply_ios_patches.py",
    "ci/phase3-ios/apply_phase3_patches.py",
    "ci/phase3-ios/patch_waf_missing_vscript.py",
    "ci/phase3-ios/patch_vscript_guard.py",
    "ci/phase3-ios/generate_spawn_helper_header.py",
    "ci/phase3-ios/patch_devshot_local_player.py",
    "ci/phase3-ios/patch_point_template_portal_apis.py",
    "ci/phase3-ios/patch_non_portal_vscript.py",
    "ci/phase3-ios/patch_waf_continue_on_error.py",
)
# They read the device form of appframework/sdlmgr.cpp, build-deps.sh and package-ipa.sh.
AUDITS = ("ci/phase3-ios/audit_renderer_backend.py", "ci/phase3-ios/audit_togles_surface.py")
# The transformations both iOS builds get after the audits.
BUNDLE_LOAD = "ci/phase3-ios/patch_ios_angle_bundle_load.py"
SKIP_REEXEC = "ci/phase3-ios/patch_ios_skip_reexec.py"
# Both rewrite launcher_main/main.cpp, in blocks that do not overlap.
EXIT_AFTER_LAUNCHER = "ci/phase3-ios/patch_ios_exit_after_launcher.py"
# engine/sys_dll.cpp and launcher/launcher.cpp: the text of Sys_Error(), Sys_Exit() and
# Error() reaches boot_diag.log before _exit(). No other patch of the sequence names
# either file; audit_renderer_backend.py reads the device form of launcher/launcher.cpp,
# which is one of the reasons every patch comes after the audits.
FATAL_MARKERS = "ci/phase3-ios/patch_ios_fatal_error_markers.py"
# The transformations only the Simulator build gets.
UNATTENDED = "ci/phase3-ios/patch_ios_unattended.py"
RETARGET = "ci/phase3-ios/patch_ios_simulator.py"
# Evidence files named by the lifecycle script, by the gate input that reads them.
GATE_FILES = {
    "build_version": "build-version.txt",
    "boot_diag": "boot_diag.log",
    "console": "console.txt",
    "system_log": "system-log.txt",
    "engine_log": "engine.log",
    "crash_reports": "crash-reports.txt",
    "host_system_log": "host-system-log.txt",
    "signature_probe": "signature-probe.txt",
    "run_record": "run.txt",
    "timestamped_log": "timestamped.log",
}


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


def block_after(lines: list[str], key: str) -> list[str]:
    """Lines of the block introduced by the line whose stripped text is ``key``.

    The block ends at the first line that is not empty and not indented deeper than
    the introducing line, so a step ends where the next step or the next job key
    begins.
    """
    for index, line in enumerate(lines):
        if line.strip() != key:
            continue
        indent = len(line) - len(line.lstrip(" "))
        body: list[str] = []
        for following in lines[index + 1 :]:
            if following.strip() and len(following) - len(following.lstrip(" ")) <= indent:
                break
            body.append(following)
        return body
    raise AssertionError(f"{key!r} is not in the workflow")


def job(text: str, name: str) -> str:
    return "\n".join(block_after(text.split("\n"), f"{name}:"))


def step(job_text: str, name: str) -> str:
    return "\n".join(block_after(job_text.split("\n"), f"- name: {name}"))


def step_names(job_text: str) -> list[str]:
    return re.findall(r"(?m)^      - name: (.+)$", job_text)


def scripts(step_text: str) -> list[str]:
    """Project scripts a step runs with python3 or bash, in order.

    A script of the upstream tree is named through "$upstream/"; the capture removes
    that prefix so the name compares with the tree layout.
    """
    return re.findall(
        r"(?m)\b(?:python3|bash) (?:\"(?:\$upstream/|build/source-engine-ios-render-build/)?)?"
        r"((?:ci|scripts)/[A-Za-z0-9_./-]+\.(?:py|sh))",
        step_text,
    )


class SimulatorRuntimeWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.workflow = WORKFLOW.read_text(encoding="utf-8")
        cls.lines = cls.workflow.split("\n")
        cls.device = job(cls.workflow, DEVICE_JOB)
        cls.simulator = job(cls.workflow, SIMULATOR_JOB)
        cls.lifecycle = LIFECYCLE.read_text(encoding="utf-8")

    def test_both_jobs_run_the_same_patch_sequence(self) -> None:
        device = scripts(step(self.device, FETCH_STEP))
        simulator = scripts(step(self.simulator, FETCH_STEP))
        both = [*COMMON, *AUDITS, BUNDLE_LOAD, SKIP_REEXEC, EXIT_AFTER_LAUNCHER, FATAL_MARKERS]
        self.assertEqual(device, both)
        self.assertEqual(simulator, [*both, UNATTENDED, RETARGET])
        # Every script of the sequence exists in the project tree.
        for path in simulator:
            with self.subTest(script=path):
                self.assertTrue((ROOT / path).is_file(), path)
        # The Simulator-only transformations never reach the device build, and the
        # retarget is not applied to the tree the device job packages.
        self.assertNotIn(RETARGET, self.device)
        self.assertNotIn(UNATTENDED, self.device)

    def test_the_files_of_the_fatal_markers_are_named_by_no_other_patch(self) -> None:
        # patch_ios_fatal_error_markers.py anchors on single lines of engine/sys_dll.cpp
        # and launcher/launcher.cpp. Another patch that edited either file could break
        # those anchors or see them already rewritten; the audits only read, and they run
        # before every patch of the sequence.
        sequence = [*COMMON, *AUDITS, BUNDLE_LOAD, SKIP_REEXEC, EXIT_AFTER_LAUNCHER, FATAL_MARKERS, UNATTENDED, RETARGET]
        self.assertLess(max(sequence.index(audit) for audit in AUDITS), sequence.index(FATAL_MARKERS))
        named = set()
        for path in sequence:
            source = (ROOT / path).read_text(encoding="utf-8")
            if re.search(r'"(?:engine/sys_dll\.cpp|launcher/launcher\.cpp)"', source):
                named.add(path)
        self.assertEqual(named - set(AUDITS), {FATAL_MARKERS})
        # The anchor files themselves are what the patch opens.
        self.assertEqual(
            {patch_ios_fatal_error_markers.SYS_DLL, patch_ios_fatal_error_markers.LAUNCHER},
            {"engine/sys_dll.cpp", "launcher/launcher.cpp"},
        )

    def test_both_jobs_check_out_the_same_pinned_sources(self) -> None:
        for name in (DEVICE_JOB, SIMULATOR_JOB):
            with self.subTest(job=name):
                fetch = step(job(self.workflow, name), FETCH_STEP)
                self.assertIn(f"origin {PINNED_UPSTREAM}\n", fetch)
                self.assertIn(f'test "$(git -C "$upstream" rev-parse HEAD)" = {PINNED_UPSTREAM}\n', fetch)
                for submodule, commit in (
                    ("thirdparty", "c5b901ecef515ea068fa8b8a19ca5cd5353905cb"),
                    ("ivp", "47533475e01cbff05fbc3bbe8b4edc485f292cea"),
                    ("lib", "86a66ee92d9fda0a09f54a435e850faa7ab5d0fa"),
                ):
                    self.assertIn(f'test "$(git -C "$upstream/{submodule}" rev-parse HEAD)" = {commit}\n', fetch)
                self.assertIn("git -C \"$upstream\" submodule update --init --depth 1\n", fetch)
                toolchain = step(job(self.workflow, name), "Capture Apple toolchain")
                self.assertIn("xcodebuild -version\n", toolchain)
                self.assertIn("xcrun --sdk iphonesimulator --show-sdk-version\n", toolchain)

    def test_simulator_job_runs_only_on_request_after_the_device_build(self) -> None:
        self.assertRegex(self.simulator, r"(?m)^    needs: renderer-build$")
        self.assertRegex(self.simulator, r"(?m)^    if: github\.event_name == 'workflow_dispatch' && inputs\.simulator$")
        # No always(): a failed device build skips the Simulator run.
        self.assertNotIn("always()", self.simulator.split("steps:")[0])
        self.assertRegex(self.simulator, r"(?m)^    runs-on: macos-15$")
        timeout = int(re.search(r"(?m)^    timeout-minutes: (\d+)$", self.simulator).group(1))
        self.assertGreaterEqual(timeout, 120)
        # The opt-in switch itself, and the shared macOS group that keeps the heavy
        # jobs of the project one after another.
        inputs = "\n".join(block_after(block_after(self.lines, "workflow_dispatch:"), "inputs:"))
        simulator_input = "\n".join(block_after(inputs.split("\n"), "simulator:"))
        self.assertRegex(simulator_input, r"(?m)^\s+type: boolean$")
        self.assertRegex(simulator_input, r"(?m)^\s+default: false$")
        game = "\n".join(block_after(inputs.split("\n"), "game:"))
        for option in ("hl2", "cstrike"):
            self.assertRegex(game, rf"(?m)^\s+- {option}$")
        self.assertRegex(self.workflow, r"(?m)^  group: ios-macos-build$")
        self.assertRegex(self.workflow, r"(?m)^  cancel-in-progress: false$")
        # A push still runs the device build only.
        push = "\n".join(block_after(self.lines, "push:"))
        self.assertNotIn("simulator", push)

    def test_simulator_build_uses_the_simulator_angle_asset_and_the_retargeted_scripts(self) -> None:
        names = step_names(self.simulator)
        order = [names.index(name) for name in (FETCH_STEP, "Verify ANGLE release assets for device and Simulator", BUILD_STEP)]
        self.assertEqual(order, sorted(order))
        verify = step(self.simulator, "Verify ANGLE release assets for device and Simulator")
        self.assertIn("python3 ci/phase3-ios/verify_angle_assets.py build/phase3/angle \\\n", verify)
        # verify_angle_assets.py extracts each verified archive to <output>/<sdk>.
        source = (HERE / "verify_angle_assets.py").read_text(encoding="utf-8")
        self.assertIn("extracted = output / sdk\n", source)
        self.assertIn('"iphonesimulator"', source)
        build = step(self.simulator, BUILD_STEP)
        self.assertIn("angle=build/phase3/angle/iphonesimulator\n", build)
        for fragment in (
            'cp -R "$angle/include/." "$upstream/thirdparty/angle/include/"\n',
            'cp -R "$angle/libEGL.framework" "$upstream/Frameworks/"\n',
            'cp -R "$angle/libGLESv2.framework" "$upstream/Frameworks/"\n',
        ):
            self.assertIn(fragment, build)
        # The same two scripts as the device build, retargeted by patch_ios_simulator.py.
        self.assertEqual(scripts(build), ["scripts/ios/build-deps.sh", "scripts/ios/package-ipa.sh"])
        self.assertNotIn("build_sdl_matrix.sh", self.simulator)
        # The Simulator job has its own logs and never writes into the device evidence.
        self.assertNotIn("build/phase3/logs/", self.simulator)
        self.assertNotIn("build/phase3/reports/", self.simulator)

    def test_lifecycle_receives_the_bundle_the_package_script_creates(self) -> None:
        require_upstream()
        package = pinned("show", f"HEAD:{PACKAGE}").decode()
        self.assertIn('BUNDLE_NAME="${BUNDLE_NAME:-SourceEngine}"\n', package)
        self.assertIn('BUNDLE_ID="${BUNDLE_ID:-com.v0idx9.sourceengine.$GAME}"\n', package)
        self.assertIn('PAYLOAD_DIR="$ROOT_DIR/Payload"\nAPP_DIR="$PAYLOAD_DIR/$BUNDLE_NAME.app"\n', package)
        # The job passes package-ipa.sh's default identifier and the bundle path that
        # follows from them to the lifecycle script.
        self.assertIn(
            'BUNDLE_ID: com.v0idx9.sourceengine.${{ github.event.inputs.game || \'hl2\' }}\n',
            self.simulator,
        )
        self.assertIn("GAME: ${{ github.event.inputs.game || 'hl2' }}\n", self.simulator)
        self.assertIn("upstream=build/source-engine-ios-render-build\n", step(self.simulator, FETCH_STEP))
        # ... to both starts of the lifecycle script, each into its own evidence directory.
        for name, directory in EVIDENCE_DIRECTORIES.items():
            with self.subTest(step=name):
                self.assertIn(
                    "bash ci/phase3-ios/simulator_runtime.sh \\\n"
                    f"            {directory} \\\n"
                    "            build/source-engine-ios-render-build/Payload/SourceEngine.app \\\n"
                    '            "$BUNDLE_ID"\n',
                    step(self.simulator, name),
                )

    def test_lifecycle_start_gets_the_fixture_and_the_profile_arguments(self) -> None:
        lifecycle = step(self.simulator, LIFECYCLE_STEP)
        content_free = step(self.simulator, CONTENT_FREE_STEP)
        self.assertTrue((ROOT / GAMEINFO_FIXTURE).is_file(), GAMEINFO_FIXTURE)
        # Given to the lifecycle script as the environment of the step, relative to the
        # checkout; the content-free start asks for none of it and keeps the defaults.
        self.assertIn(f"          GAMEINFO_FILE: {GAMEINFO_FIXTURE}\n", lifecycle)
        self.assertIn(f'          AUTOSTART_ARGS: "{LIFECYCLE_AUTOSTART_ARGS}"\n', lifecycle)
        self.assertIn(f'          WAIT_SECONDS: "{LIFECYCLE_WAIT_SECONDS}"\n', lifecycle)
        for setting in ("GAMEINFO_FILE", "AUTOSTART_ARGS", "WAIT_SECONDS"):
            with self.subTest(setting=setting):
                self.assertNotIn(setting, content_free)
        # -nomessagebox and -nominidumps: a fatal Sys_Error() neither waits behind a
        # message box nor ends in the SIGTRAP of the minidump branch, so the process ends
        # in _exit() on its own. -profile starts COM_TimestampedLog(): timestamped.log
        # of the working directory.
        self.assertEqual(LIFECYCLE_AUTOSTART_ARGS.split(), ["-gl_dump_strings", "-nomessagebox", "-nominidumps", "-profile"])
        # The lifecycle start answers the next question whatever the content-free gate
        # said: only a cancelled job stops it. The first start follows a successful build.
        self.assertRegex(lifecycle, r"(?m)^        if: \$\{\{ !cancelled\(\) \}\}$")
        self.assertNotRegex(content_free, r"(?m)^        if:")
        names = step_names(self.simulator)
        order = [names.index(name) for name in (CONTENT_FREE_STEP, CONTENT_FREE_GATE_STEP, LIFECYCLE_STEP, LIFECYCLE_GATE_STEP, UPLOAD_STEP)]
        self.assertEqual(order, sorted(order))

    def test_fixture_is_the_file_the_engine_opens(self) -> None:
        require_upstream()
        fixture = (ROOT / GAMEINFO_FIXTURE).read_bytes()
        self.assertNotIn(b"\r", fixture)
        self.assertTrue(fixture.endswith(b"\n"))
        # An original file of the project: no Steam AppID and no path into game content.
        text = fixture.decode("utf-8")
        self.assertNotIn("SteamAppId", text)
        self.assertNotIn("ToolsAppId", text)
        # LoadGameInfoFile() (public/filesystem_init.cpp) reads the file with KeyValues
        # and wants a "FileSystem" block with a "SearchPaths" block inside.
        filesystem_init = pinned("show", "HEAD:public/filesystem_init.cpp").decode()
        self.assertIn('pFileSystemInfo = pMainFile->FindKey( "FileSystem" );\n', filesystem_init)
        self.assertIn('pSearchPaths = pFileSystemInfo->FindKey( "SearchPaths" );\n', filesystem_init)
        self.assertIn('\tFileSystem\n\t{\n\t\tSearchPaths\n\t\t{\n', text)
        # The one search path is the directory of the file itself: |gameinfo_path|. is
        # resolved against the directory gameinfo.txt was found in.
        self.assertIn("\t\t\tGame\t|gameinfo_path|.\n", text)
        self.assertEqual(text.count("|gameinfo_path|"), 1)
        self.assertIn('\t#define GAMEINFOPATH_TOKEN\t\t"|gameinfo_path|"\n', filesystem_init)
        self.assertIn("\t\tif ( Q_stristr( pLocation, GAMEINFOPATH_TOKEN ) == pLocation )\n", filesystem_init)
        self.assertIn("pszBaseDir = initInfo.m_pDirectoryName;\n", filesystem_init)
        # ... and it is the line behind which COM_InitFilesystem() prints the marker of
        # the gameinfo stage of the gate.
        self.assertIn('\tMsg("filesystem BaseDir: %s\\n", baseDir);\n', filesystem_init)
        common = pinned("show", "HEAD:engine/common.cpp").decode()
        self.assertIn("\tFileSystem_LoadSearchPaths( initInfo );\n", common)

    def test_engine_opens_hl2_gameinfo_of_the_working_directory(self) -> None:
        # Why the fixture goes to Documents/hl2/gameinfo.txt and nowhere else.
        require_upstream()
        launcher = pinned("show", "HEAD:launcher/launcher.cpp").decode()
        launchdiag = pinned("show", "HEAD:launcher_main/ios/Launchdiag.m").decode()
        # The mod directory is the -game parameter or the default, hl2; the gate passes
        # no -game, whatever game the job builds.
        self.assertIn('#define DEFAULT_HL2_GAMEDIR\t"hl2"\n', launcher)
        self.assertIn('\t\treturn CommandLine()->ParmValue( "-game", DEFAULT_HL2_GAMEDIR );\n', launcher)
        self.assertNotIn("-game", LIFECYCLE_AUTOSTART_ARGS)
        # LauncherMain() cannot change the working directory: on a POSIX build
        # GetExecutableName() has no form, so GetBaseDirectory() stays empty.
        self.assertIn("bool GetExecutableName( char *out, int outSize )\n{\n#ifdef WIN32\n", launcher)
        self.assertIn("#else\n\treturn false;\n#endif\n}\n", launcher)
        self.assertIn("\t_chdir( GetBaseDirectory() );\n", launcher)
        # The working directory is Documents: IOS_LaunchDialog() changes to it, and the
        # unattended start, the only one the gate makes, does the same in its own block.
        # The block is what patch_launchdiag() makes of the pinned file: the chdir is
        # followed by a return, and both come before the alert of the dialog path.
        self.assertIn("\t[[NSFileManager defaultManager] changeCurrentDirectoryPath:workingDir];\n", launchdiag)
        with tempfile.TemporaryDirectory() as scratch:
            source = Path(scratch) / patch_ios_unattended.LAUNCHDIAG
            source.parent.mkdir(parents=True)
            source.write_bytes(pinned("show", f"HEAD:{patch_ios_unattended.LAUNCHDIAG}"))
            self.assertTrue(patch_ios_unattended.patch_launchdiag(source))
            patched = source.read_text(encoding="utf-8")
            self.assertFalse(patch_ios_unattended.patch_launchdiag(source))
        chdir = patched.index("\t\t[[NSFileManager defaultManager] changeCurrentDirectoryPath:autoWorkingDir];\n")
        self.assertIn("IOS_GetDocsDir()", patched[patched.index("const char *autoStartArgs = getenv(\"IOS_AUTOSTART_ARGS\");") : chdir])
        returned = patched.index("\t\treturn;\n", chdir)
        alert = patched.index(patch_ios_unattended.ALERT_ANCHOR.decode(), chdir)
        self.assertLess(chdir, returned)
        self.assertLess(returned, alert)
        # LocateGameInfoFile() looks for the file by that name in the mod directory,
        # relative to the working directory, and reads it from there.
        filesystem_init = pinned("show", "HEAD:public/filesystem_init.cpp").decode()
        self.assertIn("\t\tbool bExists = DoesFileExistIn( fsInfo.m_pDirectoryName, GAMEINFO_FILENAME );\n", filesystem_init)
        self.assertIn('#define GAMEINFO_FILENAME\t\t\t"gameinfo.txt"\n', filesystem_init)
        self.assertIn('\tQ_strncpy( gameinfoFilename, pDirectoryName, sizeof( gameinfoFilename ) );\n\tQ_AppendSlash( gameinfoFilename, sizeof( gameinfoFilename ) );\n\tQ_strncat( gameinfoFilename, GAMEINFO_FILENAME, sizeof( gameinfoFilename ), COPY_ALL_CHARACTERS );\n', filesystem_init)
        self.assertIn('\tpMainFile = ReadKeyValuesFile( gameinfoFilename );\n', filesystem_init)
        self.assertIn('\tFILE *fp = fopen( pFilename, "rb" );\n', filesystem_init)
        # ... and the lifecycle script puts the fixture exactly there, before the start.
        self.assertIn('cp "$GAMEINFO_FILE" "$documents/hl2/gameinfo.txt"', self.lifecycle)
        self.assertIn('rm -f "$documents/hl2/gameinfo.txt"\n', self.lifecycle)
        before, after = self.lifecycle.split('SIMCTL_CHILD_IOS_AUTOSTART_ARGS="$AUTOSTART_ARGS" xcrun simctl launch --console', 1)
        self.assertIn('cp "$GAMEINFO_FILE" "$documents/hl2/gameinfo.txt"', before)
        self.assertNotIn('cp "$GAMEINFO_FILE"', after)

    def test_profile_argument_makes_the_engine_write_timestamped_log(self) -> None:
        # -profile is the only argument of the lifecycle start that adds evidence:
        # COM_TimestampedLog() then appends to timestamped.log of the working directory.
        require_upstream()
        dbg = pinned("show", "HEAD:tier0/dbg.cpp").decode()
        self.assertIn('s_bShouldLog = ( IsX360() || CommandLine()->CheckParm( "-profile" ) ) ? true : false;\n', dbg)
        self.assertIn('\t\t\tFILE* fp = fopen( "timestamped.log", "at+" );\n', dbg)
        self.assertIn("-profile", LIFECYCLE_AUTOSTART_ARGS)
        # The three logs are copied from Documents by one loop over their names, so the
        # file -profile adds is collected with the other two and removed before a start.
        loop = "for name in boot_diag.log engine.log timestamped.log; do\n"
        self.assertEqual(self.lifecycle.count(loop), 1)
        body = self.lifecycle.split(loop, 1)[1].split("\ndone\n", 1)[0]
        self.assertIn('[ -f "$documents/$name" ]', body)
        self.assertIn('cp "$documents/$name" "$EVIDENCE/$name"', body)
        self.assertIn('rm -f "$documents/boot_diag.log" "$documents/engine.log" "$documents/timestamped.log"\n', self.lifecycle)
        self.assertLess(self.lifecycle.index('rm -f "$documents/boot_diag.log"'), self.lifecycle.index("xcrun simctl launch --console"))

    def test_each_gate_reads_the_files_its_start_collects(self) -> None:
        self.assertEqual(
            set(GATE_FILES), set(check_simulator_runtime.REQUIRED_INPUTS + check_simulator_runtime.OPTIONAL_INPUTS)
        )
        self.assertEqual(
            tuple(name for name in GATE_FILES if name in check_simulator_runtime.REQUIRED_INPUTS),
            check_simulator_runtime.REQUIRED_INPUTS,
        )
        names = step_names(self.simulator)
        for start, gate_step, profile in (
            (CONTENT_FREE_STEP, CONTENT_FREE_GATE_STEP, check_simulator_runtime.CONTENT_FREE),
            (LIFECYCLE_STEP, LIFECYCLE_GATE_STEP, check_simulator_runtime.LIFECYCLE),
        ):
            gate = step(self.simulator, gate_step)
            # The directory of the evidence follows from the start the gate reads.
            directory = EVIDENCE_DIRECTORIES[start].split("/sim/", 1)[1]
            # The gate runs whatever the start did; exit 2 covers missing evidence.
            self.assertRegex(gate, r"(?m)^        if: \$\{\{ always\(\) \}\}$")
            self.assertNotIn("always()", step(self.simulator, start))
            self.assertLess(names.index(start), names.index(gate_step))
            self.assertLess(names.index(gate_step), names.index(UPLOAD_STEP))
            self.assertEqual(scripts(gate), ["ci/phase3-ios/check_simulator_runtime.py"])
            self.assertIn(f"--profile {profile} \\\n", gate)
            self.assertIn(f'runtime="$sim/{directory}"\n', gate)
            # ... and the lifecycle script names that very file. The content-free start
            # is made without -profile and writes no timestamped.log, so its gate does
            # not name that one.
            for name, file in GATE_FILES.items():
                if name == "timestamped_log" and start == CONTENT_FREE_STEP:
                    continue
                with self.subTest(gate=gate_step, input=name):
                    # argparse accepts the gate inputs as --build-version and so on.
                    self.assertIn(f'--{name.replace("_", "-")} "$runtime/{file}"', gate)
                    self.assertIn(file, self.lifecycle)
            self.assertIn(f'--output "$sim/reports/{GATE_REPORTS[gate_step]}.json"', gate)
            self.assertIn(f'| tee "$sim/logs/{GATE_REPORTS[gate_step]}.txt"', gate)
            self.assertIn("set -o pipefail\n", gate)
        self.assertNotIn("--timestamped-log", step(self.simulator, CONTENT_FREE_GATE_STEP))
        self.assertNotIn("--profile content-free", step(self.simulator, LIFECYCLE_GATE_STEP))
        upload = step(self.simulator, UPLOAD_STEP)
        self.assertIn("        if: ${{ always() && github.event.repository.private }}\n", upload)
        self.assertIn("          name: ios-milestone1b-simulator-${{ github.sha }}\n", upload)
        self.assertIn("          path: build/phase3/sim\n", upload)
        public = step(self.simulator, "Upload public Simulator diagnostics")
        self.assertIn("        if: ${{ always() && !github.event.repository.private }}\n", public)
        paths = public.split("          path: |\n", 1)[1].split("          if-no-files-found:", 1)[0]
        self.assertEqual([line.strip() for line in paths.splitlines()], [
            "build/phase3/sim/**/*.log", "build/phase3/sim/**/*.txt", "build/phase3/sim/**/*.json",
            "!build/phase3/sim/**/*.app/**", "!build/phase3/sim/**/source/**",
        ])

    def test_device_build_reports_the_game_it_built(self) -> None:
        inspect = step(self.device, "Inspect built engine and dependency artifacts")
        self.assertRegex(inspect, r"(?m)^\s+GAME: \$\{\{ github\.event\.inputs\.game \|\| 'hl2' \}\}$")
        self.assertIn('echo "game=${GAME:-unknown}"\n', inspect)
        build = step(self.device, "Build pinned Source AppSystems and renderer for iPhoneOS")
        self.assertRegex(build, r"(?m)^\s+GAME: \$\{\{ github\.event\.inputs\.game \|\| 'hl2' \}\}$")

    def test_lifecycle_script_stays_within_bash_3(self) -> None:
        self.assertNotIn(b"\r", LIFECYCLE.read_bytes())
        self.assertTrue(self.lifecycle.startswith("#!/usr/bin/env bash\n"))
        self.assertTrue(self.lifecycle.endswith("exit 0\n"))
        # Constructs bash 3.2 (the /bin/bash of macOS) does not have.
        for construct in ("declare -A", "mapfile", "readarray", "|&", ";;&", ";;|", "coproc"):
            self.assertNotIn(construct, self.lifecycle, construct)
        self.assertNotRegex(self.lifecycle, r"\$\{[A-Za-z_]+(,,|\^\^|@)")
        # The environment variable of the unattended start and the console capture.
        self.assertIn('SIMCTL_CHILD_IOS_AUTOSTART_ARGS="$AUTOSTART_ARGS" xcrun simctl launch --console "$udid" "$BUNDLE_ID"', self.lifecycle)
        self.assertEqual(self.lifecycle.count('IOS_AUTOSTART_ARGS="$AUTOSTART_ARGS"'), 1)
        self.assertIn("AUTOSTART_ARGS=\"${AUTOSTART_ARGS:--gl_dump_strings}\"\n", self.lifecycle)
        self.assertIn("--predicate 'process == \"hl2_launcher\"'", self.lifecycle)
        self.assertIn("trap shutdown_simulator EXIT\n", self.lifecycle)
        self.assertIn("trap - EXIT\n", self.lifecycle)

    def test_lifecycle_looks_up_the_data_container_again_after_the_run(self) -> None:
        # boot_diag.log is the boot stage of the gate, and iOS can create the data
        # container, or its Documents directory, only when the application first starts. A
        # lookup made right after the install alone would leave that file uncopied when the
        # process did get that far.
        lookup = 'xcrun simctl get_app_container "$udid" "$BUNDLE_ID" data'
        before, after = self.lifecycle.split('record "wait ended after', 1)
        self.assertIn(lookup, before)
        self.assertEqual(self.lifecycle.count(lookup), 2)
        self.assertIn('if [ -z "$documents" ]; then\n', after)
        self.assertIn('documents="$container/Documents"\n', after)
        copies = after.split("for name in boot_diag.log engine.log timestamped.log; do", 1)[1]
        self.assertIn('[ -n "$documents" ] && [ -f "$documents/$name" ]', copies)

    def test_lifecycle_collects_the_signature_evidence_of_a_kill_at_exec(self) -> None:
        # Run 50319061312: the host kernel ended hl2_launcher at its exec, before dyld ran.
        # The device log (system-log.txt) is taken inside the Simulator and for that process
        # only, so it holds nothing of it. The lifecycle script therefore also collects the
        # signature of the installed executable, a probe of the three ad-hoc signature forms
        # and the log of the host kernel and amfid: after the evidence of the run, before the
        # Simulator is shut down, and never in the way of the exit status 0 of the script.
        lifecycle = self.lifecycle
        crash_reports = lifecycle.index('record "crash reports: ')
        signature = lifecycle.index('codesign -dvvv --verbose=4 "$installed/hl2_launcher"')
        entitlements = lifecycle.index('codesign -d --entitlements - "$installed/hl2_launcher"')
        probe = lifecycle.index("signature_probe() {")
        probe_call = lifecycle.index("signature_probe || record ")
        host = lifecycle.index('/usr/bin/log show --start "$started_at" --info --style compact --predicate "$host_predicate"')
        shutdown = lifecycle.rindex('xcrun simctl shutdown "$udid"')
        self.assertLess(crash_reports, signature)
        self.assertLess(signature, entitlements)
        self.assertLess(entitlements, probe)
        self.assertLess(probe, probe_call)
        self.assertLess(probe_call, host)
        self.assertLess(host, shutdown)
        self.assertTrue(lifecycle.endswith("exit 0\n"))
        for name in ("installed-signature.txt", "signature-probe.txt", "signature-probe-crash-reports.txt", "host-system-log.txt"):
            with self.subTest(file=name):
                self.assertIn(f'$EVIDENCE/{name}', lifecycle)
                self.assertIn(name, lifecycle.split("\nsignature_probe() {", 1)[0])
        # The engine is started exactly once; the count is part of run.txt.
        self.assertEqual(lifecycle.count('xcrun simctl launch --console "$udid" "$BUNDLE_ID"'), 1)
        self.assertIn('record "launch attempts=1"\n', lifecycle)
        self.assertLess(lifecycle.index('record "launch attempts=1"'), probe)
        # The host log is the unified log of the host from the start of the application on:
        # the kernel and amfid, read without sudo first and as root when that holds no
        # kernel line.
        self.assertIn("host_predicate='process == \"kernel\" OR process == \"amfid\"'\n", lifecycle)
        self.assertIn("if ! grep -q -i 'kernel' \"$EVIDENCE/host-system-log.txt\"; then\n", lifecycle)
        self.assertIn('sudo -n /usr/bin/log show --start "$started_at" --info --style compact --predicate "$host_predicate"', lifecycle)
        launch = lifecycle.index('SIMCTL_CHILD_IOS_AUTOSTART_ARGS="$AUTOSTART_ARGS" xcrun simctl launch --console')
        self.assertIn("started_at=\"$(date '+%Y-%m-%d %H:%M:%S')\"\nrecord \"launch_started=$started_at\"\ntouch \"$EVIDENCE/.start\"\n", lifecycle)
        self.assertLess(lifecycle.index("started_at=\"$(date"), launch)
        # Taken once, before the start; read by the record line and both log show calls.
        self.assertEqual(lifecycle.count("started_at="), 1)
        self.assertEqual(lifecycle.count("$started_at"), 3)
        # The probe takes the three forms the main executable can take ...
        self.assertIn("for variant in linker adhoc adhoc-entitlements; do\n", lifecycle)
        self.assertIn('id="$BUNDLE_ID.probe.$variant"\n', lifecycle)
        self.assertIn("xcrun --sdk iphonesimulator clang -target arm64-apple-ios15.0-simulator", lifecycle)
        self.assertIn('codesign --force --sign - --timestamp=none "$bundle/SignatureProbe" 2>&1 \\\n', lifecycle)
        self.assertIn('codesign --force --sign - --timestamp=none --entitlements "$work/get-task-allow.plist" "$bundle/SignatureProbe" 2>&1 \\\n', lifecycle)
        self.assertEqual(lifecycle.count('codesign --force --sign - --timestamp=none --entitlements "$work/get-task-allow.plist" "$bundle'), 2)
        self.assertEqual(lifecycle.count('codesign --force --sign - --timestamp=none "$bundle" 2>&1'), 1)
        self.assertEqual(lifecycle.count('--entitlements "$work/get-task-allow.plist"'), 2)
        # ... is built and started in its own bundle identifier, removed afterwards ...
        self.assertIn('xcrun simctl uninstall "$udid" "$id" >/dev/null 2>&1 || true\n', lifecycle)
        self.assertIn('xcrun simctl launch --console "$udid" "$id"', lifecycle)
        # ... waits for a bounded time ...
        self.assertIn("while kill -0 \"$pid\" 2>/dev/null && [ $((SECONDS - started)) -lt 120 ]; do\n", lifecycle)
        # ... and reports one line per form in the vocabulary the gate parses.
        self.assertIn('echo "probe_variant=$variant probe_signature=$flags probe_exit=$status probe_stopped_after_120s=$timed_out probe_main_ran=$ran probe_crash=$termination"', lifecycle)
        self.assertIn('probe_error=compile', lifecycle)
        self.assertIn('probe_error=codesign', lifecycle)
        self.assertIn('probe_error=install', lifecycle)
        # Under ``set -euo pipefail`` a failed step of the probe must still reach its
        # probe_error= line: every command of the probe that can fail is guarded.
        for guarded in (
            '-o "$bundle/SignatureProbe" "$work/main.c" 2>&1 || echo "clang exit status $?"',
            "} >> \"$console\" && signed=0 || signed=1\n",
            'codesign -dvvv "$bundle/SignatureProbe" 2>&1 || echo "codesign -dvvv exit status $?"\n',
            'codesign -d --entitlements - "$bundle/SignatureProbe" 2>&1 || echo "codesign -d --entitlements exit status $?"\n',
            'xcrun simctl install "$udid" "$bundle" >> "$console" 2>&1; then\n',
            "wait \"$pid\" 2>/dev/null || status=$?\n",
            'head -n 60 "$report" || echo "head exit status $?"',
            "signature_probe || record ",
        ):
            # assertTrue keeps a failure from printing the whole script.
            with self.subTest(guarded=guarded.strip()):
                self.assertTrue(guarded in lifecycle, guarded)
        self.assertIn("\treturn 0\n}\n", lifecycle)
        # The crash reports of the probe are kept apart from the ones of the engine.
        self.assertIn("-name 'SignatureProbe*'", lifecycle)
        self.assertIn('} >> "$EVIDENCE/signature-probe-crash-reports.txt"', lifecycle)
        # The signature of the installed executable is dumped after the run, from the
        # installed bundle, with its entitlements.
        self.assertIn('codesign -dvvv --verbose=4 "$installed/hl2_launcher" 2>&1 || echo "codesign -dvvv exit status $?"\n', lifecycle)
        self.assertIn('codesign -d --entitlements - "$installed/hl2_launcher" 2>&1 || echo "codesign -d --entitlements exit status $?"\n', lifecycle)

    def test_workflow_is_valid_yaml(self) -> None:
        # The text checks above do not need PyYAML; GitHub does. A colon inside an
        # unquoted scalar ("name: ... (dispatch: x)") is a parse error there.
        try:
            import yaml
        except ImportError:  # pragma: no cover - PyYAML is a local-only tool here
            self.skipTest("PyYAML is not installed")
        document = yaml.safe_load(self.workflow)
        on = document.get(True, document.get("on"))
        dispatch = on["workflow_dispatch"]
        self.assertEqual(dispatch["inputs"]["simulator"]["type"], "boolean")
        self.assertIs(dispatch["inputs"]["simulator"]["default"], False)
        self.assertEqual(dispatch["inputs"]["game"]["default"], "hl2")
        jobs = document["jobs"]
        self.assertEqual(list(jobs), [DEVICE_JOB, "cstrike-d3d9metal", SIMULATOR_JOB])
        simulator = jobs[SIMULATOR_JOB]
        self.assertEqual(simulator["needs"], DEVICE_JOB)
        self.assertEqual(simulator["if"], "github.event_name == 'workflow_dispatch' && inputs.simulator")
        self.assertEqual(simulator["runs-on"], "macos-15")
        self.assertEqual(simulator["env"]["GAME"], "${{ github.event.inputs.game || 'hl2' }}")
        self.assertEqual(simulator["env"]["BUNDLE_ID"], "com.v0idx9.sourceengine.${{ github.event.inputs.game || 'hl2' }}")
        self.assertEqual(step_names(self.simulator), [step["name"] for step in simulator["steps"]])
        # Every run script of the job is a bash block; the YAML keeps its lines verbatim.
        for name in (
            CONTENT_FREE_STEP,
            CONTENT_FREE_GATE_STEP,
            LIFECYCLE_STEP,
            LIFECYCLE_GATE_STEP,
            BUILD_STEP,
        ):
            parsed = next(step for step in simulator["steps"] if step["name"] == name)["run"]
            with self.subTest(step=name):
                self.assertEqual(scripts(parsed), scripts(step(self.simulator, name)))
                self.assertTrue(parsed.startswith("set -"), parsed[:40])
        by_name = {step["name"]: step for step in simulator["steps"]}
        for gate_step in (CONTENT_FREE_GATE_STEP, LIFECYCLE_GATE_STEP):
            with self.subTest(step=gate_step):
                self.assertEqual(by_name[gate_step]["if"], "${{ always() }}")
        lifecycle = by_name[LIFECYCLE_STEP]
        self.assertEqual(lifecycle["if"], "${{ !cancelled() }}")
        # The step environment reaches the script as strings.
        self.assertEqual(
            lifecycle["env"],
            {
                "AUTOSTART_ARGS": LIFECYCLE_AUTOSTART_ARGS,
                "WAIT_SECONDS": LIFECYCLE_WAIT_SECONDS,
                "GAMEINFO_FILE": GAMEINFO_FIXTURE,
            },
        )
        self.assertNotIn("if", by_name[CONTENT_FREE_STEP])
        self.assertNotIn("env", by_name[CONTENT_FREE_STEP])
        # Both starts run after the Simulator build, each gate right after its start.
        order = [step["name"] for step in simulator["steps"]]
        self.assertEqual(
            [order.index(name) for name in (BUILD_STEP, CONTENT_FREE_STEP, CONTENT_FREE_GATE_STEP, LIFECYCLE_STEP, LIFECYCLE_GATE_STEP, UPLOAD_STEP)],
            sorted(order.index(name) for name in (BUILD_STEP, CONTENT_FREE_STEP, CONTENT_FREE_GATE_STEP, LIFECYCLE_STEP, LIFECYCLE_GATE_STEP, UPLOAD_STEP)),
        )

    def test_lifecycle_script_parses_in_bash(self) -> None:
        # Native bash, or the bash of WSL given the path the way the behavioural test
        # does it (test_simulator_runtime_script.py).
        runner = BashRunner.discover()
        if runner is None:
            self.skipTest("bash is not available (on Windows: the WSL distribution)")
        result = subprocess.run(
            [*runner.command, "-n", runner.path(LIFECYCLE)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
