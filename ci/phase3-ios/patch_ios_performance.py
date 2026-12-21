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
        "materialsystem/shaderapidx9/d3d9metal/host.cpp": (
            (b'bool D3D9Metal_InitHost( void )\n', b'''extern "C" void CSSourceMetalCollect(unsigned enabled);
extern "C" unsigned long long CSSourceMetalTakeNanos();

// Keep the Rust entry points from the static archive in the shader module.
extern "C" __attribute__((visibility("default")))
unsigned long long CSSourceMetalPerf(unsigned command)
{
    if (command == 2)
        return CSSourceMetalTakeNanos();
    CSSourceMetalCollect(command);
    return 0;
}

bool D3D9Metal_InitHost( void )
'''),
        ),
        "engine/vgui_baseui_interface.cpp": (
            (b'#include <vgui_controls/Panel.h>', b'''#include <vgui_controls/Panel.h>
#if defined(IOS) && !defined(SWDS)
#include "VGuiMatSurface/IMatSystemSurface.h"
#include "vgui/IScheme.h"
#include "vgui_controls/PHandle.h"
#include "cssource_performance.h"
#endif'''),
            (b"void CEngineVGui::Paint( PaintMode_t mode )", b"""#if defined(IOS) && !defined(SWDS)
#include "cssource_performance_overlay.inc"
extern bool CSSourcePerfOverlayVisible();

class CSSourcePerfPanel : public vgui::Panel
{
public:
    explicit CSSourcePerfPanel(vgui::Panel *parent) : vgui::Panel(parent, "CSSourcePerformance")
    {
        SetMouseInputEnabled(false);
        SetKeyBoardInputEnabled(false);
        SetPaintBackgroundEnabled(false);
        SetZPos(151);
        SetVisible(false);
    }
    void Paint() override
    {
        auto *scheme = vgui::scheme()->GetIScheme(GetScheme());
        if (scheme)
            CSSourceDrawPerformance(scheme->GetFont("DefaultFixedDropShadow", false));
    }
};
#endif

void CEngineVGui::Paint( PaintMode_t mode )"""),
            (b"\tpanel->Repaint();", b"""#if defined(IOS) && !defined(SWDS)
\tstatic vgui::DHANDLE<CSSourcePerfPanel> perfPanel;
\tif (!perfPanel.Get() && CSSourcePerfOverlayVisible())
\t\tperfPanel = new CSSourcePerfPanel(panel);
\tif (auto *overlay = perfPanel.Get())
\t{
\t\toverlay->SetVisible(CSSourcePerfOverlayVisible());
\t\tint width, height;
\t\tpanel->GetSize(width, height);
\t\toverlay->SetBounds(0, 0, width, height);
\t}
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
    includes = b'#if defined(IOS) && !defined(SWDS)\n#include <dlfcn.h>\n#include <mach/mach.h>\n#include <sys/resource.h>\n#include "cssource_performance.h"\n#endif\n\n'
    if includes not in host_source:
        files[host] = includes + host_source
    for name in ("performance.h", "performance_engine.inc", "performance_overlay.inc"):
        files[root / "engine" / f"cssource_{name}"] = (ASSETS / name).read_bytes()
    for target, contents in files.items():
        target.write_bytes(contents)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(f"usage: {sys.argv[0]} <disposable engine tree>")
    apply(Path(sys.argv[1]))
