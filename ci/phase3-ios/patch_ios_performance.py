#!/usr/bin/env python3
"""Install the engine-thread performance collector and passive VGUI overlay."""
from pathlib import Path
import sys


ASSETS = Path(__file__).resolve().parent / "mobile"


def apply(root: Path) -> None:
    edits = {
        "launcher_main/ios/Launchdiag.m": (
            (b'#include <limits.h>', b'#include <limits.h>\n#include "cssource_launcher_performance.inc"'),
            (b'[argstitle setText:@"Command-line arguments:"];',
             b'[argstitle setText:@"Launch arguments; perf on"];'),
            (b'NSArray *argv = [ args.text componentsSeparatedByString:@" " ];',
             b'NSArray *argv = CSSourceLauncherArguments(args.text);'),
        ),
        "thirdparty/SDL-src/src/video/uikit/SDL_uikitview.m": (
            (b'#include "cssource_safe_area.inc"', b'#include "cssource_safe_area.inc"\n#include "cssource_performance_apple.inc"'),
        ),
        "game/client/cssource_touch_settings.inc": (
            (b'{"Reset performance", "cssource_perf reset"}', b'{"Performance Dashboard", "cssource_perf_dashboard"}'),
            (b'        else if (!Q_strnicmp(command, "cssource_perf ", 14)', b'''        else if (!Q_stricmp(command, "cssource_perf_dashboard"))
        {
            Close();
            engine->ClientCmd_Unrestricted(command);
        }
        else if (!Q_strnicmp(command, "cssource_perf ", 14)'''),
        ),
        "engine/host.cpp": (
            (b'#include "sys_mainwind.h"', b'''#include "sys_mainwind.h"
#if defined(IOS) && !defined(SWDS)
#include "igame.h"
#endif'''),
            (b"void _Host_RunFrame_Render()\n", b"""#if defined(IOS) && !defined(SWDS)
#include "cssource_performance_engine.inc"
#endif

void _Host_RunFrame_Render()
"""),
            (b"\t\t\t_Host_RunFrame_Render();", b"""#if defined(IOS) && !defined(SWDS)
\t\t\tCSSourcePerfRender(_Host_RunFrame_Render);
#else
\t\t\t_Host_RunFrame_Render();
#endif"""),
        ),
        "engine/sys_mainwind.cpp": (
            (b'void CGame::AppActivate( bool fActive )\n{', b'''#if defined(IOS) && !defined(SWDS)
extern void CSSourcePerformanceInactive();
#endif

void CGame::AppActivate( bool fActive )
{
#if defined(IOS) && !defined(SWDS)
    if (!fActive) CSSourcePerformanceInactive();
#endif'''),
        ),
        "materialsystem/shaderapidx9/d3d9metal/host.cpp": (
            (b'bool D3D9Metal_InitHost( void )\n', b'''extern "C" void CSSourceMetalCollect(unsigned enabled);
extern "C" unsigned long long CSSourceMetalTakeMetric(unsigned metric);

// Keep the Rust entry points from the static archive in the shader module.
extern "C" __attribute__((visibility("default")))
unsigned long long CSSourceMetalPerf(unsigned command)
{
    if (command >= 2)
        return CSSourceMetalTakeMetric(command);
    CSSourceMetalCollect(command);
    return 0;
}

bool D3D9Metal_InitHost( void )
'''),
        ),
        "engine/vgui_baseui_interface.cpp": (
            (b'#include <vgui_controls/Panel.h>', b'''#include <vgui_controls/Panel.h>
#if defined(IOS) && !defined(SWDS)
#include <dlfcn.h>
#include "VGuiMatSurface/IMatSystemSurface.h"
#include "vgui/IScheme.h"
#include "vgui_controls/PHandle.h"
#include "vgui_controls/Frame.h"
#include "vgui_controls/Button.h"
#include "cssource_performance.h"
#include "cssource_performance_worker.h"
#endif'''),
            (b"void CEngineVGui::Paint( PaintMode_t mode )", b"""#if defined(IOS) && !defined(SWDS)
#include "cssource_performance_overlay.inc"
#endif

void CEngineVGui::Paint( PaintMode_t mode )"""),
            (b"\tpanel->Repaint();", b"""#if defined(IOS) && !defined(SWDS)
\tCSSourceUpdatePerformancePanels(panel);
#endif
\tpanel->Repaint();"""),
        ),
    }
    files = {}
    for path, replacements in edits.items():
        target = root / path
        source = target.read_bytes()
        for original, replacement in replacements:
            if source.count(replacement) == 1:
                continue
            if source.count(original) != 1:
                raise ValueError(f"{path}: missing or ambiguous performance anchor: {original!r}")
            source = source.replace(original, replacement, 1)
        files[target] = source
    files[root / "launcher_main/ios/cssource_launcher_performance.inc"] = (
        ASSETS / "launcher_performance.inc"
    ).read_bytes()
    host = root / "engine/host.cpp"
    host_source = files[host]
    includes = b'''#if defined(IOS) && !defined(SWDS)
#include <dlfcn.h>
#include <mach/mach.h>
#include <mach/mach_time.h>
#include <sys/resource.h>
#include <sys/stat.h>
#include <sys/sysctl.h>
#include <unistd.h>
#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <ctime>
#include <sstream>
#include "cssource_performance.h"
#include "cssource_performance_worker.h"
#include "cssource_performance_csv.h"
#endif

'''
    if includes not in host_source:
        files[host] = includes + host_source
    files[root / "thirdparty/SDL-src/src/video/uikit/cssource_performance_apple.inc"] = (
        ASSETS / "performance_apple.inc"
    ).read_bytes()
    for name in ("performance.h", "performance_worker.h", "performance_csv.h", "performance_engine.inc", "performance_overlay.inc"):
        files[root / "engine" / f"cssource_{name}"] = (ASSETS / name).read_bytes()
    for target, contents in files.items():
        target.write_bytes(contents)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(f"usage: {sys.argv[0]} <disposable engine tree>")
    apply(Path(sys.argv[1]))
