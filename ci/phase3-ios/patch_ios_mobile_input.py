#!/usr/bin/env python3
"""Install the iPhone SDL-to-Source input bridge in a disposable pinned tree."""
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent / "mobile"


def apply(root: Path) -> None:
    changes = {}

    def edit(path: str, before: str, after: str) -> None:
        target = root / path
        original = changes.get(target, target.read_bytes())
        old, new = before.encode(), after.encode()
        if original.count(new) == 1:
            return
        if original.count(old) != 1:
            raise ValueError(f"{path}: expected exactly one input bridge anchor: {before!r}")
        changes[target] = original.replace(old, new, 1)

    marker = b"#define CSSOURCE_MOBILE_INPUT_PATCH 1\n"
    entry = root / "inputsystem/touch_sdl.cpp"
    if marker in entry.read_bytes():
        return

    def at_start(path, anchor, fragment):
        edit(path, anchor, anchor + "\n#if defined(IOS)\n" + fragment + "\n#endif")

    edit("public/inputsystem/InputEnums.h", "\tIE_FingerMotion,", "\tIE_FingerMotion,\n\tIE_CSSourceTouchReset,")
    edit("engine/sys_mainwind.cpp", "\tcase IE_FingerDown:",
         "\tcase IE_CSSourceTouchReset:\n\tcase IE_FingerDown:")
    sdl_manager = "appframework/sdlmgr.cpp"
    # SDL drives Source's menu cursor from touch, but a gameplay gesture must
    # not also press a mouse bind (usually +attack). Never drop the matching up.
    at_start(sdl_manager, "\t\t\tcase SDL_MOUSEBUTTONDOWN:\n\t\t\t{",
             "\t\t\t\tstatic bool touchMouseHeld = false;\n\t\t\t\tif (event.button.which == SDL_TOUCH_MOUSEID)\n\t\t\t\t{\n\t\t\t\t\tconst bool down = event.type == SDL_MOUSEBUTTONDOWN;\n\t\t\t\t\tif (down ? !m_bCursorVisible : !touchMouseHeld)\n\t\t\t\t\t\tbreak;\n\t\t\t\t\ttouchMouseHeld = down;\n\t\t\t\t}")
    at_start(sdl_manager, "\t\t\tcase SDL_MOUSEMOTION:\n\t\t\t{",
             "\t\t\t\tif (event.motion.which == SDL_TOUCH_MOUSEID && !m_bCursorVisible)\n\t\t\t\t\tbreak;")
    source = "inputsystem/touch_sdl.cpp"
    edit(source, '#include "SDL_touch.h"', '#include "SDL_touch.h"\n#if defined(IOS)\n#include <dlfcn.h>\n#include <mutex>\n#include "cssource_mobile_input.h"\n#endif')
    edit(source, 'struct FingerSlot {', '#if defined(IOS)\n#include "cssource_sdl_bridge.inc"\n#else\nstruct FingerSlot {')
    edit(source, 'void CInputSystem::InitializeTouch( void )', '#endif\n\nvoid CInputSystem::InitializeTouch( void )')
    edit(source, '\tm_bJoystickInitialized = true;\n\tSDL_AddEventWatch(TouchSDLWatcher, this);',
         '#if defined(IOS)\n\tcssourceFingerSlots.reset();\n\tcssourceTouchBuffer = cssource::TouchBuffer{};'
         '\n\tCSSourceConfigureResetEvent();\n\tm_bTouchInitialized = true;\n\tSDL_AddEventWatch(CSSourceTouchWatch, this);'
         '\n#else\n\tm_bJoystickInitialized = true;\n\tSDL_AddEventWatch(TouchSDLWatcher, this);\n#endif')
    edit(source, '\tSDL_DelEventWatch( TouchSDLWatcher, this );',
         '#if defined(IOS)\n\tSDL_DelEventWatch(CSSourceTouchWatch, this);\n#else\n\tSDL_DelEventWatch( TouchSDLWatcher, this );\n#endif')
    edit("inputsystem/inputsystem.h", "\tvoid InitializeTouch( void );", "\tvoid InitializeTouch( void );\n#if defined(IOS)\n\tvoid PollCSSourceTouch();\n#endif")
    at_start("inputsystem/inputsystem.cpp", "void CInputSystem::Shutdown()\n{", "\tShutdownTouch();")
    edit("inputsystem/inputsystem.cpp", "\t\tm_pLauncherMgr->PumpWindowsMessageLoop();\n\t// These are Carbon virtual key codes.",
         "\t\tm_pLauncherMgr->PumpWindowsMessageLoop();\n#if defined(IOS)\n\tPollCSSourceTouch();\n#endif\n\t// These are Carbon virtual key codes.")

    touch = "game/client/touch.cpp"
    edit("game/client/touch.h", "\tvoid ProcessEvent( touch_event_t *ev );",
         "\tvoid ProcessEvent( touch_event_t *ev );\n#if defined(IOS)\n\tvoid ResetCSSourceTouch();\n\tvoid ReleaseCSSourceButton(CTouchButton *button);\n\tfloat lastTouchX[10]{}, lastTouchY[10]{};\n#endif")
    edit(touch, '#include "touch.h"', '#include "touch.h"\n#if defined(IOS)\n#include "cstrike/c_cs_player.h"\n#include "cssource_mobile_input.h"\n#include "vgui_controls/Controls.h"\n#include "vgui_controls/Frame.h"\n#include "vgui_controls/PHandle.h"\n#include <dlfcn.h>\n#endif')
    edit(touch, "void CTouchControls::Paint()\n{", '#if defined(IOS)\n#include "cssource_touch_hud.inc"\n#endif\n\nvoid CTouchControls::Paint()\n{')
    at_start(touch, "void CTouchControls::Paint()\n{", "\tif (initialized)\n\t{\n\t\tPaintCSSourceControls();\n\t\treturn;\n\t}")
    edit(touch, "void CTouchControls::ProcessEvent(touch_event_t *ev)",
         '#if defined(IOS)\n#include "cssource_client_bridge.inc"\n#include "cssource_touch_settings.inc"\n#endif\n\nvoid CTouchControls::ProcessEvent(touch_event_t *ev)')
    at_start(touch, "void CTouchControls::ProcessEvent(touch_event_t *ev)\n{", """\tif (ev->fingerid < 0 || ev->fingerid >= ARRAYSIZE(lastTouchX))
\t\treturn;
\tconst auto area = CSSourceTouchSafeArea();
\tev->x = (ev->x - area.left) / area.width;
\tev->y = (ev->y - area.top) / area.height;
\tev->dx = ev->type == IE_FingerMotion ? ev->x - lastTouchX[ev->fingerid] : 0;
\tev->dy = ev->type == IE_FingerMotion ? ev->y - lastTouchY[ev->fingerid] : 0;
\tlastTouchX[ev->fingerid] = ev->x;
\tlastTouchY[ev->fingerid] = ev->y;
\tif (!touch_enable.GetBool())
\t\tResetCSSourceTouch();""")
    for anchor in ("void CTouchControls::LevelInit()\n{", "void CTouchControls::RemoveButtons()\n{",
                   "void CTouchControls::EnableTouchEdit(bool enable)\n{",
                   "void CTouchControls::HideButton(const char *name)\n{",
                   "void CTouchControls::SetCommand(const char *name, const char *cmd)\n{",
                   "void CTouchControls::SetFlags(const char *name, int flags)\n{",
                   "void CTouchControls::RemoveButton( const char *name )\n{"):
        at_start(touch, anchor, "\tResetCSSourceTouch();")
    edit(touch, "\tif( touch_enable.GetBool() && touch_draw.GetBool()", "#if defined(IOS)\n\tif (!touch_enable.GetBool() || CSSourceTouchUIVisible())\n\t{\n\t\tResetCSSourceTouch();\n\t\treturn;\n\t}\n#endif\n\tif( touch_enable.GetBool() && touch_draw.GetBool()")
    edit(touch, "\t\t\t\tforward = bound( -1, f, 1 );\n\t\t\t\tside = bound( -1, s, 1 );",
         "#if defined(IOS)\n\t\t\t\tconst auto stick = cssource::radialStick(s, f);\n\t\t\t\tforward = stick.forward;\n\t\t\t\tside = stick.side;\n#else\n\t\t\t\tforward = bound( -1, f, 1 );\n\t\t\t\tside = bound( -1, s, 1 );\n#endif")
    edit(touch, "\t\t\t\tbtn->finger = ev->fingerid;\n\t\t\t\tif( btn->type == touch_move  )",
         "#if defined(IOS)\n\t\t\t\tif (btn->finger >= 0)\n\t\t\t\t\tcontinue;\n#endif\n\t\t\t\tbtn->finger = ev->fingerid;\n\t\t\t\tif( btn->type == touch_move  )")
    edit(touch, "\t\t\t\telse\n\t\t\t\t\tengine->ClientCmd_Unrestricted( btn->command );",
         "\t\t\t\telse\n#if defined(IOS)\n\t\t\t\t\tCSSourcePressButton(btn);\n#else\n\t\t\t\t\tengine->ClientCmd_Unrestricted( btn->command );\n#endif")
    edit(touch, "\t\t\t\tbtn->finger = -1;\n\n\t\t\t\tif( btn->type == touch_move )", "#if defined(IOS)\n\t\t\t\tReleaseCSSourceButton(btn);\n#else\n\t\t\t\tbtn->finger = -1;\n#endif\n\n\t\t\t\tif( btn->type == touch_move )")
    edit(touch, "\t\t\t\telse if( btn->command[0] == '+' )\n\t\t\t\t{", "#if !defined(IOS)\n\t\t\t\telse if( btn->command[0] == '+' )\n\t\t\t\t{")
    edit(touch, "\t\t\t\t\tcmd[0] = '-';\n\t\t\t\t\tengine->ClientCmd_Unrestricted( cmd );\n\t\t\t\t}", "\t\t\t\t\tcmd[0] = '-';\n\t\t\t\t\tengine->ClientCmd_Unrestricted( cmd );\n\t\t\t\t}\n#endif")
    client = "game/client/cdll_client_int.cpp"
    at_start(client, "void CHLClient::IN_TouchEvent( int type, int fingerId, int x, int y )\n{", "\tif (type == IE_CSSourceTouchReset || CSSourceTouchUIVisible())\n\t{\n\t\tgTouch.ResetCSSourceTouch();\n\t\treturn;\n\t}")
    at_start(client, "void CHLClient::LevelShutdown( void )\n{", "\tCSSourceCloseSettings();\n\tgTouch.ResetCSSourceTouch();")
    edit(client, "\tif( type == IE_FingerMotion )\n\t\tinputsystem->GetTouchAccumulators( fingerId, ev.dx, ev.dy );", "#if !defined(IOS)\n\tif( type == IE_FingerMotion )\n\t\tinputsystem->GetTouchAccumulators( fingerId, ev.dx, ev.dy );\n#endif")
    edit(touch, "void CTouchControls::Init()\n{", "#if defined(IOS)\nstatic void CSSourceInstallCrouchCallback();\n#endif\n\nvoid CTouchControls::Init()\n{")
    edit(touch, "\tinitialized = true;\n}", "\tinitialized = true;\n#if defined(IOS)\n\tCSSourceInstallCrouchCallback();\n#endif\n}")
    at_start(touch, "void CTouchPanel::OnScreenSizeChanged(int iOldWide, int iOldTall)\n{", "\tgTouch.ResetCSSourceTouch();")
    for indent, anchor in (("\t\t", '\t\tAddButton( "look",'), ("\t", '\tAddButton( "look",')):
        # Match the whole line prefix so the one-tab site cannot match inside two tabs.
        edit(touch, "\n" + anchor,
             "\n#if defined(IOS)\n" + indent + "AddCSSourceDefaults();\n#else\n" + anchor)
    for indent in ("\t\t", "\t"):
        menu = indent + 'AddButton( "menu", "vgui/touch/menu", "gameui_activate", 0.000000, 0.00000, 0.080000, 0.142222, color );'
        edit(touch, "\n" + menu, "\n" + menu + "\n#endif")
    edit("game/client/touch.h", "class CTouchControls\n{", "class CCommand;\n\nclass CTouchControls\n{")
    edit("game/client/touch.h", "\tvoid ResetCSSourceTouch();", "\tvoid AddCSSourceDefaults();\n\tvoid PaintCSSourceControls();\n\tvoid ConfigureCSSourceButton(const CCommand &args);\n\tvoid ScaleCSSourceButtons(float scale);\n\tvoid ResetCSSourceTouch();")
    edit("game/client/touch.h", "extern CTouchControls gTouch;", "#if defined(IOS)\nbool CSSourceTouchUIVisible();\nvoid CSSourceCloseSettings();\n#endif\nextern CTouchControls gTouch;")
    look = "game/client/in_touch.cpp"
    edit(look, 'ConVar touch_reverse(', '#if defined(IOS)\nstatic ConVar cssource_touch_invert_x("cssource_touch_invert_x", "0", FCVAR_ARCHIVE);\nstatic ConVar cssource_touch_invert_y("cssource_touch_invert_y", "0", FCVAR_ARCHIVE);\n#endif\nConVar touch_reverse(')
    at_start(look, "void CInput::TouchScale( float &dx, float &dy )\n{", "\tif (cssource_touch_invert_x.GetBool()) dx = -dx;\n\tif (cssource_touch_invert_y.GetBool()) dy = -dy;")
    at_start(look, "void CInput::TouchMove( CUserCmd *cmd )\n{", "\tif (CSSourceTouchUIVisible())\n\t{\n\t\tgTouch.ResetCSSourceTouch();\n\t\treturn;\n\t}")
    edit(touch, '\nConVar touch_config_file( "touch_config_file", "touch.cfg", FCVAR_ARCHIVE, "current touch profile file" );',
         '\n#if defined(IOS)\nConVar touch_config_file( "touch_config_file", "touch_cssource.cfg", FCVAR_ARCHIVE, "current touch profile file" );\n#else\nConVar touch_config_file( "touch_config_file", "touch.cfg", FCVAR_ARCHIVE, "current touch profile file" );\n#endif')
    edit(touch, '\tif( !filesystem->FileExists(buf) )\n\t{', '\tif( IsIOS() || !filesystem->FileExists(buf) )\n\t{')
    edit(touch, '\tCreateAtlasTexture();\n\tm_flHideTouch = 0.f;', '\tif (!IsIOS())\n\t\tCreateAtlasTexture();\n\tm_flHideTouch = 0.f;')
    uikit = "thirdparty/SDL-src/src/video/uikit/SDL_uikitview.m"
    edit(uikit, '#include "SDL_uikitwindow.h"', '#include "SDL_uikitwindow.h"\n#include <stdint.h>\n#include <stdatomic.h>\n#include "cssource_safe_area.inc"')
    edit(uikit, '- (instancetype)initWithFrame:(CGRect)frame',
         '- (void)safeAreaInsetsDidChange\n{\n    [super safeAreaInsetsDidChange];\n    CSSourceUpdateSafeArea(self);\n}\n\n- (instancetype)initWithFrame:(CGRect)frame')
    edit(uikit, '- (void)touchesBegan:(NSSet *)touches withEvent:(UIEvent *)event\n{',
         '- (void)touchesBegan:(NSSet *)touches withEvent:(UIEvent *)event\n{\n    CSSourceUpdateSafeArea(self);')
    edit(uikit, '- (void)touchesCancelled:(NSSet *)touches withEvent:(UIEvent *)event\n{',
         '- (void)touchesCancelled:(NSSet *)touches withEvent:(UIEvent *)event\n{\n    CSSourceUIKitResetTouch();')
    # Claim exactly one non-movement action in overlapping custom layouts, then
    # allow the look region only when no button captured the gesture.
    edit(touch, "\tif( ev->type == IE_FingerDown )\n\t{\n\t\tfor( it = btns.begin();",
         "\tif( ev->type == IE_FingerDown )\n\t{\n#if defined(IOS)\n\t\tCTouchButton *lookCandidate = NULL;\n#endif\n\t\tfor( it = btns.begin();")
    edit(touch, "#if defined(IOS)\n\t\t\t\tif (btn->finger >= 0)",
         "#if defined(IOS)\n\t\t\t\tif (btn->type == touch_look)\n\t\t\t\t{\n\t\t\t\t\tlookCandidate = btn;\n\t\t\t\t\tcontinue;\n\t\t\t\t}\n\t\t\t\tif (btn->finger >= 0)")
    edit(touch, "\t\t\t\t\tCSSourcePressButton(btn);\n#else", "\t\t\t\t\tCSSourcePressButton(btn);\n\t\t\t\treturn;\n#else")
    edit(touch, "\t\t}\n\t}\n\telse if( ev->type == IE_FingerUp )\n\t{\n\t\tfor( it = btns.begin();",
         "\t\t}\n#if defined(IOS)\n\t\tif (lookCandidate && look_finger < 0)\n\t\t\tlookCandidate->finger = look_finger = ev->fingerid;\n#endif\n\t}\n\telse if( ev->type == IE_FingerUp )\n\t{\n\t\tfor( it = btns.begin();")
    edit(touch, '\t\t\t\t\t\tbtn->finger = move_finger;\n\t\t\t\t}', '\t\t\t\t\t\tbtn->finger = move_finger;\n#if defined(IOS)\n\t\t\t\t\treturn;\n#endif\n\t\t\t\t}')
    for target, name in {
        "inputsystem/cssource_mobile_input.h": "mobile_input.h",
        "game/client/cssource_mobile_input.h": "mobile_input.h",
        "inputsystem/cssource_sdl_bridge.inc": "sdl_bridge.inc",
        "game/client/cssource_client_bridge.inc": "client_bridge.inc",
        "game/client/cssource_touch_hud.inc": "touch_hud.inc",
        "game/client/cssource_touch_settings.inc": "touch_settings.inc",
        "thirdparty/SDL-src/src/video/uikit/cssource_safe_area.inc": "uikit_safe_area.inc",
    }.items():
        changes[root / target] = (HERE / name).read_bytes()
    changes[entry] = marker + changes[entry]
    for target, contents in changes.items():
        target.write_bytes(contents)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(f"usage: {sys.argv[0]} <disposable engine tree>")
    apply(Path(sys.argv[1]))
