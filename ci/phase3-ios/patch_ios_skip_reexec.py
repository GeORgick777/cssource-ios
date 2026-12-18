#!/usr/bin/env python3
"""Keep the iOS launcher stub in its own process: no re-exec on iOS.

``launcher_main/main.cpp`` ends the environment update of the desktop launchers with
``execve(argv[0], argv, environ)``: the dynamic linker of glibc reads ``LD_LIBRARY_PATH``
once, at process start, so a Linux process has to replace itself for the new value to reach
the relative ``dlopen("bin/liblauncher.so")``.

On iOS the call is unnecessary, and on the Simulator it is fatal for the start. Unnecessary:
the iOS branch of the same function loads ``liblauncher.dylib`` by absolute path
(``IOS_GetExecDir()``), and the dependencies of the library resolve through
``@loader_path`` and ``@executable_path/Frameworks``, not through ``LD_LIBRARY_PATH``.
Fatal: the ``main()`` of the stub is ``SDL_main`` of a UIKit application
(``launcher_main/SDL_uikit_main.c``), called by SDL from ``didFinishLaunchingWithOptions``
inside the launch transaction FrontBoard opened for the process. Run 50354278638 (iOS
Simulator 26.2) shows what the call does there: the image is replaced (same pid, a second
UIKit initialisation twelve seconds later), RunningBoard answers the second image with
``RBSAssertionErrorDomain Code=2 "Specified target process <pid> does not exist"``, the
scene client of FrontBoard repeats ``was interrupted`` every 100 ms and
``UIApplicationMain`` never reaches ``SDL_main`` again. boot_diag.log ends at
``About to call execve()``; no window, no crash, the process alive until the lifecycle
stops it.

The transformation keeps the statements of the desktop build one for one and gives the
iOS build a marker line instead of the call. Both iOS builds of the renderer workflow apply
it, the device build too: the comment of the pinned file expects the device sandbox to
refuse the call and let the stub fall through, which is exactly what not making the call
does, without depending on the answer of the platform.

``ci/phase3-ios/test_ios_skip_reexec.py`` runs it on the file exported from the pinned
commit.
"""

from __future__ import annotations

import sys
from pathlib import Path

MAIN_CPP = "launcher_main/main.cpp"
# The lines of main() from the declaration of environ to the closing brace of the if.
PINNED_BLOCK = b"\n".join(
    (
        b"\textern char** environ;",
        b'\tif( getenv("NO_EXECVE_AGAIN") == NULL )',
        b"\t{",
        b"#ifdef IOS",
        b"\t\t// execve() re-execs this same process image; iOS's sandbox disallows",
        b"\t\t// process-spawning syscalls for third-party apps in ways macOS/Linux",
        b"\t\t// don't, so this can behave very differently here (silent kill, or",
        b"\t\t// simply fail and fall through -- execve() only returns on failure).",
        b'\t\tBootDiag( "About to call execve() to re-exec with updated env (iOS sandbox may block this)" );',
        b"#endif",
        b'\t\tsetenv("NO_EXECVE_AGAIN", "1", 1);',
        b"\t\texecve(argv[0], argv, environ);",
        b"#ifdef IOS",
        b'\t\tBootDiag( "execve() returned (this only happens on failure) -- continuing without re-exec" );',
        b"#endif",
        b"\t}",
    )
) + b"\n"
REPLACEMENT_BLOCK = b"\n".join(
    (
        b"#ifndef IOS",
        b"\textern char** environ;",
        b'\tif( getenv("NO_EXECVE_AGAIN") == NULL )',
        b"\t{",
        b'\t\tsetenv("NO_EXECVE_AGAIN", "1", 1);',
        b"\t\texecve(argv[0], argv, environ);",
        b"\t}",
        b"#else",
        b"\t// No re-exec on iOS. The desktop launchers replace the process because the dynamic",
        b"\t// linker reads LD_LIBRARY_PATH only at process start; liblauncher.dylib is loaded by",
        b"\t// absolute path below anyway. This main() is SDL_main of a UIKit application, and the",
        b"\t// launch transaction of FrontBoard does not know a second image of the process: its",
        b"\t// scene handshake is interrupted forever and SDL_main is never called again.",
        b'\tBootDiag( "re-exec skipped on iOS" );',
        b"#endif",
    )
) + b"\n"
# boot_diag.log line of a stub that still makes the call (the pinned file).
STALE_REEXEC_MARKER = "About to call execve() to re-exec"
# boot_diag.log line of the transformed file.
SKIP_REEXEC_MARKER = "re-exec skipped on iOS"


def replace_once(source: Path) -> bool:
    """Replace the pinned block. True when the file was rewritten."""
    data = source.read_bytes()
    if SKIP_REEXEC_MARKER.encode() in data:
        if data.count(REPLACEMENT_BLOCK) != 1:
            raise RuntimeError(f"expected exactly one replaced block in {source}")
        return False
    if data.count(PINNED_BLOCK) != 1:
        raise RuntimeError(f"expected exactly one re-exec block in {source}")
    source.write_bytes(data.replace(PINNED_BLOCK, REPLACEMENT_BLOCK, 1))
    return True


def patch_main(source: Path) -> bool:
    return replace_once(source / MAIN_CPP)


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2
    try:
        changed = patch_main(Path(sys.argv[1]))
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"{MAIN_CPP}: " + ("iOS build no longer re-execs the launcher stub." if changed else "re-exec already skipped on iOS."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
