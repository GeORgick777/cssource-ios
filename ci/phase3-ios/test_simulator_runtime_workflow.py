#!/usr/bin/env python3
"""Checks the wiring of the Simulator runtime gate in the renderer workflow.

The ``simulator-runtime`` job of ``.github/workflows/ios-milestone1b-renderer.yml``
needs Xcode, an iOS Simulator and about 30 minutes of a macOS runner, so it cannot
run here. What can be checked is that the job stays consistent with the scripts it
calls: both jobs apply the same patch sequence, the audits run before the
transformations that change the files they read, the Simulator build uses the
Simulator ANGLE asset and the retargeted scripts, the lifecycle script receives the
bundle ``package-ipa.sh`` creates, and the gate reads exactly the files the
lifecycle script collects.

The workflow is read as text: the checks pin commands and their order, not the
structure of every block, so reformatting the YAML does not break them.
"""

from __future__ import annotations

import os
import platform
import re
import shutil
import subprocess
import unittest
from pathlib import Path

import check_simulator_runtime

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
LIFECYCLE_STEP = "Start the engine in an iOS Simulator and collect the evidence"
GATE_STEP = "Evaluate the Simulator runtime gate"
UPLOAD_STEP = "Upload Simulator build logs and runtime evidence"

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
BUNDLE_LOAD = "ci/phase3-ios/patch_ios_angle_bundle_load.py"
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
        self.assertEqual(device, [*COMMON, *AUDITS, BUNDLE_LOAD])
        self.assertEqual(simulator, [*COMMON, *AUDITS, BUNDLE_LOAD, UNATTENDED, RETARGET])
        # Every script of the sequence exists in the project tree.
        for path in simulator:
            with self.subTest(script=path):
                self.assertTrue((ROOT / path).is_file(), path)
        # The Simulator-only transformations never reach the device build, and the
        # retarget is not applied to the tree the device job packages.
        self.assertNotIn(RETARGET, self.device)
        self.assertNotIn(UNATTENDED, self.device)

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
        self.assertIn(
            "bash ci/phase3-ios/simulator_runtime.sh \\\n"
            "            build/phase3/sim/runtime \\\n"
            "            build/source-engine-ios-render-build/Payload/SourceEngine.app \\\n"
            '            "$BUNDLE_ID"\n',
            step(self.simulator, LIFECYCLE_STEP),
        )

    def test_gate_reads_the_files_the_lifecycle_collects(self) -> None:
        gate = step(self.simulator, GATE_STEP)
        lifecycle = step(self.simulator, LIFECYCLE_STEP)
        # The gate runs whatever the lifecycle step did; exit 2 covers missing evidence.
        self.assertRegex(gate, r"(?m)^        if: \$\{\{ always\(\) \}\}$")
        self.assertNotIn("always()", lifecycle)
        names = step_names(self.simulator)
        self.assertLess(names.index(LIFECYCLE_STEP), names.index(GATE_STEP))
        self.assertLess(names.index(GATE_STEP), names.index(UPLOAD_STEP))
        self.assertEqual(
            set(GATE_FILES), set(check_simulator_runtime.REQUIRED_INPUTS + check_simulator_runtime.OPTIONAL_INPUTS)
        )
        self.assertEqual(
            tuple(name for name in GATE_FILES if name in check_simulator_runtime.REQUIRED_INPUTS),
            check_simulator_runtime.REQUIRED_INPUTS,
        )
        self.assertEqual(
            scripts(gate),
            ["ci/phase3-ios/check_simulator_runtime.py"],
        )
        for name, file in GATE_FILES.items():
            with self.subTest(input=name):
                # argparse accepts the gate inputs as --build-version and so on.
                self.assertIn(f'--{name.replace("_", "-")} "$runtime/{file}"', gate)
                # ... and the lifecycle script names that very file.
                self.assertIn(file, self.lifecycle)
        self.assertIn('--output "$sim/reports/simulator-runtime-gate.json"', gate)
        self.assertIn('runtime="$sim/runtime"\n', gate)
        self.assertIn("set -o pipefail\n", gate)
        upload = step(self.simulator, UPLOAD_STEP)
        self.assertRegex(upload, r"(?m)^        if: \$\{\{ always\(\) \}\}$")
        self.assertIn("          name: ios-milestone1b-simulator-${{ github.sha }}\n", upload)
        self.assertIn("          path: build/phase3/sim\n", upload)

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
        self.assertEqual(list(jobs), [DEVICE_JOB, SIMULATOR_JOB])
        simulator = jobs[SIMULATOR_JOB]
        self.assertEqual(simulator["needs"], DEVICE_JOB)
        self.assertEqual(simulator["if"], "github.event_name == 'workflow_dispatch' && inputs.simulator")
        self.assertEqual(simulator["runs-on"], "macos-15")
        self.assertEqual(simulator["env"]["GAME"], "${{ github.event.inputs.game || 'hl2' }}")
        self.assertEqual(simulator["env"]["BUNDLE_ID"], "com.v0idx9.sourceengine.${{ github.event.inputs.game || 'hl2' }}")
        self.assertEqual(step_names(self.simulator), [step["name"] for step in simulator["steps"]])
        # Every run script of the job is a bash block; the YAML keeps its lines verbatim.
        for name, text in (
            (LIFECYCLE_STEP, step(self.simulator, LIFECYCLE_STEP)),
            (GATE_STEP, step(self.simulator, GATE_STEP)),
            (BUILD_STEP, step(self.simulator, BUILD_STEP)),
        ):
            parsed = next(step for step in simulator["steps"] if step["name"] == name)["run"]
            with self.subTest(step=name):
                self.assertEqual(scripts(parsed), scripts(text))
                self.assertTrue(parsed.startswith("set -"), parsed[:40])
        gate = next(step for step in simulator["steps"] if step["name"] == GATE_STEP)
        self.assertEqual(gate["if"], "${{ always() }}")

    def test_lifecycle_script_parses_in_bash(self) -> None:
        if platform.system() == "Windows":
            self.skipTest("bash of WSL cannot be given a Windows path; checked separately with wsl bash -n")
        bash = shutil.which("bash")
        if bash is None:
            self.skipTest("bash is not available")
        result = subprocess.run([bash, "-n", str(LIFECYCLE)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
