#!/usr/bin/env python3
"""Leave the text of a fatal engine error in boot_diag.log.

``Sys_Error()`` and ``Sys_Exit()`` (``engine/sys_dll.cpp``) end the process with ``_exit()``,
which flushes nothing, and by default the text has reached no persistent place before that:
``Sys_Printf()`` writes to stderr only behind ``-dev``, ``g_Log`` only while the server log
is active, and the minidump branch only prints to a redirected stdout before its ``SIGTRAP``.
An unattended Simulator start that ends there reports a vanished process and nothing else.

``Error()`` handled by the launcher is the second such end: ``LauncherDefaultSpewFunc()``
(``launcher/launcher.cpp``) prints the text to stderr, shows a message box and leaves through
``_exit(1)``. During an unattended start the box is not shown (``patch_ios_unattended.py``),
so the text crosses only the console stream, which the end of the process cuts.

The two edits append one line each to ``Documents/boot_diag.log``, the file the launcher stub
(``BootDiag()``) and liblauncher (``BootDiag2()``) keep for a start:

* ``engine/sys_dll.cpp``: ``Sys_Error_Internal()`` writes ``Sys_Error: <text>`` or
  ``Sys_Exit: <text>`` right after it has taken its reentry guard, before anything else in
  the function can fail. The helper is compiled for the iOS build only.
* ``launcher/launcher.cpp``: the ``SPEW_ERROR`` branch of the spew hook writes
  ``Error() ends the process: <text>`` in front of the message box; ``BOOTDIAG2()`` expands
  to nothing on the other platforms.

Nothing else changes: the message box, the minidump and the ``_exit()`` of both paths stay
where they are, and a start without a fatal error writes nothing.

Both iOS builds of the renderer workflow apply the transformation: the behaviour is the same
on a device, only the evidence differs. ``ci/phase3-ios/test_ios_fatal_error_markers.py`` runs
it on the files exported from the pinned commit.
"""

from __future__ import annotations

import sys
from pathlib import Path

SYS_DLL = "engine/sys_dll.cpp"
LAUNCHER = "launcher/launcher.cpp"

# The helper goes in front of the forward declaration of BuildMinidumpComment(): the anchor is
# that declaration and the head of Sys_Error_Internal(), the function that calls the helper.
HELPER_ANCHOR = (
    b"void BuildMinidumpComment( char const *pchSysErrorText, bool bRealCrash );\n"
    b"\n"
    b"void Sys_Error_Internal( bool bMinidump, const char *error, va_list argsList )\n"
    b"{\n"
)
HELPER_BLOCK = b"""#if defined( IOS )
// A fatal Sys_Error()/Sys_Exit() ends the process with _exit(), which flushes nothing, and
// its text has reached no file by then: Sys_Printf() needs -dev, g_Log an active server log,
// and the minidump branch prints to a redirected stdout only. Append the text to
// Documents/boot_diag.log, the trail the launcher stub and liblauncher keep for a start
// (BootDiag()/BootDiag2(): $HOME is the sandbox container root of an iOS process). The file
// is opened, written and closed for this one line, so the line is on disk before the
// function goes on.
static void IOS_BootDiagFatal( const char *kind, const char *text )
{
	const char *home = getenv( "HOME" );
	char path[1024];
	FILE *file;

	if ( !home )
	{
		return;
	}
	Q_snprintf( path, sizeof( path ), "%s/Documents/boot_diag.log", home );
	file = fopen( path, "a" );
	if ( !file )
	{
		return;
	}
	fprintf( file, "%s: %s\\n", kind, text );
	fclose( file );
}
#endif

"""
HELPER_NAME = b"IOS_BootDiagFatal"
# The first statement behind the reentry guard of Sys_Error_Internal(); everything the
# function does afterwards (console, log, message box, minidump, _exit) stays untouched.
CALL_ANCHOR = b"\tbReentry = true;\n\n\tif ( s_bIsDedicated )\n"
CALL_BLOCK = (
    b"\tbReentry = true;\n"
    b"\n"
    b"#if defined( IOS )\n"
    b'\tIOS_BootDiagFatal( bMinidump ? "Sys_Error" : "Sys_Exit", text );\n'
    b"#endif\n"
    b"\n"
    b"\tif ( s_bIsDedicated )\n"
)
# The SPEW_ERROR branch of LauncherDefaultSpewFunc(): the message box is the next statement.
SPEW_ERROR_ANCHOR = (
    b"\tcase SPEW_ERROR:\n"
    b"\tdefault:\n"
    b"#if defined( WIN32 ) || defined( USE_SDL )\n"
    b'\t\t::MessageBox( NULL, pMsg, "Error!", MB_OK | MB_SYSTEMMODAL | MB_ICONERROR );\n'
)
SPEW_ERROR_BLOCK = (
    b"\tcase SPEW_ERROR:\n"
    b"\tdefault:\n"
    b"\t\t// The box below holds an interactive start until it is closed, and the _exit(1) behind\n"
    b"\t\t// it flushes nothing: Documents/boot_diag.log gets the text first, like the markers\n"
    b"\t\t// of the start. BOOTDIAG2() expands to nothing outside the iOS build.\n"
    b'\t\tBOOTDIAG2( "Error() ends the process: %s", pMsg );\n'
    b"#if defined( WIN32 ) || defined( USE_SDL )\n"
    b'\t\t::MessageBox( NULL, pMsg, "Error!", MB_OK | MB_SYSTEMMODAL | MB_ICONERROR );\n'
)
# One replacement per file: (anchor, text the anchor is replaced with), in file order.
REPLACEMENTS = {
    SYS_DLL: (
        (HELPER_ANCHOR, HELPER_BLOCK + HELPER_ANCHOR),
        (CALL_ANCHOR, CALL_BLOCK),
    ),
    LAUNCHER: ((SPEW_ERROR_ANCHOR, SPEW_ERROR_BLOCK),),
}
# boot_diag.log lines of the transformed files; the text follows the marker on the same line.
FATAL_ERROR_MARKER = "Sys_Error: "
FATAL_EXIT_MARKER = "Sys_Exit: "
ERROR_MARKER = "Error() ends the process: "


def rewrite(source: Path, replacements: tuple[tuple[bytes, bytes], ...]) -> bool:
    """Apply every ``(anchor, replacement)`` of one file once. True when the file was rewritten."""
    if not source.is_file():
        raise RuntimeError(f"{source} not found")
    data = source.read_bytes()
    applied = [data.count(replacement) for _, replacement in replacements]
    if any(applied):
        # A file that holds one of the blocks must hold all of them, exactly once each.
        if applied != [1] * len(replacements):
            raise RuntimeError(f"expected exactly one of every inserted block in {source}")
        return False
    for anchor, _ in replacements:
        if data.count(anchor) != 1:
            raise RuntimeError(f"expected exactly one anchor line {anchor!r} in {source}")
    for anchor, replacement in replacements:
        data = data.replace(anchor, replacement, 1)
    source.write_bytes(data)
    return True


def patch_sys_dll(source: Path) -> bool:
    return rewrite(source, REPLACEMENTS[SYS_DLL])


def patch_launcher(source: Path) -> bool:
    return rewrite(source, REPLACEMENTS[LAUNCHER])


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2
    root = Path(sys.argv[1])
    try:
        engine = patch_sys_dll(root / SYS_DLL)
        launcher = patch_launcher(root / LAUNCHER)
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"{SYS_DLL}: " + ("Sys_Error()/Sys_Exit() append their text to boot_diag.log." if engine else "the fatal text is already written to boot_diag.log."))
    print(f"{LAUNCHER}: " + ("Error() appends its text to boot_diag.log." if launcher else "the Error() text is already written to boot_diag.log."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
