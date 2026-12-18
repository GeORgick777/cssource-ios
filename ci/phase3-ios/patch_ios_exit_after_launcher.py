#!/usr/bin/env python3
"""End the iOS process with the return value of LauncherMain().

``launcher_main/main.cpp`` ends with ``return launchermain( argc, argv );``. On the desktop
launchers that is the end of ``main()``, and the C runtime ends the process with the return
value.

On iOS ``main()`` is ``SDL_main`` (``launcher_main/SDL_uikit_main.c``). SDL calls it from
``postFinishLaunch`` of its ``SDLUIKitDelegate`` and keeps the process alive afterwards: the
``exit( exit_status )`` behind that call is commented out in the vendored SDL 2.0.17
(``thirdparty/SDL-src/src/video/uikit/SDL_uikitappdelegate.m``, "to support applications
that do setup in their main function and then allow the Cocoa event loop to run").

So when ``LauncherMain()`` returns on iOS, the process stays: loaded engine libraries, no
window, and nothing that could start the engine again. ``LauncherMain()`` does return
without a fatal ``Error()``: ``CAppSystemGroup::Run()`` gives back the result of a failed
startup stage without calling ``OnShutdown()`` (``appframework/AppSystemGroup.cpp``), and
the loop of ``LauncherMain()`` leaves on everything but ``INIT_RESTART``/``RUN_RESTART``. The
first case is the start without ``gameinfo.txt``: ``CSteamApplication::Create()`` sets
``FS_ERRORMODE_NONE``, so ``FileSystem_SetupSteamEnvironment()`` only warns and
``CSourceAppSystemGroup::PreInit()`` returns false.

The transformation keeps the statement of the desktop build one for one and gives the iOS
build the same statement plus two lines: the return value goes to boot_diag.log, then
``exit()`` ends the process with it. That is how the "Exit" button of ``IOS_LaunchDialog()``
already ends the process (``launcher_main/ios/Launchdiag.m``, ``exit(0)``). A fatal
``Error()``/``Sys_Error()`` is not affected: those end the process themselves with
``_exit()`` and never return here.

Both iOS builds of the renderer workflow apply it, the device build too: the behaviour is
the same on a device, only the evidence differs.

``ci/phase3-ios/test_ios_exit_after_launcher.py`` runs it on the file exported from the
pinned commit.
"""

from __future__ import annotations

import sys
from pathlib import Path

MAIN_CPP = "launcher_main/main.cpp"
# The end of main(): the last boot marker of the stub, the call, the closing brace.
PINNED_BLOCK = b"\n".join(
    (
        b"#ifdef IOS",
        b'\tBootDiag( "Calling launchermain() -- if boot_diag.log ends here, the crash/hang is inside liblauncher.dylib or deeper (engine.dylib etc), not in this launcher stub" );',
        b"#endif",
        b"\treturn launchermain( argc, argv );",
        b"}",
    )
) + b"\n"
REPLACEMENT_BLOCK = b"\n".join(
    (
        b"#ifdef IOS",
        b'\tBootDiag( "Calling launchermain() -- if boot_diag.log ends here, the crash/hang is inside liblauncher.dylib or deeper (engine.dylib etc), not in this launcher stub" );',
        b"#endif",
        b"#ifndef IOS",
        b"\treturn launchermain( argc, argv );",
        b"#else",
        b"\t// The desktop launchers end here and the C runtime ends the process with the return value",
        b"\t// of main(). This main() is SDL_main, which SDL calls from postFinishLaunch() of its",
        b"\t// application delegate; the exit() behind that call is commented out there, so without",
        b"\t// the exit() below a launcher that gave up (a startup stage failed without Error(), or",
        b"\t// the engine was quit) stays alive as a process that nothing can start again. The",
        b'\t// "Exit" button of IOS_LaunchDialog() ends the process the same way.',
        b"\tint launcherResult = launchermain( argc, argv );",
        b'\tBootDiag( "launchermain() returned %d -- ending the process", launcherResult );',
        b"\texit( launcherResult );",
        b"#endif",
        b"}",
    )
) + b"\n"
# boot_diag.log line of the transformed file; the return value follows the marker.
EXIT_MARKER = "launchermain() returned "


def replace_once(source: Path) -> bool:
    """Replace the pinned block. True when the file was rewritten."""
    data = source.read_bytes()
    if EXIT_MARKER.encode() in data:
        if data.count(REPLACEMENT_BLOCK) != 1:
            raise RuntimeError(f"expected exactly one replaced block in {source}")
        return False
    if data.count(PINNED_BLOCK) != 1:
        raise RuntimeError(f"expected exactly one launchermain() return block in {source}")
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
    print(
        f"{MAIN_CPP}: "
        + ("iOS build ends the process after LauncherMain() returns." if changed else "the process already ends after LauncherMain() returns.")
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
