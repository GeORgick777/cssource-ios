from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Scripts"))
import resume_project as resume


def row(key, priority, needs, status):
    return f"| {key} | task | {priority} | {needs} | {status} | criterion | check | evidence | [doc](./d.md) |"


class ResumeProjectTest(unittest.TestCase):
    def test_current_documents_agree(self):
        resume.validate(resume.ROOT)

    def test_external_blocker_does_not_hide_independent_work(self):
        tasks = resume.queue("\n".join([row("A-01", 1, "-", "BLOCKED_EXTERNAL"),
                                        row("B-01", 2, "A-01", "READY"),
                                        row("C-01", 3, "-", "READY")]))
        self.assertEqual(resume.select(tasks), "C-01")

    def test_cycle_and_unknown_dependency_fail(self):
        for needs, error in (("A-01", "cycle"), ("B-01", "unknown")):
            with self.subTest(needs=needs), self.assertRaisesRegex(ValueError, error):
                resume.queue(row("A-01", 1, needs, "READY"))
