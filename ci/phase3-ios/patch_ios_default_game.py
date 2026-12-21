#!/usr/bin/env python3
"""Make the device IPA built for CS:S select cstrike at startup by default.

Apply only to an exported upstream tree for a private local device build. The
patch composes with the renderer profile: it adds metadata after Info.plist is
generated and leaves the renderer's plist transformation alone. A user-supplied
-game takes precedence, including when restoring settings from an existing install.
The same device patch validates the launch arguments and binds the native game modules to the
app bundle. VPK and client-load probes exercise those same runtime paths.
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


_DL_LOGGER = rb'''
#if defined( IOS )
// All callers share one counter in tier0, including constructors in libclient.
static bool IOS_ReadModuleUUID( const char *module, char (&uuid)[33] )
{
	int fd = open( module, O_RDONLY | O_CLOEXEC );
	if ( fd < 0 )
		return false;
	mach_header_64 header;
	bool found = false;
	if ( pread( fd, &header, sizeof(header), 0 ) == sizeof(header) &&
	     header.magic == MH_MAGIC_64 && header.sizeofcmds <= 1024 * 1024 )
	{
		off_t offset = sizeof(header);
		const off_t end = offset + header.sizeofcmds;
		for ( uint32_t i = 0; i < header.ncmds && end - offset >= (off_t)sizeof(load_command); ++i )
		{
			load_command command;
			if ( pread( fd, &command, sizeof(command), offset ) != sizeof(command) ||
			     command.cmdsize < sizeof(command) || command.cmdsize > end - offset )
				break;
			uuid_command entry;
			if ( command.cmd == LC_UUID && command.cmdsize == sizeof(entry) &&
			     pread( fd, &entry, sizeof(entry), offset ) == sizeof(entry) )
			{
				const char hex[] = "0123456789abcdef";
				for ( unsigned j = 0; j < sizeof(entry.uuid); ++j )
				{
					uuid[2*j] = hex[entry.uuid[j] >> 4];
					uuid[2*j+1] = hex[entry.uuid[j] & 15];
				}
				uuid[32] = 0;
				found = true;
				break;
			}
			offset += command.cmdsize;
		}
	}
	close( fd );
	return found;
}

static void IOS_WriteGameModuleTrace( const char *operation, const char *module, const char *detail,
                                     const char *knownUUID )
{
	const int savedErrno = errno;
	const char *home = getenv( "HOME" );
	char path[1024];
	const int size = home && *home ? snprintf( path, sizeof(path), "%s/Documents/boot_diag.log", home ) : -1;
	if ( size >= 0 && (size_t)size < sizeof(path) )
	{
		int fd = open( path, O_WRONLY | O_APPEND | O_CREAT | O_CLOEXEC, 0600 );
		if ( fd >= 0 )
		{
			char client[1024];
			if ( !module )
			{
				const char *bundle = getenv( "APP_LIB_PATH" );
				int n = bundle ? snprintf( client, sizeof(client), "%s/libclient.dylib", bundle ) : -1;
				module = n > 0 && (size_t)n < sizeof(client) ? client : "(unknown)";
			}
			char uuid[33];
			const char *id = knownUUID ? knownUUID :
			                 (IOS_ReadModuleUUID( module, uuid ) ? uuid : "unknown");
			static unsigned sequence;
			char line[3072];
			int n = snprintf( line, sizeof(line),
			    "CSSOURCE_GAME_MODULE seq=%u mono_ns=%llu pid=%d uuid=%s op=%s module=%s detail=%.768s\n",
			    __atomic_add_fetch( &sequence, 1, __ATOMIC_RELAXED ),
			    (unsigned long long)clock_gettime_nsec_np( CLOCK_MONOTONIC ), (int)getpid(),
			    id, operation, module, detail ? detail : "" );
			if ( n > 0 && (size_t)n < sizeof(line) )
			{
				ssize_t written;
				do { written = write( fd, line, n ); } while ( written < 0 && errno == EINTR );
				if ( written == n )
					fsync( fd );
			}
			close( fd );
		}
	}
	errno = savedErrno;
}

DLL_EXPORT void IOS_LogGameModuleLoad( const char *operation, const char *module, const char *detail )
{
	IOS_WriteGameModuleTrace( operation, module, detail, NULL );
}

static char s_observedClient[1024];
static char s_observedUUID[33];

static void IOS_OnGameImageAdded( const mach_header *image, intptr_t )
{
	if ( image->magic != MH_MAGIC_64 )
		return;
	const mach_header_64 *header = reinterpret_cast<const mach_header_64 *>(image);
	const unsigned char *command = reinterpret_cast<const unsigned char *>(header + 1);
	size_t remaining = header->sizeofcmds;
	for ( uint32_t i = 0; i < header->ncmds && remaining >= sizeof(load_command); ++i )
	{
		load_command load;
		memcpy( &load, command, sizeof(load) );
		if ( load.cmdsize < sizeof(load) || load.cmdsize > remaining )
			return;
		if ( load.cmd == LC_UUID && load.cmdsize == sizeof(uuid_command) )
		{
			uuid_command uuid;
			memcpy( &uuid, command, sizeof(uuid) );
			const char hex[] = "0123456789abcdef";
			for ( unsigned j = 0; j < sizeof(uuid.uuid); ++j )
			{
				if ( s_observedUUID[2*j] != hex[uuid.uuid[j] >> 4] ||
				     s_observedUUID[2*j+1] != hex[uuid.uuid[j] & 15] )
					return;
			}
			// The callback runs under dyld: don't enumerate images, resolve symbols or reopen the image.
			IOS_WriteGameModuleTrace( "dyld.image.added", s_observedClient, "client LC_UUID matched", s_observedUUID );
			return;
		}
		remaining -= load.cmdsize;
		command += load.cmdsize;
	}
}

static void IOS_RegisterGameImageObserver()
{
	const char *bundle = getenv( "APP_LIB_PATH" );
	const int size = bundle ? snprintf( s_observedClient, sizeof(s_observedClient),
	                                   "%s/libclient.dylib", bundle ) : -1;
	if ( size < 0 || (size_t)size >= sizeof(s_observedClient) ||
	     !IOS_ReadModuleUUID( s_observedClient, s_observedUUID ) )
	{
		IOS_LogGameModuleLoad( "dyld.observe.unavailable", NULL, "cannot read bundled client LC_UUID" );
		return;
	}
	IOS_WriteGameModuleTrace( "dyld.observe.before", s_observedClient, NULL, s_observedUUID );
	_dyld_register_func_for_add_image( IOS_OnGameImageAdded );
	IOS_WriteGameModuleTrace( "dyld.observe.ready", s_observedClient, NULL, s_observedUUID );
}

DLL_EXPORT void IOS_ObserveGameClientImage()
{
	static pthread_once_t once = PTHREAD_ONCE_INIT;
	pthread_once( &once, IOS_RegisterGameImageObserver );
}
#endif

'''

_DL_DECL = b'extern "C" void IOS_LogGameModuleLoad( const char *, const char *, const char * );\n'
_LOAD_ANCHOR = rb'''	HMODULE ret = ( HMODULE )dlopen( str, dlopen_mode );
	if ( !ret && !( flags & SYS_NOLOAD ) )
	{
		const char *pError = dlerror();
'''
_LOAD_TRACE = rb'''#if defined( IOS )
	const bool logGameModule = !( flags & SYS_NOLOAD ) && IOS_IsGameModulePath( str );
	if ( logGameModule )
		IOS_LogGameModuleLoad( "dlopen.before", str, NULL );
#endif
	HMODULE ret = ( HMODULE )dlopen( str, dlopen_mode );
#if defined( IOS )
	if ( logGameModule )
		IOS_LogGameModuleLoad( "dlopen.return", str, ret ? "success" : "null" );
#endif
	if ( !ret && !( flags & SYS_NOLOAD ) )
	{
		const char *pError = dlerror();
#if defined( IOS )
		if ( logGameModule )
			IOS_LogGameModuleLoad( "dlerror.return", str, pError ? pError : "no error text" );
#endif
'''

_CLIENT_PROBE = rb'''#if defined( IOS ) && !defined( SWDS )
extern "C" void IOS_LogGameModuleLoad( const char *, const char *, const char * );
extern "C" void IOS_ObserveGameClientImage();

static void IOS_ProbeClientModule()
{
	IOS_LogGameModuleLoad( "probe.environment", NULL, "ModInit completed; group factory installed" );
	if ( CommandLine()->FindParm( "-cssource-dyld-observer" ) )
	{
		IOS_LogGameModuleLoad( "probe.observer.before", NULL, NULL );
		IOS_ObserveGameClientImage();
		IOS_LogGameModuleLoad( "probe.observer.return", NULL, NULL );
	}
	// Exercise exactly the same module selection and load path as ClientDLL_Load.
	CSysModule *module = g_pFileSystem->LoadModule( "client", "GAMEBIN", false );
	if ( !module )
	{
		IOS_LogGameModuleLoad( "probe.module.null", NULL, NULL );
		return;
	}
	// Mach-O spells the export _CreateInterface; dlsym uses CreateInterface.
	(void)dlerror();
	IOS_LogGameModuleLoad( "dlsym.before", NULL, "CreateInterface" );
	void *symbol = dlsym( reinterpret_cast<void *>(module), "CreateInterface" );
	IOS_LogGameModuleLoad( "dlsym.return", NULL, symbol ? "non-null" : "null" );
	const char *error = dlerror();
	if ( error || !symbol )
	{
		IOS_LogGameModuleLoad( "dlsym.error", NULL, error );
		return;
	}
	CreateInterfaceFn factory = reinterpret_cast<CreateInterfaceFn>(symbol);
	const char *versions[] = { CLIENT_DLL_INTERFACE_VERSION, CLIENT_DLL_SHARED_APPSYSTEMS };
	for ( unsigned i = 0; i < sizeof(versions)/sizeof(versions[0]); ++i )
	{
		int status = IFACE_FAILED;
		IOS_LogGameModuleLoad( "factory.before", NULL, versions[i] );
		const void *iface = factory( versions[i], &status );
		char result[128];
		snprintf( result, sizeof(result), "%s iface=%s code=%d", versions[i], iface ? "non-null" : "null", status );
		IOS_LogGameModuleLoad( "factory.return", NULL, result );
	}
	// Keep the mapped library until the existing launcher exits the process. This
	// probe never transfers interface ownership or invokes virtual methods.
	IOS_LogGameModuleLoad( "probe.complete", NULL, "no game loop" );
}
#endif

'''

_TOUCH_MARKERS = rb'''#if defined( IOS )
extern "C" void IOS_LogGameModuleLoad( const char *, const char *, const char * );
struct IOS_TouchInitMarker
{
	explicit IOS_TouchInitMarker( const char *stage ) { IOS_LogGameModuleLoad( stage, NULL, "in_touch.cpp" ); }
};
static IOS_TouchInitMarker s_touchInitBegin( "initializer.touch.begin" );
#endif
'''

_BUNDLE_GAME_MODULE = rb'''#if defined( IOS )
	// The iPhoneOS install puts the native game modules in the signed .app.
	// GAMEBIN still applies to other requests, but must not shadow these two.
	if ( pPathID && !Q_stricmp( pPathID, "GAMEBIN" ) )
	{
		const char *leaf = NULL;
		if ( !Q_strcmp( pFileName, "client" ) || !Q_strcmp( pFileName, "client" DLL_EXT_STRING ) )
			leaf = "libclient" DLL_EXT_STRING;
		else if ( !Q_strcmp( pFileName, "server" ) || !Q_strcmp( pFileName, "server" DLL_EXT_STRING ) )
			leaf = "libserver" DLL_EXT_STRING;

		if ( leaf )
		{
			const char *bundle = getenv( "APP_LIB_PATH" );
			char path[1024]; // Keep within the buffer used by Sys_LoadModule/Sys_LoadLibrary.
			int length = bundle && bundle[0] == '/' ? Q_snprintf( path, sizeof(path), "%s/%s", bundle, leaf ) : -1;
			if ( length < 0 || (size_t)length >= sizeof(path) - 1 )
			{
				Warning( FILESYSTEM_WARNING, "iOS game module: invalid app bundle path for %s\n", leaf );
				return NULL;
			}
			// Use the absolute-path branch, with no retry from Documents or the CWD.
			return Sys_LoadModule( path );
		}
	}
#endif
'''

EDITS = (
    (
        "filesystem/basefilesystem.cpp",
        b'\tParsePathID( pFileName, pPathID, tempPathID );\n\n\tCUtlSymbol lookup = g_PathIDTable.AddString( pPathID );\n',
        b'\tParsePathID( pFileName, pPathID, tempPathID );\n\n' + _BUNDLE_GAME_MODULE +
        b'\n\tCUtlSymbol lookup = g_PathIDTable.AddString( pPathID );\n',
    ),
    (
        "tier0/dbg.cpp",
        b'#include "tier0/memdbgon.h"\n',
        b'''#if defined( IOS )
#include <errno.h>
#include <fcntl.h>
#include <mach-o/dyld.h>
#include <mach-o/loader.h>
#include <pthread.h>
#include <time.h>
#include <unistd.h>
#endif
#include "tier0/memdbgon.h"
''',
    ),
    (
        "tier0/dbg.cpp",
        b'IDbgLogger *DebugLogger() { return &g_DbgLogger; }\n',
        b'IDbgLogger *DebugLogger() { return &g_DbgLogger; }\n\n' + _DL_LOGGER,
    ),
    (
        "tier1/interface.cpp",
        b'HMODULE Sys_LoadLibrary( const char *pLibraryName, Sys_Flags flags )\n',
        b'''#if defined( IOS )
''' + _DL_DECL + b'''static bool IOS_IsGameModulePath( const char *path )
{
	const char *name = strrchr( path, '/' );
	name = name ? name + 1 : path;
	return !strcmp( name, "client.dylib" ) || !strcmp( name, "libclient.dylib" ) ||
	       !strcmp( name, "server.dylib" ) || !strcmp( name, "libserver.dylib" );
}
#endif

HMODULE Sys_LoadLibrary( const char *pLibraryName, Sys_Flags flags )
''',
    ),
    ("tier1/interface.cpp", _LOAD_ANCHOR, _LOAD_TRACE),
    (
        "engine/sys_dll2.cpp",
        b'int CEngineAPI::RunListenServer()\n',
        _CLIENT_PROBE + b'int CEngineAPI::RunListenServer()\n',
    ),
    (
        "engine/sys_dll2.cpp",
        b'\t\tnRunResult = modAppSystemGroup.Run();\n',
        b'''#if defined( IOS ) && !defined( SWDS )
		if ( CommandLine()->FindParm( "-cssource-client-probe" ) )
			IOS_ProbeClientModule();
		else
#endif
		nRunResult = modAppSystemGroup.Run();
''',
    ),
    (
        "game/client/in_touch.cpp",
        b'ConVar touch_enable_accel( "touch_enable_accel", "0", FCVAR_ARCHIVE );\n',
        _TOUCH_MARKERS + b'ConVar touch_enable_accel( "touch_enable_accel", "0", FCVAR_ARCHIVE );\n',
    ),
    (
        "game/client/in_touch.cpp",
        b'void CInput::TouchScale( float &dx, float &dy )\n',
        b'''#if defined( IOS )
static IOS_TouchInitMarker s_touchInitEnd( "initializer.touch.end" );
#endif

void CInput::TouchScale( float &dx, float &dy )
''',
    ),
    (
        "launcher_main/ios/Launchdiag.m",
        b'void IOS_PrepareView(void)\n',
        b'static UIWindow *IOS_PrepareView(void)\n',
    ),
    (
        "launcher_main/ios/Launchdiag.m",
        b'#endif\n}\n\nvoid IOS_LaunchDialog( void )\n',
        b'#endif\n\t[controller release];\n\t[handler release];\n\treturn window;\n}\n\nvoid IOS_LaunchDialog( void )\n',
    ),
    (
        "launcher_main/ios/Launchdiag.m",
        b'\tIOS_PrepareView();\t\n',
        b'\tUIWindow *launchWindow = IOS_PrepareView();\n',
    ),
    (
        "launcher_main/ios/Launchdiag.m",
        b'\tif( (settingsfile = fopen( settingspath, "wb" )) )\n',
        b'''\t// The dialog owns a temporary UIWindow; SDL creates the game window later.
	alert.delegate = nil;
	[alert dismissWithClickedButtonIndex:button animated:NO];
	launchWindow.hidden = YES;
	[launchWindow release];
	[delegate release];

	if( (settingsfile = fopen( settingspath, "wb" )) )
''',
    ),
    (
        "launcher_main/ios/Launchdiag.m",
        b'\talert.delegate = nil;\n\n\t[args release];\n\t[argstitle release];\n',
        b'\t// Dispose of the dialog controls after copying the arguments.\n\t[args release];\n\t[argstitle release];\n',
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
	if [ -n "${CSSOURCE_BUILD_VERSION:-}" ]; then
		/usr/libexec/PlistBuddy -c "Set :CFBundleVersion $CSSOURCE_BUILD_VERSION" "$APP_DIR/Info.plist"
		/usr/libexec/PlistBuddy -c "Set :CFBundleShortVersionString ${CSSOURCE_RELEASE_VERSION:?}" "$APP_DIR/Info.plist"
	fi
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
#if defined( D3D9METAL )
	// Source draws the startup screen only twice. Retain first-use draws until their pipelines are ready.
	CUtlString options;
	const char *config = getenv( "MTLD3D_CONFIG" );
	options.Format( "shader.asyncCompile=false%s%s", config && *config ? ";" : "", config ? config : "" );
	setenv( "MTLD3D_CONFIG", options.Get(), 1 );
	const bool textureTrace = CommandLine()->FindParm( "-cssource-metal-texture-trace" ) != 0;
	const bool presentTrace = CommandLine()->FindParm( "-cssource-metal-present-trace" ) != 0;
	if ( textureTrace || presentTrace )
	{
		const char *docs = getenv( "VALVE_GAME_PATH" );
		if ( docs && docs[0] == '/' )
		{
			CUtlString logConfig;
			logConfig.Format( "%s;log.dir=%s/mtld3d-logs", options.Get(), docs );
			setenv( "MTLD3D_CONFIG", logConfig.Get(), 1 );
			const char *filter = getenv( "RUST_LOG" );
			options.Format( "%s%s%s%s%s", filter ? filter : "", filter && *filter ? "," : "",
			                textureTrace ? "cssource::metal_texture=trace" : "", textureTrace && presentTrace ? "," : "",
			                presentTrace ? "mtld3d::unix::present=trace,cssource::metal_frame=trace" : "" );
			setenv( "RUST_LOG", options.Get(), 1 );
		}
	}
#endif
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
