#!/usr/bin/env python3
"""Let the pinned iOS build report every independent compile/link failure per CI run.

``scripts/ios/package-ipa.sh`` runs ``./waf build`` with waf's default behaviour: the first
failing task stops the whole build, so one CI log shows exactly one error. The bundled
waf 2.0.26 implements ``-k``/``--keep`` in ``waflib/Runner.Parallel.error_handler``: with
the option waf keeps running every task that does not depend on a failed one, prints all
errors at the end and still exits non-zero.
``ci/phase3-ios/test_waf_continue_on_error.py`` verifies both against the pinned tree.

The transformation appends ``--keep`` to the single ``./waf build`` command line of
``scripts/ios/package-ipa.sh``. ``./waf configure`` and ``./waf install`` stay unchanged,
and the script still aborts on the failed build through ``set -euo pipefail``.
"""

from pathlib import Path
import sys

BUILD = b"./waf build"
KEEP_BUILD = b"./waf build --keep"


def transform(source: Path) -> bool:
    """Append ``--keep`` to the build command. Returns True when the file was rewritten."""
    data = source.read_bytes()
    newline = b"\r\n" if b"\r\n" in data else b"\n"
    command = b"\n" + BUILD + newline
    kept = b"\n" + KEEP_BUILD + newline
    if kept in data:
        if data.count(kept) != 1:
            raise RuntimeError(f"expected one './waf build --keep' command in {source}")
        return False
    if data.count(command) != 1:
        raise RuntimeError(f"expected one './waf build' command in {source}")
    source.write_bytes(data.replace(command, kept, 1))
    return True


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2

    try:
        changed = transform(Path(sys.argv[1]) / "scripts/ios/package-ipa.sh")
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    if changed:
        print("waf build keeps going after a failed task and reports every independent error.")
    else:
        print("waf build already keeps going after a failed task.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
