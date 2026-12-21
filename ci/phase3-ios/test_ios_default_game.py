"""Validate the private device build's game selection against the pinned files."""
from pathlib import Path
import shlex
from tempfile import TemporaryDirectory
import unittest

import patch_ios_default_game as default_game
from patch_d3d9metal_profile import SIMPLE_EDITS
from patch_ios_exit_after_launcher import patch_main as patch_exit
from patch_ios_skip_reexec import patch_main as patch_reexec
from test_ios_exit_after_launcher import pinned, require_upstream
from test_simulator_runtime_script import BashRunner, TEMP_ROOT


class IOSDefaultGameTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_upstream()
        cls.files = {name: pinned("show", f"HEAD:{name}") for name, _, _ in default_game.EDITS}

    def setUp(self):
        TEMP_ROOT.mkdir(parents=True, exist_ok=True)
        work = TemporaryDirectory(dir=TEMP_ROOT)
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        for name, data in self.files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

    def package(self):
        return self.root / "scripts/ios/package-ipa.sh"

    def apply_renderer_package_edits(self):
        data = self.package().read_bytes()
        for name, anchor, replacement, _ in SIMPLE_EDITS:
            if name == "scripts/ios/package-ipa.sh":
                self.assertEqual(data.count(anchor), 1)
                data = data.replace(anchor, replacement)
        self.package().write_bytes(data)

    def test_device_default_composes_with_renderer_plist_and_signing(self):
        self.assertEqual(default_game.patch_tree(self.root), 10)
        self.apply_renderer_package_edits()
        first = self.package().read_bytes()
        self.package().write_bytes(self.files["scripts/ios/package-ipa.sh"])
        self.apply_renderer_package_edits()
        self.assertEqual(default_game.patch_tree(self.root), 1)
        self.assertEqual(self.package().read_bytes(), first)
        self.assertLess(first.index(b'sed "${PLIST_SED[@]}"'), first.index(b"Add :CSSourceDefaultGame"))
        self.assertLess(first.index(b"Add :CSSourceDefaultGame"), first.index(b"codesign --force"))
        self.assertIn(b'if [ "$GAME" = cstrike ]; then\n', first)
        for field in (b"CFBundleVersion", b"CFBundleShortVersionString"):
            self.assertLess(first.index(b"Set :" + field), first.index(b"codesign --force"))

    def test_default_is_after_argument_parsing_and_guarded_by_explicit_game(self):
        self.assertEqual(default_game.patch_tree(self.root), 10)
        source = (self.root / "launcher/launcher.cpp").read_bytes()
        start = source.index(b"CommandLine()->CreateCmdLine( argc, argv );")
        end = source.index(b"// No -dxlevel", start)
        block = source[start:end]
        self.assertIn(b'#ifdef IOS\n', block)
        self.assertIn(b'!CommandLine()->FindParm( "-game" )', block)
        self.assertIn(b'CommandLine()->AppendParm( "-game", "cstrike" );', block)
        dialog = (self.root / "launcher_main/ios/Launchdiag.m").read_bytes()
        self.assertIn(b'objectForInfoDictionaryKey:@"CSSourceDefaultGame"', dialog)
        self.assertIn(b'unsetenv("CSSOURCE_DEFAULT_GAME");', dialog)
        self.assertEqual(default_game.patch_tree(self.root), 0)

    def test_metal_texture_trace_is_opt_in_and_uses_the_data_container(self):
        default_game.patch_tree(self.root)
        source = (self.root / "launcher/launcher.cpp").read_bytes()
        start = source.index(b'const char *packagedGame')
        block = source[start:source.index(b"// No -dxlevel", start)]
        block = block.split(b'#if defined( D3D9METAL )\n', 1)[1].split(b'#endif', 1)[0]
        self.assertIn(b'FindParm( "-cssource-metal-texture-trace" )', block)
        self.assertIn(b'FindParm( "-cssource-metal-present-trace" )', block)
        self.assertIn(b'if ( textureTrace || presentTrace )', block)
        self.assertIn(b'getenv( "VALVE_GAME_PATH" )', block)
        self.assertIn(b'log.dir=%s/mtld3d-logs', block)
        self.assertIn(b'cssource::metal_texture=trace', block)
        self.assertIn(b'mtld3d::unix::present=trace', block)
        self.assertIn(b'cssource::metal_frame=trace', block)
        dialog = (self.root / "launcher_main/ios/Launchdiag.m").read_bytes()
        self.assertIn(b'UIWindow *launchWindow = IOS_PrepareView();', dialog)
        self.assertLess(dialog.index(b'[alert dismissWithClickedButtonIndex:button animated:NO]'),
                        dialog.index(b'launchWindow.hidden = YES;'))
        self.assertLess(dialog.index(b'[launchWindow release];'), dialog.index(b'szArgv = calloc('))

    def test_ios_metal_keeps_first_use_draws_without_requiring_trace(self):
        default_game.patch_tree(self.root)
        source = (self.root / "launcher/launcher.cpp").read_bytes()
        block = source.split(b'const char *packagedGame', 1)[1].split(b'// No -dxlevel', 1)[0]
        self.assertIn(b'#if defined( D3D9METAL )', block)
        config = block.index(b'options.Format( "shader.asyncCompile=false%s%s"')
        install = block.index(b'setenv( "MTLD3D_CONFIG", options.Get(), 1 );')
        trace = block.index(b'if ( textureTrace || presentTrace )')
        self.assertLess(config, install)
        self.assertLess(install, trace)
        self.assertIn(b'logConfig.Format( "%s;log.dir=%s/mtld3d-logs", options.Get(), docs );', block)

    def test_probe_uses_engine_search_paths_and_closes_the_handle(self):
        from make_ios_vpk_probe import SENTINEL_BYTES, SENTINEL_PATH

        self.assertEqual(default_game.patch_tree(self.root), 10)
        source = (self.root / "engine/common.cpp").read_bytes()
        self.assertLess(source.index(b"FileSystem_LoadSearchPaths( initInfo );"),
                        source.index(b'FindParm( "-cssource-vpk-probe" )'))
        self.assertIn(f'Open( "{SENTINEL_PATH}", "rb", "GAME" )'.encode(), source)
        self.assertIn(b", ".join(str(value).encode() for value in SENTINEL_BYTES), source)
        self.assertLess(source.index(b"Close( probe )"), source.index(b"CSSOURCE_VPK %s"))
        self.assertIn(b"CSSOURCE_VPK MISSING", source)
        self.assertIn(b"size == sizeof(expected) && read == sizeof(expected)", source)

    def test_argument_failure_stops_before_loading_the_engine(self):
        patch_reexec(self.root)
        patch_exit(self.root)
        self.assertEqual(default_game.patch_tree(self.root), 10)
        self.assertEqual(default_game.patch_tree(self.root), 0)
        main = (self.root / "launcher_main/main.cpp").read_bytes()
        start = main.index(b"argc = IOS_GetArgs(&argv);")
        end = main.index(b"void *launcher = dlopen( basePath", start)
        branch = main[start:end]
        self.assertIn(b"argc <= 0 || !argv", branch)
        self.assertIn(b"if ( !argv[i] )", branch)
        self.assertEqual(branch.count(b"exit( EXIT_FAILURE );"), 2)
        dialog = (self.root / "launcher_main/ios/Launchdiag.m").read_bytes()
        self.assertIn(b"szArgv[0] = strdup( IOS_GetExecDir() );", dialog)
        self.assertIn(b"*out = NULL;\n\treturn 0;", dialog)
        self.assertLess(dialog.index(b"fclose( settingsfile );"), dialog.index(b"[alert show]"))

    def test_game_module_logs_bracket_dlopen_and_preserve_error_handling(self):
        self.assertEqual(default_game.patch_tree(self.root), 10)
        source = (self.root / "tier1/interface.cpp").read_bytes()
        start = source.index(b"const bool logGameModule")
        trace = source[start:source.index(b"dlerror.return", start) + len(b"dlerror.return")]
        points = [b"dlopen.before", b"dlopen( str, dlopen_mode )", b"dlopen.return",
                  b"const char *pError = dlerror();", b"dlerror.return"]
        offsets = [trace.index(point) for point in points]
        self.assertEqual(offsets, sorted(offsets))
        self.assertEqual(trace.count(b"dlerror()"), 1)
        self.assertIn(b"!( flags & SYS_NOLOAD )", trace)
        logger = (self.root / "tier0/dbg.cpp").read_bytes()
        for field in (b"seq=%u", b"mono_ns=%llu", b"pid=%d", b"uuid=%s", b"op=%s"):
            self.assertIn(field, logger)
        self.assertIn(b"command.cmd == LC_UUID", logger)
        self.assertIn(b"fsync( fd );", logger)
        self.assertNotIn(b"IOS_ObserveGameClientImage", source)
        callback = logger.split(b"static void IOS_OnGameImageAdded", 1)[1].split(
            b"static void IOS_RegisterGameImageObserver", 1)[0]
        self.assertIn(b"load.cmd == LC_UUID", callback)
        self.assertIn(b"s_observedUUID[2*j] !=", callback)
        self.assertIn(b'"dyld.image.added"', callback)
        self.assertNotIn(b"_dyld_", callback)
        self.assertIn(b"_dyld_register_func_for_add_image( IOS_OnGameImageAdded )", logger)
        self.assertEqual(default_game.patch_tree(self.root), 0)

    def test_client_probe_stops_before_server_and_frame_loop(self):
        self.assertEqual(default_game.patch_tree(self.root), 10)
        source = (self.root / "engine/sys_dll2.cpp").read_bytes()
        probe, launch = source.split(b"static void IOS_ProbeClientModule()", 1)[1].split(
            b"int CEngineAPI::RunListenServer()", 1)
        def ordered(data, *markers):
            positions = [data.index(marker) for marker in markers]
            self.assertEqual(positions, sorted(positions))
        ordered(launch, b"if ( ModInit(", b"g_AppSystemFactory = modAppSystemGroup.GetFactory()",
                b'FindParm( "-cssource-client-probe" )', b"IOS_ProbeClientModule();", b"else",
                b"modAppSystemGroup.Run()", b"ModShutdown();", b"OnShutdown();")
        ordered(probe, b'FindParm( "-cssource-dyld-observer" )', b"probe.observer.before",
                b"IOS_ObserveGameClientImage();", b"probe.observer.return", b"\n\t}",
                b'LoadModule( "client", "GAMEBIN", false )', b"if ( !module )", b"dlsym.before", b"void *symbol = dlsym(",
                b"dlsym.return", b"const char *error = dlerror()", b"if ( error || !symbol )",
                b"factory.before", b"factory( versions[i], &status )", b"factory.return")
        self.assertIn(b"CLIENT_DLL_INTERFACE_VERSION, CLIENT_DLL_SHARED_APPSYSTEMS", probe)
        self.assertNotIn(b"ClientDLL_Init(", probe)
        touch = (self.root / "game/client/in_touch.cpp").read_bytes()
        ordered(touch, b"initializer.touch.begin", b"ConVar touch_enable_accel(",
                b"ConVar touch_sensitivity(", b"initializer.touch.end")

    def test_ios_native_gamebin_loads_only_from_app_bundle(self):
        self.assertEqual(default_game.patch_tree(self.root), 10)
        source = (self.root / "filesystem/basefilesystem.cpp").read_bytes()
        function = source.split(b"CSysModule *CBaseFileSystem::LoadModule(", 1)[1].split(
            b"void CBaseFileSystem::UnloadModule", 1)[0]
        selection = function.split(b"ParsePathID( pFileName, pPathID, tempPathID );\n\n", 1)[1].split(
            b"\n\tCUtlSymbol lookup", 1)[0]
        harness = rb'''
#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <strings.h>
#include <string>
#define DLL_EXT_STRING ".dylib"
#define Q_strcmp strcmp
#define Q_stricmp strcasecmp
#define Q_snprintf snprintf
static int handle;
static std::string requested;
static bool loadable = true;
static bool warned;
enum FileWarningLevel_t { FILESYSTEM_WARNING };
static int *Sys_LoadModule(const char *path) {
    assert(requested.empty());
    requested = path;
    return loadable ? &handle : nullptr;
}
// Unqualified lookup in the real LoadModule resolves the member Warning,
// which requires a severity even though the global Warning does not.
struct FileSystem {
    int *select(const char *pFileName, const char *pPathID);
    void Warning(FileWarningLevel_t level, const char *, ...) {
        assert(level == FILESYSTEM_WARNING);
        warned = true;
    }
};
int *FileSystem::select(const char *pFileName, const char *pPathID) {
''' + selection + rb'''
    return Sys_LoadModule("legacy");
}
static void check(const char *name, const char *id, const char *path, bool ok, bool expectWarning = false) {
    requested.clear();
    warned = false;
    assert((FileSystem().select(name, id) == &handle) == ok);
    assert(requested == path);
    assert(warned == expectWarning);
}
int main() {
    setenv("APP_LIB_PATH", "/private/Test App/SourceEngine.app", 1);
#if defined(IOS)
    check("client", "GAMEBIN", "/private/Test App/SourceEngine.app/libclient.dylib", true);
    check("client.dylib", "gamebin", "/private/Test App/SourceEngine.app/libclient.dylib", true);
    check("server", "GAMEBIN", "/private/Test App/SourceEngine.app/libserver.dylib", true);
    check("server.dylib", "GAMEBIN", "/private/Test App/SourceEngine.app/libserver.dylib", true);
    check("server.dylib", "GAME", "legacy", true);
    check("client", nullptr, "legacy", true);
    check("custom_shader", "GAMEBIN", "legacy", true);
    loadable = false;
    check("client", "GAMEBIN", "/private/Test App/SourceEngine.app/libclient.dylib", false);
    unsetenv("APP_LIB_PATH");
    check("client", "GAMEBIN", "", false, true);
    setenv("APP_LIB_PATH", "Documents/cstrike", 1);
    check("server", "GAMEBIN", "", false, true);
    const std::string oversized = "/" + std::string(1024, 'x');
    setenv("APP_LIB_PATH", oversized.c_str(), 1);
    check("client", "GAMEBIN", "", false, true);
#else
    check("client", "GAMEBIN", "legacy", true);
    check("server.dylib", "GAMEBIN", "legacy", true);
#endif
}
'''
        (self.root / "test.cpp").write_bytes(harness)
        runner = BashRunner.discover()
        self.assertIsNotNone(runner, "a POSIX shell is required for the routing test")
        directory = runner.path(self.root)
        script = self.root / "run.sh"
        script.write_text(
            f"set -eu\ncd {shlex.quote(directory)}\n"
            '"${CXX:-c++}" -std=c++11 -DIOS=1 test.cpp -o test-ios\n./test-ios\n'
            '"${CXX:-c++}" -std=c++11 test.cpp -o test-desktop\n./test-desktop\n',
            encoding="utf-8", newline="\n",
        )
        result = runner.run(script, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unknown_anchor_does_not_leave_a_partial_patch(self):
        name, anchor, _ = default_game.EDITS[-1]
        path = self.root / name
        path.write_bytes(path.read_bytes().replace(anchor, b""))
        with self.assertRaises(ValueError):
            default_game.patch_tree(self.root)
        for unmodified, _, _ in default_game.EDITS[:-1]:
            self.assertEqual((self.root / unmodified).read_bytes(), self.files[unmodified])
