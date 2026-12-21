#!/usr/bin/env python3
"""Validate the continuation documents and select the next task without editing Git."""
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATUSES = {
    "NOT_STARTED", "READY", "IN_PROGRESS", "BLOCKED_EXTERNAL",
    "BLOCKED_TECHNICAL", "VERIFIED", "PARTIAL", "CANCELLED_WITH_REASON",
}
RUNNABLE = {"READY", "IN_PROGRESS", "PARTIAL"}
IDENTIFIER = re.compile(r"[A-Z][A-Z0-9]*-\d+")
LINK = re.compile(r"\]\((\./[^)#]+)(?:#[^)]*)?\)")


@dataclass(frozen=True)
class Task:
    name: str
    priority: int
    needs: tuple[str, ...]
    status: str
    check: str


def queue(text: str) -> dict[str, Task]:
    tasks: dict[str, Task] = {}
    for line in text.splitlines():
        if not line.startswith("|") or line.startswith(("| ID |", "|---")):
            continue
        fields = [cell.strip() for cell in line.strip("|").split("|")]
        if len(fields) != 9 or not all(fields):
            raise ValueError(f"incomplete queue row: {line}")
        key, name, priority, dependencies, status, _, check, result, _ = fields
        if not IDENTIFIER.fullmatch(key) or key in tasks:
            raise ValueError(f"invalid or duplicate task ID: {key}")
        if not priority.isascii() or not priority.isdecimal() or int(priority) < 1 or status not in STATUSES:
            raise ValueError(f"invalid priority or status: {key}")
        if status.startswith(("BLOCKED_", "CANCELLED_")) and result == "-":
            raise ValueError(f"missing reason: {key}")
        needs = () if dependencies == "-" else tuple(dep.strip() for dep in dependencies.split(","))
        tasks[key] = Task(name, int(priority), needs, status, check)
    if not tasks:
        raise ValueError("no tasks in the queue")
    active: set[str] = set()
    done: set[str] = set()

    def visit(key: str) -> None:
        if key in active:
            raise ValueError(f"dependency cycle at {key}")
        if key in done:
            return
        if key not in tasks:
            raise ValueError(f"unknown dependency: {key}")
        active.add(key)
        for dependency in tasks[key].needs:
            visit(dependency)
        active.remove(key)
        done.add(key)

    for key in tasks:
        visit(key)
    return tasks


def select(tasks: dict[str, Task]) -> str | None:
    available = [key for key, task in tasks.items() if task.status in RUNNABLE
                 and all(tasks[dep].status == "VERIFIED" for dep in task.needs)]
    return min(available, key=lambda key: (tasks[key].priority, key), default=None)


def field(text: str, name: str) -> str:
    values = re.findall(rf"^{name}: `([^`]+)`$", text, re.MULTILINE)
    if len(values) != 1:
        raise ValueError(f"expected one {name} field")
    return values[0]


def validate(root: Path) -> tuple[str, str, str | None, dict[str, Task]]:
    documents = {}
    for filename in ("PROJECT_STATE.md", "AUTONOMOUS_HANDOFF.md", "EXECUTION_QUEUE.md", "DECISIONS.md"):
        path = root / "docs" / filename
        text = path.read_text(encoding="utf-8")
        documents[filename] = text
        for link in LINK.findall(text):
            if not (path.parent / link).is_file():
                raise ValueError(f"{filename}: missing link target {link}")
    state = documents["PROJECT_STATE.md"]
    tasks = queue(documents["EXECUTION_QUEUE.md"])
    key = select(tasks)
    for text in (state, documents["AUTONOMOUS_HANDOFF.md"]):
        if field(text, "Next") != (key or "NONE"):
            raise ValueError(f"Next field disagrees with the queue; expected {key or 'NONE'}")
    head = field(state, "HEAD")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head):
        raise ValueError("HEAD must be a full Git object ID")
    return field(state, "Branch"), head, key, tasks


def git(*args: str) -> str:
    return subprocess.run(["git", "--no-optional-locks", "-C", str(ROOT), *args],
                          check=True, capture_output=True, encoding="utf-8", errors="replace").stdout.strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-docs", action="store_true", help="validate documents without reading live Git")
    args = parser.parse_args()
    try:
        branch, head, key, tasks = validate(ROOT)
        if not args.check_docs:
            actual_branch = git("branch", "--show-current") or "DETACHED"
            actual_head = git("rev-parse", "HEAD")
            print(f"Git: {actual_branch} {actual_head}")
            status = git("status", "--porcelain=v1", "-uall")
            print(status or "Working tree clean")
            if (actual_branch, actual_head) != (branch, head):
                print(f"Snapshot differs: {branch} {head}; reconcile before selecting a task", file=sys.stderr)
                return 2
        if key:
            print(f"Next: {key} — {tasks[key].name}\nCheck: {tasks[key].check}")
        else:
            print("Next: NONE (review recorded blockers and dependencies)")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"Resume check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
