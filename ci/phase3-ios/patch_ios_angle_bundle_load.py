#!/usr/bin/env python3
"""Load the embedded ANGLE frameworks from the application bundle.

``CSDLMgr::Init()`` (``appframework/sdlmgr.cpp``) resolves every GL entry point through
``eglGetProcAddress``, which it looks up in the handle returned by

    l_egl = dlopen("libEGL.framework/libEGL", RTLD_LAZY);

A bare framework name like that is a relative path: dyld looks it up against the working
directory and its search/fallback paths, never against the application bundle. On iOS the
working directory is ``Documents`` of the app container (``launcher_main/ios/Launchdiag.m``
changes it before the engine starts), while the frameworks are embedded in
``<bundle>/Frameworks`` (``scripts/ios/package-ipa.sh``). When the load fails,
``_glGetProcAddress`` stays NULL, ``VoidFnPtrLookup_GlMgr`` returns nothing for the required
entry points and ``GetOpenGLEntryPoints`` ends in ``Error("Could not find required OpenGL entry
point ...")`` inside ``CreateHiddenGameWindow()``, long before a game directory is needed.

The transformation keeps the original call as a fallback and tries the embedded copy first:
``APP_LIB_PATH`` is the bundle directory, exported by ``IOS_LaunchDialog()`` for the module
loader (``tier1/interface.cpp``) and the filesystem (``public/filesystem_init.cpp``). Each load
is reported through ``Msg`` so the Simulator runtime gate can read the handle and both outcomes.
Non-iOS ANGLE builds keep the original two lines; nothing else in the file changes.

The device job and the Simulator job of the renderer workflow both apply this transformation.
``ci/phase3-ios/test_ios_angle_bundle_load.py`` checks it against the pinned commit.
"""

from __future__ import annotations

import sys
from pathlib import Path

SDLMGR = "appframework/sdlmgr.cpp"

INCLUDE_ANCHOR = b"#if IOS\n#include <dlfcn.h>\n"
INCLUDE_ADDED = b"#include <limits.h>\n#include <stdlib.h>\n"
INCLUDE_PATCHED = INCLUDE_ANCHOR + INCLUDE_ADDED

CONSTRUCTOR = b"CSDLMgr::CSDLMgr()\n{\n\tm_Window = NULL;\n\tInit();\n}\n\n"
INIT_DEFINITION = b"InitReturnVal_t CSDLMgr::Init()\n{\n"

HELPER = b"""#ifdef IOS
// The ANGLE frameworks are embedded in <bundle>/Frameworks; scripts/ios/package-ipa.sh rewrites
// their install names to @rpath/libEGL.framework/libEGL, which is how this library links to them.
// dyld resolves a bare framework name handed to dlopen() against the working directory, which is
// Documents on iOS (launcher_main/ios/Launchdiag.m sets it before the engine starts), so the bare
// name does not reach the embedded copy: _glGetProcAddress stayed NULL and the first required GL
// entry point of CreateHiddenGameWindow() ended in "Could not find required OpenGL entry point".
// APP_LIB_PATH is the bundle directory, exported by IOS_LaunchDialog(). The bare name stays as the
// fallback for a tree whose working directory really holds the frameworks.
static void *IOS_OpenFrameworkLibrary( const char *name )
{
	char path[PATH_MAX];
	const char *bundlePath = getenv( "APP_LIB_PATH" );
	void *handle = NULL;
	const char *bundleError = "(APP_LIB_PATH is not set)";
	const char *bareError = NULL;

	if( bundlePath )
	{
		V_snprintf( path, sizeof( path ), "%s/Frameworks/%s", bundlePath, name );
		handle = dlopen( path, RTLD_LAZY );
		bundleError = handle ? "(loaded from the bundle)" : dlerror();
	}
	if( !handle )
	{
		handle = dlopen( name, RTLD_LAZY );
		bareError = handle ? "(loaded by the bare name)" : dlerror();
	}
	Msg( "DIAG: IOS: dlopen(\\"%s\\") = %p bundle: %s%s%s\\n", name, handle, bundleError, bareError ? ", bare name: " : "", bareError ? bareError : "" );
	return handle;
}
#endif
"""
HELPER_NAME = b"static void *IOS_OpenFrameworkLibrary( const char *name )\n"
REPORT_FORMAT = b'DIAG: IOS: dlopen(\\"%s\\") = %p bundle: '

DLOPEN_ORIGINAL = (
    b'\tl_egl = dlopen("libEGL.framework/libEGL", RTLD_LAZY); // for ANGLE support\n'
    b'\tl_gles = dlopen("libGLESv2.framework/libGLESv2", RTLD_LAZY);\n'
)
DLOPEN_PATCHED = (
    b"#ifdef IOS\n"
    b'\tl_egl = IOS_OpenFrameworkLibrary("libEGL.framework/libEGL"); // for ANGLE support\n'
    b'\tl_gles = IOS_OpenFrameworkLibrary("libGLESv2.framework/libGLESv2");\n'
    b"#else\n" + DLOPEN_ORIGINAL + b"#endif\n"
)

# (original, patched, text that proves the replacement is already present)
REPLACEMENTS: tuple[tuple[bytes, bytes, bytes], ...] = (
    (INCLUDE_ANCHOR, INCLUDE_PATCHED, b"#include <stdlib.h>\n"),
    (CONSTRUCTOR + INIT_DEFINITION, CONSTRUCTOR + HELPER + b"\n" + INIT_DEFINITION, HELPER_NAME),
    (DLOPEN_ORIGINAL, DLOPEN_PATCHED, b"\tl_egl = IOS_OpenFrameworkLibrary("),
)


def replace_once(source: Path, original: bytes, replacement: bytes, marker: bytes) -> bool:
    """Apply one exact replacement. True when the file was rewritten."""
    data = source.read_bytes()
    if marker in data:
        if data.count(replacement) != 1:
            raise RuntimeError(f"expected exactly one patched block for {marker!r} in {source}")
        return False
    if data.count(original) != 1:
        raise RuntimeError(f"expected exactly one occurrence of {original[:48]!r} in {source}")
    source.write_bytes(data.replace(original, replacement, 1))
    return True


def patch_sdlmgr(source: Path) -> bool:
    """Rewrite appframework/sdlmgr.cpp; True when any of the three edits was applied."""
    rewritten = False
    for original, replacement, marker in REPLACEMENTS:
        rewritten |= replace_once(source, original, replacement, marker)
    return rewritten


def main() -> int:
    if len(sys.argv) != 2:
        print(f"usage: {sys.argv[0]} <upstream-source-directory>", file=sys.stderr)
        return 2
    try:
        changed = patch_sdlmgr(Path(sys.argv[1]) / SDLMGR)
    except RuntimeError as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"{SDLMGR}: " + ("ANGLE frameworks are loaded from <APP_LIB_PATH>/Frameworks before the bare name." if changed else "bundle-first ANGLE load already present."))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
