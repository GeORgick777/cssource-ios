#!/usr/bin/env python3
"""Make the device IPA built for CS:S select cstrike at startup by default.

Apply only to an exported upstream tree for a private local device build. The
patch composes with the renderer profile: it adds metadata after Info.plist is
generated and leaves the renderer's plist transformation alone. A user-supplied
-game takes precedence, including when restoring settings from an existing install.
The same device patch adds the opt-in VPK probe and validates the launch argument handoff.
"""
from __future__ import annotations

import sys
from pathlib import Path

from make_ios_vpk_probe import SENTINEL_BYTES, SENTINEL_PATH


_PROBE = rb'''
#ifdef IOS
	// Opt-in probe after mounting the normal game search paths. No writes or loose-file fallback.
	if ( CommandLine()->FindParm( "-cssource-vpk-probe" ) )
	{
		if ( cssourceSearchPaths != FS_OK )
			Warning( "CSSOURCE_VPK SEARCH_PATH_ERROR %d\n", (int)cssourceSearchPaths );
		else
		{
			FileHandle_t probe = g_pFileSystem->Open( "@SENTINEL_PATH@", "rb", "GAME" );
			if ( !probe )
				Warning( "CSSOURCE_VPK MISSING\n" );
			else
			{
				const unsigned char expected[] = { @SENTINEL_BYTES@ };
				unsigned char data[sizeof(expected)];
				const unsigned size = g_pFileSystem->Size( probe );
				const int read = g_pFileSystem->Read( data, sizeof(data), probe );
				g_pFileSystem->Close( probe );
				bool match = size == sizeof(expected) && read == sizeof(expected);
				for ( unsigned i = 0; match && i < sizeof(expected); ++i )
					match = data[i] == expected[i];
				Warning( "CSSOURCE_VPK %s size=%u read=%d\n", match ? "MATCH" : "MISMATCH", size, read );
			}
		}
	}
#endif
'''.replace(b"@SENTINEL_PATH@", SENTINEL_PATH.encode("ascii")).replace(
    b"@SENTINEL_BYTES@", b", ".join(str(value).encode("ascii") for value in SENTINEL_BYTES))

EDITS = (
    (
        'tier1/interface.cpp',
        b'HMODULE Sys_LoadLibrary( const char *pLibraryName, Sys_Flags flags )\n',
        b'#if defined( IOS )\n// Persist the marker before handing control to dyld: initializers can terminate\n// the process before dlopen returns or the engine log is flushed.\nstatic bool IOS_IsGameModulePath( const char *path )\n{\n\tconst char *name = strrchr( path, \'/\' );\n\tname = name ? name + 1 : path;\n\treturn !strcmp( name, "client.dylib" ) || !strcmp( name, "libclient.dylib" ) ||\n\t       !strcmp( name, "server.dylib" ) || !strcmp( name, "libserver.dylib" );\n}\n\nstatic void IOS_LogGameModuleLoad( const char *stage, const char *module, const char *error )\n{\n\tconst char *home = getenv( "HOME" );\n\tif ( !home || !*home )\n\t\treturn;\n\tchar path[1024];\n\tint size = snprintf( path, sizeof(path), "%s/Documents/boot_diag.log", home );\n\tif ( size < 0 || (size_t)size >= sizeof(path) )\n\t\treturn;\n\tFILE *log = fopen( path, "a" );\n\tif ( !log )\n\t\treturn;\n\tfprintf( log, "CSSOURCE_GAME_MODULE %s %s%s%s\\n", stage, module,\n\t         error ? ": " : "", error ? error : "" );\n\tfclose( log );\n}\n#endif\n\nHMODULE Sys_LoadLibrary( const char *pLibraryName, Sys_Flags flags )\n',
    ),
    (
        'tier1/interface.cpp',
        b'\tHMODULE ret = ( HMODULE )dlopen( str, dlopen_mode );\n\tif ( !ret && !( flags & SYS_NOLOAD ) )\n\t{\n\t\tconst char *pError = dlerror();\n',
        b'#if defined( IOS )\n\tconst bool logGameModule = !( flags & SYS_NOLOAD ) && IOS_IsGameModulePath( str );\n\tif ( logGameModule )\n\t\tIOS_LogGameModuleLoad( "before dlopen", str, NULL );\n#endif\n\tHMODULE ret = ( HMODULE )dlopen( str, dlopen_mode );\n#if defined( IOS )\n\tif ( logGameModule && ret )\n\t\tIOS_LogGameModuleLoad( "dlopen succeeded", str, NULL );\n#endif\n\tif ( !ret && !( flags & SYS_NOLOAD ) )\n\t{\n\t\tconst char *pError = dlerror();\n#if defined( IOS )\n\t\tif ( logGameModule )\n\t\t\tIOS_LogGameModuleLoad( "dlopen failed", str, pError ? pError : "dlerror unavailable" );\n#endif\n',
    ),
    (
        "launcher_main/ios/Launchdiag.m",
        b'\tszArgv[0] = exec_dir;\n',
        b'''\t// exec_dir is local to this dialog and also names extras_dir.vpk by this point.
	szArgv[0] = strdup( IOS_GetExecDir() );
''',
    ),
    (
        "launcher_main/ios/Launchdiag.m",
        b'\t\t*out = szArgv;\n\t\treturn szArgc;\n\t}\n}',
        b'''\t	*out = szArgv;
		return szArgc;
	}
	*out = NULL;
	return 0;
}''',
    ),
    (
        "launcher_main/ios/Launchdiag.m",
        b'\tscroll.contentSize=CGSizeMake(250, 200);\n',
        b'''\tif ( settingsfile )
		fclose( settingsfile );

	scroll.contentSize=CGSizeMake(250, 200);
''',
    ),
    (
        "launcher_main/main.cpp",
        b'\targc = IOS_GetArgs(&argv);\n',
        b'''\targc = IOS_GetArgs(&argv);
	if ( argc <= 0 || !argv )
	{
		BootDiag( "iOS launch arguments unavailable" );
		exit( EXIT_FAILURE );
	}
	for ( int i = 0; i < argc; ++i )
	{
		if ( !argv[i] )
		{
			BootDiag( "iOS launch argument allocation failed at index %d", i );
			exit( EXIT_FAILURE );
		}
	}
''',
    ),
    (
        "scripts/ios/package-ipa.sh",
        b'echo "=== Embedding frameworks ==="\n',
        b'''if [ "$GAME" = cstrike ]; then
	/usr/libexec/PlistBuddy -c 'Add :CSSourceDefaultGame string cstrike' "$APP_DIR/Info.plist"
fi

echo "=== Embedding frameworks ==="
''',
    ),
    (
        "launcher_main/ios/Launchdiag.m",
        b'\tsetenv("VALVE_GAME_PATH", IOS_GetDocsDir(), 1);\n',
        b'''\tsetenv("VALVE_GAME_PATH", IOS_GetDocsDir(), 1);
	// Pass the package's launch default to the engine, without changing saved arguments.
	id defaultGame = [[NSBundle mainBundle] objectForInfoDictionaryKey:@"CSSourceDefaultGame"];
	if ([defaultGame isKindOfClass:[NSString class]] && [defaultGame isEqualToString:@"cstrike"])
		setenv("CSSOURCE_DEFAULT_GAME", "cstrike", 1);
	else
		unsetenv("CSSOURCE_DEFAULT_GAME");
''',
    ),
    (
        "launcher/launcher.cpp",
        b'\t// No -dxlevel or +mat_hdr_level allowed on POSIX\n',
        b'''#ifdef IOS
	// All subsequent filesystem and launcher callers see the same selected mod.
	const char *packagedGame = getenv("CSSOURCE_DEFAULT_GAME");
	if ( !CommandLine()->FindParm( "-game" ) && packagedGame && !Q_strcmp( packagedGame, "cstrike" ) )
		CommandLine()->AppendParm( "-game", "cstrike" );
#endif

	// No -dxlevel or +mat_hdr_level allowed on POSIX
''',
    ),
    (
        "engine/common.cpp",
        b"\tFileSystem_LoadSearchPaths( initInfo );\n",
        (b"#ifdef IOS\n\tconst FSReturnCode_t cssourceSearchPaths =\n#endif\n"
         b"\tFileSystem_LoadSearchPaths( initInfo );\n" + _PROBE),
    ),
)


def patch_tree(root: Path) -> int:
    pending: dict[Path, bytes] = {}
    for name, anchor, replacement in EDITS:
        path = root / name
        data = pending[path] if path in pending else path.read_bytes()
        if b"\r\n" in data:
            anchor = anchor.replace(b"\n", b"\r\n")
            replacement = replacement.replace(b"\n", b"\r\n")
        if data.count(replacement) == 1 and data.count(anchor) == replacement.count(anchor):
            continue
        if data.count(replacement) or data.count(anchor) != 1:
            raise ValueError(f"expected exactly one default-game anchor in {path}")
        pending[path] = data.replace(anchor, replacement, 1)
    for path, data in pending.items():
        path.write_bytes(data)
    return len(pending)


def main(argv: list[str]) -> int:
    if len(argv) != 1 or argv[0].startswith("-"):
        print("usage: patch_ios_default_game.py <upstream-source-directory>", file=sys.stderr)
        return 2
    try:
        changed = patch_tree(Path(argv[0]))
    except (OSError, ValueError) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"iOS default game: {changed} files changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
