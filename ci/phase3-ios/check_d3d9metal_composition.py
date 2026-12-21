#!/usr/bin/env python3
"""The D3D9METAL profile on top of the patch step of the renderer workflow.

The jobs of ``.github/workflows/ios-milestone1b-renderer.yml`` apply their patch scripts by
name, in the order of the file, to the pinned tree. The profile patch
(``patch_d3d9metal_profile.py``) is not among them: it is applied on its own, and it has to find
its anchors on the tree the workflow leaves behind, whichever of the two is applied first. Three
trees are made from one export of the pinned commit (or from ``--source-tree``, the export
``check_d3d9metal_profile.py`` takes as well):

* ``compose``: the export with the scripts of the patch step of a job, in the order of the
  workflow -- the tree that job hands to its build;
* ``a1``: ``compose`` with the profile patch, the profile as a step behind the workflow's;
* ``a2``: the export with the profile patch and then the same scripts, the profile applied first.

Every script has to succeed on its tree, and ``a1`` and ``a2`` have to hold the same files, byte
for byte. The report names the files the workflow's scripts changed, the ones the profile
changed and the ones both changed. With ``--keep`` the trees stay in the work directory, and
``compose`` is the tree ``check_d3d9metal_profile.py --source-tree`` compiles.

The export of the pinned commit holds symbolic links (under ``thirdparty/``), and every copy
keeps them as links: a copy that followed them would turn the directory link of the SDL
Android project into its eight Java files and name them among the files the workflow changed.
A link is compared by its target, and a link that became a file, or the other way round, is a
difference. The report lists the links of the export.

The job the profile is made for is ``renderer-build`` (the default). The job ``simulator-runtime``
adds ``patch_ios_unattended.py`` and ``patch_ios_simulator.py``, and the second retargets
``scripts/ios/package-ipa.sh`` at the Simulator SDK: there the profile patch stops at its anchor
and this script ends with 1. That is the intended boundary -- ``--d3d9metal`` refuses
``--simulator`` --, not a defect of the composition.

usage: check_d3d9metal_composition.py [--upstream DIR] [--source-tree DIR] [--work DIR]
                                      [--job NAME] [--keep]
"""
from __future__ import annotations

import argparse
import filecmp
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import check_d3d9metal_profile as check

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
WORKFLOW = ROOT / ".github/workflows/ios-milestone1b-renderer.yml"
STEP = "Fetch exact upstream and thirdparty sources"
PROFILE = HERE / "patch_d3d9metal_profile.py"
CALL = re.compile(r'\s+python3 (ci/\S+\.py) "\$upstream"\s*')

sys.path.insert(0, str(HERE))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")


def job_scripts(workflow: Path, name: str | None) -> tuple[str, list[Path]]:
    """(the job, the scripts of its patch step in the order of the file). The first job of the
    workflow with that step is the default; its tree is the one the device build uses."""
    jobs: dict[str, list[str]] = {}
    job, in_step = "", False
    for line in workflow.read_text(encoding="utf-8").split("\n"):
        key = re.match(r"^  ([A-Za-z0-9_-]+):\s*$", line)
        if key:
            job = key.group(1)
        elif line.startswith("      - name:"):
            in_step = line.strip() == f"- name: {STEP}"
            if in_step:
                jobs.setdefault(job, [])
        elif in_step:
            found = CALL.fullmatch(line)
            if found:
                jobs[job].append(found.group(1))
    if not jobs:
        raise SystemExit(f"no step named {STEP!r} with a script call in {workflow}")
    if name is None:
        name = next(iter(jobs))
    if name not in jobs:
        raise SystemExit(f"no job {name!r} with the step {STEP!r}; the workflow has {sorted(jobs)}")
    scripts = [ROOT / path for path in jobs[name]]
    for script in scripts:
        if not script.is_file():
            raise SystemExit(f"the workflow names a script the repository lacks: {script}")
    return name, scripts


def export(upstream: Path | None, source_tree: Path | None, destination: Path) -> None:
    if source_tree is None:
        check.require_upstream(upstream)
        check.export_tree(upstream, destination)
    else:
        copy(source_tree, destination)
    if not (destination / "appframework/sdlmgr.cpp").is_file():
        raise SystemExit(f"{destination} is not a Source engine tree: no appframework/sdlmgr.cpp")


def copy(source: Path, target: Path) -> None:
    check.copy_tree(source, target)


def run(script: Path, tree: Path) -> str:
    started = time.time()
    done = subprocess.run([sys.executable, str(script), str(tree)], capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit(f"{script.name} failed on {tree.name} (rc {done.returncode}):\n{done.stderr[-2000:]}")
    message = done.stdout.strip().splitlines()[-1][:150] if done.stdout.strip() else ""
    print(f"  {tree.name:8s} {script.name}: {message} ({time.time() - started:.1f}s)", flush=True)
    return message


def links(tree: Path) -> dict[str, str]:
    """The symbolic links of the tree by their paths, each with the path it names. ``os.walk``
    does not follow a link to a directory, so the files behind it are not listed as its own."""
    found: dict[str, str] = {}
    for folder, directories, names in os.walk(tree):
        for path in (Path(folder) / name for name in (*directories, *names)):
            if path.is_symlink():
                found[path.relative_to(tree).as_posix()] = os.readlink(path)
    return found


def files(tree: Path) -> dict[str, int]:
    """The regular files of the tree by their paths, with their sizes. A symbolic link is not a
    file: ``links`` lists it, whatever it names."""
    found: dict[str, int] = {}
    for folder, _, names in os.walk(tree):
        for path in (Path(folder) / name for name in names):
            if not path.is_symlink():
                found[path.relative_to(tree).as_posix()] = path.stat().st_size
    return found


def directories(tree: Path) -> set[str]:
    return {(Path(folder) / name).relative_to(tree).as_posix()
            for folder, names, _ in os.walk(tree) for name in names
            if not (Path(folder) / name).is_symlink()}


def differing(left: Path, right: Path) -> list[str]:
    """The paths that differ between the two trees: a file one tree lacks or whose bytes are
    not the same, and a symbolic link one lacks or that names another path."""
    sizes_left, sizes_right = files(left), files(right)
    targets_left, targets_right = links(left), links(right)
    difference = (set(sizes_left) ^ set(sizes_right)) | (set(targets_left) ^ set(targets_right))
    difference |= directories(left) ^ directories(right)
    filecmp.clear_cache()
    difference |= {name for name in set(sizes_left) & set(sizes_right)
                   if sizes_left[name] != sizes_right[name] or not filecmp.cmp(left / name, right / name, shallow=False)}
    difference |= {name for name in set(targets_left) & set(targets_right) if targets_left[name] != targets_right[name]}
    return sorted(difference)


def main(argv: list[str]) -> int:
    import patch_d3d9metal_profile as profile

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--upstream", type=Path, default=Path(os.environ.get("CSSOURCE_UPSTREAM", check.DEFAULT_UPSTREAM)))
    parser.add_argument("--source-tree", type=Path, help="an exported tree of the pinned commit to copy instead of git archive")
    parser.add_argument("--work", type=Path, help="the directory of the trees (default: a temporary directory)")
    parser.add_argument("--job", help="the job whose patch step is applied (default: the first job of the workflow)")
    parser.add_argument("--keep", action="store_true", help="leave the trees in the work directory")
    arguments = parser.parse_args(argv)

    job, scripts = job_scripts(WORKFLOW, arguments.job)
    temporary = None
    if arguments.work:
        arguments.work.mkdir(parents=True, exist_ok=True)
        work = arguments.work.resolve()
    else:
        temporary = tempfile.TemporaryDirectory(prefix="d3d9metal-composition-")
        work = Path(temporary.name)
    pristine, compose, a1, a2 = (work / name for name in ("pristine", "compose", "a1", "a2"))
    for tree in (pristine, compose, a1, a2):
        if tree.exists() or tree.is_symlink():
            parser.error(f"existing output {tree}; choose a fresh --work directory")
    report: dict[str, object] = {"workflow": WORKFLOW.relative_to(ROOT).as_posix(), "step": STEP, "job": job,
                                 "scripts": [path.name for path in scripts]}
    started = time.time()
    try:
        export(arguments.upstream, arguments.source_tree, pristine)
        copy(pristine, compose)
        for script in scripts:
            run(script, compose)
        print(f"  {job}: {len(scripts)} scripts in {time.time() - started:.0f}s", flush=True)

        copy(compose, a1)
        run(PROFILE, a1)
        copy(pristine, a2)
        run(PROFILE, a2)
        for script in scripts:
            run(script, a2)
        difference = differing(a1, a2)
        edited = sorted({path for path, _, _, _ in profile.SIMPLE_EDITS} | {"materialsystem/shaderapidx9/shaderapidx8.cpp"})
        workflow_files = differing(pristine, compose)
        report.update(
            workflow_changed=workflow_files,
            profile_changed=edited,
            module_files=sorted(path.name for path in profile.MODULE_SOURCE.rglob("*") if path.is_file()),
            symbolic_links=links(pristine),
            touched_by_both=sorted(set(workflow_files) & set(edited)),
            a1_a2_differ=difference,
            seconds=round(time.time() - started),
        )
    finally:
        if temporary:
            temporary.cleanup()
        elif not arguments.keep:
            for tree in (pristine, a1, a2):
                shutil.rmtree(tree, ignore_errors=True)
    print(json.dumps(report, indent=1))
    print("COMPOSITION: " + ("OK (both orders, identical trees)" if not difference else f"DIFFERENT ({len(difference)} files)"))
    return 1 if difference else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
