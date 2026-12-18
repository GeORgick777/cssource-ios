#!/usr/bin/env python3
"""Make the pinned iOS host startable and observable without a user in the loop.

``launcher_main/ios/Launchdiag.m`` is the only start path of the iOS build:
``IOS_LaunchDialog()`` prepares the environment and the window, then blocks in
``UIAlertView`` until somebody taps Start. A CI Simulator has nobody to tap, so
the transformation adds an environment-gated branch right after the window is
created: when ``IOS_AUTOSTART_ARGS`` is set, the alert, ``settings.bin`` and the
run-loop wait are skipped and the command line is taken from that variable.
``IOS_GetArgs()`` then hands it to ``main()`` exactly like the dialog does.
Without the variable the file behaves exactly as before.

The branch also makes ``stdout`` unbuffered. The engine writes ``Msg()`` to
``stderr`` but ``printf`` (``DefaultSpewFunc`` before the launcher installs its
spew hook, and ``Plat_DebugString``) to ``stdout``; with both redirected to a
file the buffered stream would otherwise reach the log late or, when the process
is terminated, never, out of order with the unbuffered one.

Only the ``simulator-runtime`` job of the renderer workflow applies this
transformation; the device job keeps the unmodified dialog.
``ci/phase3-ios/test_ios_unattended.py`` runs it on the file exported from the
pinned commit.
"""

from __future__ import annotations

import sys
from pathlib import Path

LAUNCHDIAG = "launcher_main/ios/Launchdiag.m"
AUTOSTART_VARIABLE = b"IOS_AUTOSTART_ARGS"
# Unique line of IOS_LaunchDialog(): the alert is created on the next line, the
# window (IOS_PrepareView) two lines above.
ALERT_ANCHOR = b"\tint button = -1, bExit, bStart;"
AUTOSTART_BLOCK = b"""	// Unattended start (CI Simulator gate). IOS_AUTOSTART_ARGS carries the command line, so the
	// alert is not shown and settings.bin is neither read nor written. Everything above ran
	// exactly as for an interactive start (environment, window); the working directory and the
	// argv layout below are the same as in the dialog path, and IOS_GetArgs() hands them to
	// main() the same way.
	const char *autoStartArgs = getenv("IOS_AUTOSTART_ARGS");
	if( autoStartArgs )
	{
		// Msg() goes to stderr and printf() to stdout; redirected to a file the buffered stream
		// would arrive late or out of order, so make stdout unbuffered before anything uses it.
		setvbuf( stdout, NULL, _IONBF, 0 );

		const char *autoDocsDir = IOS_GetDocsDir();
		NSString *autoWorkingDir = [NSString stringWithUTF8String:autoDocsDir];
		[[NSFileManager defaultManager] changeCurrentDirectoryPath:autoWorkingDir];

		// An interactive start gives UIKit the run loop while the alert is up; give it a
		// moment here too, so the launch sequence completes before the engine owns the thread.
		[[NSRunLoop currentRunLoop] runUntilDate:[NSDate dateWithTimeIntervalSinceNow:1.0]];

		NSArray *autoArgv = [[NSString stringWithUTF8String:autoStartArgs] componentsSeparatedByString:@" "];

		int autoCount = [autoArgv count];
		szArgv = calloc( autoCount + 2, sizeof( char* ) );
		if( szArgv == NULL )
		{
			NSLog(@"%s", strerror(errno));
			return;
		}
		int autoIndex;
		for( autoIndex = 0; autoIndex < autoCount; autoIndex++ )
		{
			szArgv[autoIndex + 1] = strdup( [autoArgv[autoIndex] UTF8String] );
		}
		szArgc = autoCount + 1;
		szArgv[autoCount + 1] = 0;
		// The dialog path stores the address of exec_dir, a local array of this function, in
		// argv[0]; keep a copy instead of a pointer that outlives the frame.
		szArgv[0] = strdup( exec_dir );
		NSLog(@"IOS_LaunchDialog: unattended start, args=\\"%s\\"", autoStartArgs);
		return;
	}

"""


def insert_before(source: Path, anchor: bytes, block: bytes, marker: bytes) -> bool:
    """Insert ``block`` in front of the unique ``anchor`` line. True when rewritten."""
    data = source.read_bytes()
    if marker in data:
        if data.count(block) != 1:
            raise RuntimeError(f"expected exactly one inserted block in {source}")
        return False
    if data.count(anchor) != 1:
        raise RuntimeError(f"expected exactly one anchor line {anchor!r} in {source}")
    source.write_bytes(data.replace(anchor, block + anchor, 1))
    return True


def patch_launchdiag(source: Path) -> bool:
    return insert_before(source, ALERT_ANCHOR, AUTOSTART_BLOCK, AUTOSTART_VARIABLE)


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2
    try:
        dialog = patch_launchdiag(Path(sys.argv[1]) / LAUNCHDIAG)
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"{LAUNCHDIAG}: " + ("IOS_AUTOSTART_ARGS starts the engine without the alert." if dialog else "unattended start already present."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
