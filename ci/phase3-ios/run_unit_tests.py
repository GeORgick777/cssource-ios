#!/usr/bin/env python3
"""Run the tests of ci/phase3-ios as one gate that a skipped test fails.

``python -m unittest discover`` ends with status 0 when tests were skipped, and when
it found no test at all. A test that did not run is not a passed test: CI therefore
runs the suite through this script, which exits with status 1 when a test fails,
errors or is skipped, names every skipped test, and when no test ran.

The checkout of the pinned upstream that the tests read is required here
(``CSSOURCE_REQUIRE_UPSTREAM=1``, set before the test modules are imported): without
it that is an error, not a skip. Its location comes from ``CSSOURCE_UPSTREAM``.

usage: run_unit_tests.py [<start-directory> [<pattern>]]
       (default: the directory of this file, and test_*.py)
"""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

DEFAULT_START = str(Path(__file__).resolve().parent)
DEFAULT_PATTERN = "test_*.py"


def run(start: str, pattern: str) -> tuple[unittest.TestResult, int]:
    """Discover and run the tests under ``start``; return the result and the exit status."""
    os.environ["CSSOURCE_REQUIRE_UPSTREAM"] = "1"
    suite = unittest.defaultTestLoader.discover(start, pattern=pattern)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    skipped = len(result.skipped)
    print(f"tests={result.testsRun} failures={len(result.failures)} errors={len(result.errors)} skipped={skipped}")
    for test, reason in result.skipped:
        print(f"SKIPPED {test.id()}: {reason}")
    if result.testsRun == 0:
        print(f"NO TESTS RAN under {start} ({pattern})")
    passed = result.wasSuccessful() and not skipped and result.testsRun > 0
    return result, 0 if passed else 1


def main(argv: list[str]) -> int:
    if len(argv) > 2:
        print(__doc__, file=sys.stderr)
        return 2
    start = argv[0] if argv else DEFAULT_START
    pattern = argv[1] if len(argv) > 1 else DEFAULT_PATTERN
    if not os.path.isdir(start):
        print(f"ERROR: {start} is not a directory", file=sys.stderr)
        return 2
    _, status = run(start, pattern)
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
