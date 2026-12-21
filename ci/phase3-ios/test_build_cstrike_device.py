"""Host gates of the private device build; no Apple compiler is invoked."""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "build_cstrike_device.sh"
WORKFLOW = HERE.parents[1] / ".github/workflows/ios-milestone1b-renderer.yml"


class DeviceWrapperTests(unittest.TestCase):
    def setUp(self) -> None:
        if os.name == "nt":
            git_bash = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe"
            self.bash = str(git_bash) if git_bash.is_file() else None
        else:
            self.bash = shutil.which("bash")
        if self.bash is None:
            self.skipTest("Bash is required for wrapper tests")
        temp = tempfile.TemporaryDirectory(prefix="cstrike-device-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        self.sdk = self.root / "sdk"
        self.sdk.mkdir()
        self.out = self.root / "new-run"
        self.calls = self.root / "xcrun.txt"

    def stub(self, name: str, script: str) -> None:
        path = self.bin / name
        path.write_bytes(b"#!/bin/bash\n" + script.encode("utf-8") + b"\n")
        path.chmod(0o755)

    def invoke(self, *args: str) -> subprocess.CompletedProcess[str]:
        env = {
            **os.environ,
            "CSSOURCE_BUILD_VERSION": "2.0.1",
            "MOCK_SDK": self.sdk.as_posix(),
            "MOCK_CALLS": self.calls.as_posix(),
        }
        return subprocess.run(
            [self.bash, "-c", 'export PATH="$(cd -- "$1" && pwd -P):$PATH"; shift; exec bash "$@"',
             "test", self.bin.as_posix(), SCRIPT.as_posix(), *args],
            cwd=self.root, env=env, capture_output=True, text=True, encoding="utf-8", timeout=30,
        )

    def invoke_build(self) -> subprocess.CompletedProcess[str]:
        return self.invoke("missing-engine", "missing-mtld3d", self.out.as_posix())

    def stub_developer_tools(self) -> None:
        self.stub("uname", "echo Darwin")
        self.stub("xcrun", '''
case "$*" in
  '--sdk iphoneos --show-sdk-path') (cd -- "$MOCK_SDK" && pwd -P) ;;
  '--sdk iphoneos --show-sdk-version') echo 18.5 ;;
  '--sdk iphoneos --find clang') echo /mock/clang ;;
  *) exit 99 ;;
esac
''')
        self.stub("rustc", "echo 'rustc 1.99.0 (mock)'")
        self.stub("rustup", "echo aarch64-apple-ios")
        for tool in ("python3", "cmake", "make", "cargo", "xcodebuild", "codesign", "ditto", "shasum"):
            self.stub(tool, "exit 99")

    def test_help_and_bad_arguments_do_not_need_apple_tools(self) -> None:
        self.stub("uname", "exit 99")
        result = self.invoke("--help")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("<engine-clone> <mtld3d-clone> <new-run-dir>", result.stdout)
        self.assertEqual(self.invoke("engine-only").returncode, 2)
        self.assertEqual(self.invoke("", "mtld3d", "out").returncode, 2)
        self.assertFalse(self.out.exists())

    def test_non_mac_host_never_calls_xcrun(self) -> None:
        self.stub("uname", "echo Linux")
        self.stub("xcrun", 'echo called > "$MOCK_CALLS"; exit 99')
        result = self.invoke_build()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("requires macOS", result.stderr)
        self.assertFalse(self.calls.exists())
        self.assertFalse(self.out.exists())

    def test_missing_iphoneos_sdk_fails_without_creating_run(self) -> None:
        self.stub("uname", "echo Darwin")
        self.stub("xcrun", 'echo "$*" >> "$MOCK_CALLS"; exit 99')
        result = self.invoke_build()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("iPhoneOS SDK unavailable", result.stderr)
        self.assertEqual(self.calls.read_text().splitlines(), ["--sdk iphoneos --show-sdk-path"])
        self.assertFalse(self.out.exists())

    def test_unsupported_sdk_fails_before_compiler_or_inputs(self) -> None:
        self.stub("uname", "echo Darwin")
        self.stub("xcrun", '''
echo "$*" >> "$MOCK_CALLS"
case "$*" in
  '--sdk iphoneos --show-sdk-path') (cd -- "$MOCK_SDK" && pwd -P) ;;
  '--sdk iphoneos --show-sdk-version') echo 15.5 ;;
  *) exit 99 ;;
esac
''')
        result = self.invoke_build()
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("SDK 15.5 is older than 16.0", result.stderr)
        self.assertEqual(self.calls.read_text().splitlines(), [
            "--sdk iphoneos --show-sdk-path", "--sdk iphoneos --show-sdk-version",
        ])
        self.assertFalse(self.out.exists())

    def test_wrong_commit_fails_before_creating_run(self) -> None:
        self.stub_developer_tools()
        checkout = self.root / "checkout"
        checkout.mkdir()
        self.stub("git", '''
if [[ "$*" == 'rev-parse --local-env-vars' ]]; then exit 0; fi
case "$3 $4 $5" in
  'rev-parse --show-toplevel ') printf '%s\\n' "$2" ;;
  'rev-parse --verify HEAD') echo wrong-commit ;;
  *) exit 99 ;;
esac
''')
        result = self.invoke(checkout.as_posix(), checkout.as_posix(), self.out.as_posix())
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("at wrong-commit; expected efda7d36c57215bcb0f1e676341e77c448b91a90", result.stderr)
        self.assertFalse(self.out.exists())

    def test_bundle_version_and_filename_distinguish_builds_and_reruns(self) -> None:
        script = SCRIPT.read_text(encoding="utf-8")
        start = script.index("export CSSOURCE_RELEASE_VERSION=")
        end = script.index("\nrust_version=", start)
        version_block = script[start:end]
        cases = (
            ({"GITHUB_RUN_NUMBER": "99", "GITHUB_RUN_ATTEMPT": "1"}, "2.99.1"),
            ({"GITHUB_RUN_NUMBER": "99", "GITHUB_RUN_ATTEMPT": "2"}, "2.99.2"),
            ({"GITHUB_RUN_NUMBER": "100", "GITHUB_RUN_ATTEMPT": "1"}, "3.0.1"),
            ({"CSSOURCE_BUILD_VERSION": "100.1.1"}, "100.1.1"),
            ({"CSSOURCE_BUILD_VERSION": "1.0.0"}, None),
            ({"GITHUB_RUN_NUMBER": "99", "GITHUB_RUN_ATTEMPT": "0"}, None),
            ({}, None),
        )
        base_env = {key: value for key, value in os.environ.items()
                    if key not in {"CSSOURCE_BUILD_VERSION", "GITHUB_RUN_NUMBER", "GITHUB_RUN_ATTEMPT"}}
        for variables, version in cases:
            with self.subTest(variables=variables):
                run = subprocess.run(
                    [self.bash, "-c", 'set -eu\nfail() { exit 1; }\n' + version_block
                     + '\nprintf "%s\\n" "$CSSOURCE_BUILD_VERSION" "$ipa"'],
                    env={**base_env, **variables}, capture_output=True, text=True, timeout=15,
                )
                if version is None:
                    self.assertEqual(run.returncode, 1, run.stderr)
                else:
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertEqual(run.stdout.splitlines(), [version, f"CSSource-iOS-cstrike-1.1-build-{version}.ipa"])

    def test_device_workflow_patch_order_matches_wrapper(self) -> None:
        workflow = WORKFLOW.read_text(encoding="utf-8").split("  simulator-build:", 1)[0]
        step = workflow.split("- name: Fetch exact upstream and thirdparty sources", 1)[1].split("- name:", 1)[0]
        expected = re.findall(r'python3 ci/[^\s]+/([^/\s]+\.py) "\$upstream"', step)
        wrapper = SCRIPT.read_text(encoding="utf-8")
        actual = re.findall(r'python3 "\$here/(?:\.\./tier1-ios/)?([^/\s]+\.py)" "\$upstream"', wrapper)
        self.assertIn("audit_renderer_backend.py", expected)
        self.assertEqual(actual, expected + ["patch_d3d9metal_profile.py", "patch_ios_default_game.py",
                                             "patch_ios_mobile_input.py", "patch_ios_performance.py"])

    def test_d3d9metal_runner_keeps_public_diagnostics_separate_from_the_ipa(self) -> None:
        import yaml

        workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        job = workflow["jobs"]["cstrike-d3d9metal"]
        self.assertEqual(job["runs-on"], "macos-15")
        self.assertIn("!inputs.simulator", job["if"])
        self.assertTrue(any("build_cstrike_device.sh" in step.get("run", "") for step in job["steps"]))
        diagnostics, binary, encrypted = [step for step in job["steps"] if "upload-artifact@" in step.get("uses", "")]
        paths = diagnostics["with"]["path"].splitlines()
        self.assertTrue(paths and all(path.endswith(".txt") for path in paths))
        self.assertEqual(binary["if"], "${{ success() && inputs.upload_device_ipa && github.event.repository.private }}")
        self.assertTrue(binary["with"]["path"].endswith("/CSSource-iOS-cstrike-*-build-*.ipa"))
        self.assertEqual(binary["with"]["if-no-files-found"], "error")
        self.assertEqual(encrypted["if"], "${{ success() && inputs.ipa_recipient != '' }}")
        self.assertTrue(encrypted["with"]["path"].endswith("/CSSource-iOS-cstrike-*-build-*.ipa.cms"))
        self.assertEqual(encrypted["with"]["retention-days"], 1)
        seal = next(step for step in job["steps"] if step["name"] == "Encrypt the test IPA for delivery")
        self.assertEqual(seal["if"], encrypted["if"])
        self.assertIn('cms -encrypt -binary -aes-256-gcm', seal["run"])


if __name__ == "__main__":
    unittest.main()
