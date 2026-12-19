#!/usr/bin/env python3
"""The exit status of run_unit_tests.py, the gate the unit-test workflow runs.

The unit-test workflow runs the tests of this directory through run_unit_tests.py
because unittest alone ends with status 0 when a test is skipped and when no test
was found. Each status below comes from running a small test module written for the
case, not from reading the source of the runner.
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

import run_unit_tests

PASSING = """\
import unittest


class Example(unittest.TestCase):
    def test_passes(self) -> None:
        self.assertTrue(True)
"""
SKIPPING = """\
import unittest


class Example(unittest.TestCase):
    def test_skips(self) -> None:
        self.skipTest("written to skip")
"""
FAILING = """\
import unittest


class Example(unittest.TestCase):
    def test_fails(self) -> None:
        self.fail("written to fail")
"""
ERRORING = """\
import unittest


class Example(unittest.TestCase):
    def test_errors(self) -> None:
        raise RuntimeError("written to error")
"""
# module name -> (source, exit status)
CASES = {
    "passing": (PASSING, 0),
    "skipping": (SKIPPING, 1),
    "failing": (FAILING, 1),
    "erroring": (ERRORING, 1),
}
SUMMARY = "tests=1 failures=0 errors=0 skipped=0"


def run_written(source: str | None, pattern: str = run_unit_tests.DEFAULT_PATTERN) -> tuple[int, str]:
    """Run the tests the caller writes into an empty directory; return the status and the output."""
    module = "test_runner_example"
    sys.modules.pop(module, None)
    with tempfile.TemporaryDirectory() as area:
        if source is not None:
            Path(area, module + ".py").write_text(source, encoding="utf-8")
        output = io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
            _, status = run_unit_tests.run(area, pattern)
        if area in sys.path:  # discover() put the directory of the tests first
            sys.path.remove(area)
    sys.modules.pop(module, None)
    return status, output.getvalue()


def remove_required() -> None:
    """Undo what run() sets, so that the next test starts without it."""
    if "CSSOURCE_REQUIRE_UPSTREAM" in os.environ:
        del os.environ["CSSOURCE_REQUIRE_UPSTREAM"]


class RunUnitTestRunnerTest(unittest.TestCase):
    def setUp(self) -> None:
        # run() requires the pinned upstream for the rest of the process.
        self.previous = os.environ.get("CSSOURCE_REQUIRE_UPSTREAM")
        remove_required()

    def tearDown(self) -> None:
        if self.previous is not None:
            os.environ["CSSOURCE_REQUIRE_UPSTREAM"] = self.previous
        else:
            remove_required()

    def test_passing_tests_end_with_status_0(self) -> None:
        status, output = run_written(PASSING)
        self.assertEqual(status, 0, output)
        self.assertIn(SUMMARY, output.splitlines())

    def test_a_skipped_test_ends_with_status_1_and_is_named(self) -> None:
        status, output = run_written(SKIPPING)
        self.assertEqual(status, 1, output)
        self.assertIn("tests=1 failures=0 errors=0 skipped=1", output.splitlines())
        self.assertIn("SKIPPED test_runner_example.Example.test_skips: written to skip", output.splitlines())

    def test_a_failing_test_ends_with_status_1(self) -> None:
        status, output = run_written(FAILING)
        self.assertEqual(status, 1, output)
        self.assertIn("tests=1 failures=1 errors=0 skipped=0", output.splitlines())
        self.assertIn("AssertionError: written to fail", output)

    def test_an_error_ends_with_status_1(self) -> None:
        status, output = run_written(ERRORING)
        self.assertEqual(status, 1, output)
        self.assertIn("tests=1 failures=0 errors=1 skipped=0", output.splitlines())
        self.assertIn("RuntimeError: written to error", output)

    def test_no_test_at_all_ends_with_status_1(self) -> None:
        # An empty directory, and a directory whose tests a pattern does not reach: both
        # would be "Ran 0 tests ... OK" for unittest, with status 0.
        for source, pattern in ((None, run_unit_tests.DEFAULT_PATTERN), (PASSING, "matches_nothing_*.py")):
            with self.subTest(source="none" if source is None else "passing", pattern=pattern):
                status, output = run_written(source, pattern)
                self.assertEqual(status, 1, output)
                self.assertIn("tests=0 failures=0 errors=0 skipped=0", output.splitlines())
                self.assertIn("NO TESTS RAN", output)

    def test_run_requires_the_pinned_upstream_of_the_process(self) -> None:
        self.assertNotIn("CSSOURCE_REQUIRE_UPSTREAM", os.environ)
        run_written(PASSING)
        self.assertEqual(os.environ["CSSOURCE_REQUIRE_UPSTREAM"], "1")

    def test_main_rejects_more_than_two_arguments(self) -> None:
        errors = io.StringIO()
        with contextlib.redirect_stderr(errors):
            self.assertEqual(run_unit_tests.main(["a", "b", "c"]), 2)
        self.assertIn("usage: run_unit_tests.py", errors.getvalue())

    def test_main_rejects_a_directory_that_does_not_exist(self) -> None:
        with tempfile.TemporaryDirectory() as area:
            missing = str(Path(area) / "missing")
            errors = io.StringIO()
            with contextlib.redirect_stderr(errors):
                self.assertEqual(run_unit_tests.main([missing]), 2)
            self.assertEqual(errors.getvalue().strip(), f"ERROR: {missing} is not a directory")

    def test_without_arguments_the_runner_runs_this_directory(self) -> None:
        # The workflow calls the runner without arguments.
        self.assertEqual(Path(run_unit_tests.DEFAULT_START), Path(__file__).resolve().parent)
        self.assertEqual(run_unit_tests.DEFAULT_PATTERN, "test_*.py")
        self.assertTrue(Path(run_unit_tests.DEFAULT_START, "run_unit_tests.py").is_file())


if __name__ == "__main__":
    unittest.main()
