#!/usr/bin/env python3
"""Wires the unit-test workflow to the tests it runs and to the macOS build queue.

``.github/workflows/ios-phase3-unit-tests.yml`` runs the tests of this directory
through ``run_unit_tests.py`` on every push that changes them or a file they read.
It is a Linux job without a concurrency group: it takes no macOS runner, and it is
never queued in the ``ios-macos-build`` group, where only one run may wait and a
newer waiting run takes the place of the older one.

The tests pass instead of skipping only when the workflow provides what they read:
the checkout of the pinned upstream with its ``thirdparty`` submodule, bash (the
behavioural tests run ``simulator_runtime.sh``) and PyYAML (the workflow tests
parse the workflows). PyYAML is a requirement of this module too: without it the
workflow cannot be validated, which is a failed check and not a skipped one.
"""

from __future__ import annotations

import fnmatch
import re
import unittest
from pathlib import Path

import audit_renderer_backend
# Only the two tuples: a TestCase imported here would be collected a second time.
from test_simulator_runtime_workflow import AUDITS, COMMON

try:
    import yaml
except ImportError:  # the class below turns this into an error, not a skip
    yaml = None

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORKFLOW = ROOT / ".github/workflows/ios-phase3-unit-tests.yml"
# The Linux job whose Python setup this workflow repeats.
AUDIT_WORKFLOW = ROOT / ".github/workflows/audit-validation.yml"
# The workflow whose patch sequence the tests read, and whose build uses the upstream.
RENDERER_WORKFLOW = ROOT / ".github/workflows/ios-milestone1b-renderer.yml"
RUNNER = HERE / "run_unit_tests.py"

JOB = "unit-tests"
CHECKOUT_STEP = "Check out project"
PYTHON_STEP = "Set up Python"
PYYAML_STEP = "Install the YAML parser the workflow tests read the workflows with"
FETCH_STEP = "Fetch the pinned upstream and thirdparty sources the tests read"
FETCH_METAL_STEP = "Fetch pinned mtld3d sources for patch tests"
TESTS_STEP = "Run the unit tests of ci/phase3-ios"
MOBILE_STEP = "Run mobile input and performance C++ tests"
METAL_COUNTER_STEP = "Run Metal telemetry counter tests"
STEPS = (CHECKOUT_STEP, PYTHON_STEP, PYYAML_STEP, FETCH_STEP, FETCH_METAL_STEP, TESTS_STEP, MOBILE_STEP, METAL_COUNTER_STEP)
# A push that changes the workflow or anything in the directory of the tests runs them.
OWN_PATHS = (".github/workflows/ios-phase3-unit-tests.yml", "ci/phase3-ios/**")
# The files the tests read outside their directory: the renderer workflow, whose text
# test_simulator_runtime_workflow.py pins, and the scripts of its patch sequence
# that live elsewhere.
RENDERER_WORKFLOW_PATH = ".github/workflows/ios-milestone1b-renderer.yml"
# The other files outside the directory: every path that a test joins to ROOT with a
# slash and a string literal. The list is read from the sources of the tests, so a test
# that starts reading a new file fails this one until the push paths of the workflow
# cover the file.
ROOT_PATH = re.compile(r"""\bROOT\s*/\s*["']([^"'\\]+)["']""")
TESTS_DIRECTORY = "ci/phase3-ios/"
# Where the tests look for the upstream clone on a developer's machine. It is not a
# file of the repository: the CI job passes its own place in CSSOURCE_UPSTREAM.
UPSTREAM_DEFAULT = "research/upstream/source-engine-ios-render-build"
UPSTREAM_URL = "https://github.com/IHateNumber3/source-engine-ios-render-build.git"
SETUP_PYTHON = re.compile(r"actions/setup-python@[0-9a-f]{40}")


def covered(path: str, patterns: list[str]) -> bool:
    """The path filters of a push: an exact name, or a pattern with ``*`` and ``**``."""
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def read_outside() -> list[str]:
    """The paths the tests open outside their directory: those joined to ROOT with a literal."""
    found: set[str] = set()
    for module in sorted(HERE.glob("test_*.py")):
        for path in ROOT_PATH.findall(module.read_text(encoding="utf-8")):
            if not path.startswith(TESTS_DIRECTORY):
                found.add(path)
    return sorted(found)


class UnitTestWorkflowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if yaml is None:
            raise AssertionError("PyYAML is not installed (python -m pip install pyyaml==6.0.3): the workflow cannot be validated without it")
        cls.text = WORKFLOW.read_text(encoding="utf-8")
        cls.document = yaml.safe_load(cls.text)
        cls.on = cls.document.get(True, cls.document.get("on"))
        cls.jobs = cls.document["jobs"]
        cls.steps = {step["name"]: step for step in cls.jobs[JOB]["steps"]}

    def test_the_workflow_is_valid_yaml_with_the_expected_triggers(self) -> None:
        self.assertEqual(sorted(str(key) for key in self.on), ["push", "workflow_dispatch"])
        self.assertIsNone(self.on["workflow_dispatch"])
        self.assertEqual(list(self.on["push"]), ["paths"])

    def test_the_file_has_unix_line_endings(self) -> None:
        self.assertNotIn("\r", self.text)

    def test_permissions_are_read_only(self) -> None:
        self.assertEqual(self.document["permissions"], {"contents": "read"})
        self.assertNotIn("permissions", self.jobs[JOB])

    def test_one_linux_job_without_a_concurrency_group(self) -> None:
        self.assertEqual(list(self.jobs), [JOB])
        job = self.jobs[JOB]
        self.assertEqual(job["runs-on"], "ubuntu-latest")
        self.assertIsInstance(job["timeout-minutes"], int)
        self.assertGreaterEqual(job["timeout-minutes"], 10)
        self.assertLessEqual(job["timeout-minutes"], 60)
        # Not at the workflow level and not at the job level: nothing of this workflow
        # waits in the macOS build group, where a waiting run replaces the one before it.
        self.assertNotIn("concurrency", self.document)
        self.assertNotIn("concurrency", job)

    def test_the_steps_in_order(self) -> None:
        self.assertEqual([step["name"] for step in self.jobs[JOB]["steps"]], list(STEPS))

    def test_checkout_downloads_the_archive_of_the_pushed_commit(self) -> None:
        step = self.steps[CHECKOUT_STEP]
        self.assertEqual(step["env"], {"GH_TOKEN": "${{ github.token }}"})
        run = step["run"]
        self.assertIn('"https://api.github.com/repos/${GITHUB_REPOSITORY}/tarball/${GITHUB_SHA}"', run)
        self.assertIn('--strip-components=1 --directory "$GITHUB_WORKSPACE"', run)

    def test_python_and_its_yaml_parser_are_pinned(self) -> None:
        audit = yaml.safe_load(AUDIT_WORKFLOW.read_text(encoding="utf-8"))
        setup = [
            step
            for job in audit["jobs"].values()
            for step in job["steps"]
            if str(step.get("uses", "")).startswith("actions/setup-python@")
        ]
        self.assertEqual(len(setup), 1)
        step = self.steps[PYTHON_STEP]
        # The same commit of the action and the same Python as the Audit validation job.
        self.assertEqual(step["uses"], setup[0]["uses"])
        self.assertEqual(step["with"], setup[0]["with"])
        self.assertEqual(step["with"]["python-version"], "3.13")
        self.assertIsNotNone(SETUP_PYTHON.fullmatch(step["uses"].split(" ")[0]))
        # A one-line run is a plain scalar: no final newline.
        self.assertEqual(
            self.steps[PYYAML_STEP]["run"],
            'python -m pip install --disable-pip-version-check "pyyaml==6.0.3"',
        )

    def test_the_upstream_is_the_pinned_one(self) -> None:
        step = self.steps[FETCH_STEP]
        self.assertEqual(step["shell"], "bash")
        run = step["run"]
        pinned = audit_renderer_backend.PINNED_UPSTREAM
        thirdparty = audit_renderer_backend.PINNED_THIRDPARTY
        for line in (
            f'git -C "$upstream" fetch --depth 1 origin {pinned}',
            f'git -C "$upstream" checkout --detach {pinned}',
            f'test "$(git -C "$upstream" rev-parse HEAD)" = {pinned}',
            f'test "$(git -C "$upstream/thirdparty" rev-parse HEAD)" = {thirdparty}',
        ):
            self.assertIn(line + "\n", run)
        # The repository the macOS builds check out.
        self.assertIn(f"{UPSTREAM_URL} \"$upstream\"", run)
        self.assertIn(f"{UPSTREAM_URL} \"$upstream\"", RENDERER_WORKFLOW.read_text(encoding="utf-8"))

    def test_only_the_thirdparty_submodule_is_checked_out(self) -> None:
        # No test reads ivp or lib: they are not checked out on the machine that runs
        # the whole suite locally either.
        run = self.steps[FETCH_STEP]["run"]
        self.assertIn('git -C "$upstream" submodule update --init --depth 1 thirdparty\n', run)
        self.assertEqual(run.count("submodule update"), 1)

    def test_the_tests_learn_where_the_upstream_is(self) -> None:
        run = self.steps[FETCH_STEP]["run"]
        self.assertIn('upstream="$GITHUB_WORKSPACE/build/source-engine-ios-render-build"\n', run)
        self.assertIn('echo "CSSOURCE_UPSTREAM=$upstream" >> "$GITHUB_ENV"\n', run)
        from patch_d3d9metal_profile import MTLD3D_COMMIT

        metal = self.steps[FETCH_METAL_STEP]["run"]
        self.assertIn(f"pin={MTLD3D_COMMIT}\n", metal)
        self.assertIn('research/upstream/kanapitsas-mtld3d-native"\n', metal)
        self.assertIn('test "$(git -C "$mtld3d" rev-parse HEAD)" = "$pin"\n', metal)

    def test_the_tests_run_through_the_runner_without_arguments(self) -> None:
        step = self.steps[TESTS_STEP]
        self.assertEqual(step["run"], "python ci/phase3-ios/run_unit_tests.py")
        self.assertNotIn("env", step)
        self.assertTrue(RUNNER.is_file())

    def test_a_push_that_changes_the_tests_or_the_workflow_runs_them(self) -> None:
        paths = self.on["push"]["paths"]
        for path in OWN_PATHS:
            self.assertIn(path, paths)

    def test_every_file_the_tests_read_outside_their_directory_is_a_push_path(self) -> None:
        paths = self.on["push"]["paths"]
        opened = read_outside()
        self.assertIn(UPSTREAM_DEFAULT, opened)
        elsewhere = sorted({*(path for path in opened if path != UPSTREAM_DEFAULT), *(path for path in (*COMMON, *AUDITS) if not path.startswith(TESTS_DIRECTORY))})
        # What the tests read today, written out: the finding of read_outside() is not empty.
        self.assertIn("ci/tier1-ios/apply_ios_patches.py", elsewhere)
        self.assertIn(RENDERER_WORKFLOW_PATH, elsewhere)
        self.assertIn(".github/workflows/ios-phase3-bootstrap.yml", elsewhere)
        self.assertIn("ios/CSSourceIOS/AppDelegate.mm", elsewhere)
        self.assertTrue(all((ROOT / path).is_file() for path in elsewhere))
        for path in elsewhere:
            with self.subTest(path=path):
                self.assertTrue(covered(path, paths), f"no push path covers {path}: {paths}")

    def test_no_push_path_is_without_a_file_to_read(self) -> None:
        # Every path filter of the workflow names a file that exists: a filter for a
        # file that was removed or renamed would never run the tests.
        paths = self.on["push"]["paths"]
        for pattern in paths:
            if "*" in pattern:
                continue
            with self.subTest(pattern=pattern):
                self.assertTrue((ROOT / pattern).is_file(), f"{pattern} is not a file of the repository")


if __name__ == "__main__":
    unittest.main()
