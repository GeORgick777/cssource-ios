// SPDX-License-Identifier: Apache-2.0
static cssource::CrouchLatch cssourceCrouch;
static ConVar cssource_touch_crouch_toggle("cssource_touch_crouch_toggle", "0", FCVAR_ARCHIVE);

void CTouchControls::ReleaseCSSourceButton(CTouchButton *button)
{
    if (button->finger >= 0 && button->type != touch_move && button->type != touch_look &&
        button->command[0] == '+' && Q_stricmp(button->command, "+zoom") &&
        !(cssource_touch_crouch_toggle.GetBool() && !Q_stricmp(button->command, "+duck")))
    {
        char release[sizeof(button->command) + 8];
        Q_snprintf(release, sizeof(release), "-%s %d", button->command + 1, cssource::mobileButtonSource);
        engine->ClientCmd_Unrestricted(release);
    }
    button->finger = -1;
}

static void CSSourcePressButton(CTouchButton *button)
{
    if (!Q_stricmp(button->command, "cssource_scope") || !Q_stricmp(button->command, "+zoom"))
    {
        auto *player = C_BasePlayer::GetLocalPlayer();
        auto *weapon = player ? player->GetActiveWeapon() : NULL;
        if (!weapon)
            return;
        const char *name = weapon->GetClassname();
        // CS:S changes optical zoom in SecondaryAttack, not IN_ZOOM.
        if (!Q_stricmp(name, "weapon_awp") || !Q_stricmp(name, "weapon_scout") ||
            !Q_stricmp(name, "weapon_g3sg1") || !Q_stricmp(name, "weapon_sg550") ||
            !Q_stricmp(name, "weapon_aug") || !Q_stricmp(name, "weapon_sg552"))
            engine->ClientCmd_Unrestricted("+attack2 -3; -attack2 -3");
        return;
    }
    if (cssource_touch_crouch_toggle.GetBool() && !Q_stricmp(button->command, "+duck"))
    {
        char command[32];
        Q_snprintf(command, sizeof(command), "%sduck %d", cssourceCrouch.pressed() ? "+" : "-", cssource::mobileButtonSource);
        engine->ClientCmd_Unrestricted(command);
        return;
    }
    if (button->command[0] == '+')
    {
        char press[sizeof(button->command) + 8];
        Q_snprintf(press, sizeof(press), "%s %d", button->command, cssource::mobileButtonSource);
        engine->ClientCmd_Unrestricted(press);
    }
    else
        engine->ClientCmd_Unrestricted(button->command);
}

static void CSSourceCrouchModeChanged(IConVar *, const char *, float)
{
    // The cvar has its new value already. Release a hold-mode press as well.
    engine->ClientCmd_Unrestricted("-duck -2");
    gTouch.ResetCSSourceTouch();
}

static void CSSourceInstallCrouchCallback()
{
    static bool installed = false;
    if (!installed)
    {
        cssource_touch_crouch_toggle.InstallChangeCallback(CSSourceCrouchModeChanged);
        installed = true;
    }
}

void CTouchControls::AddCSSourceDefaults()
{
    const rgba_t color(255, 255, 255, 155);
    AddButton("move", "", "_move", .025f, .52f, .31f, .96f, color, 0, 0, 0);
    AddButton("look", "", "_look", .34f, 0, 1, 1, color, 0, 0, 0);
    AddButton("menu", "vgui/touch/menu", "gameui_activate", .025f, .045f, .105f, .19f, color, 0, 0, 0);
    AddButton("buy", "vgui/touch/buy", "buymenu", .12f, .045f, .20f, .19f, color, 0, 0, 0);
    AddButton("edit", "vgui/touch/settings", "cssource_mobile_settings", .215f, .045f, .295f, .19f, color, 0, 0, 0);
    AddButton("perf", "", "cssource_perf overlay", .215f, .23f, .295f, .38f, color, 0, 0, 0);
    AddButton("invprev", "vgui/touch/prev_weap", "invprev", .025f, .23f, .105f, .38f, color, 0, 0, 0);
    AddButton("invnext", "vgui/touch/next_weap", "invnext", .12f, .23f, .20f, .38f, color, 0, 0, 0);
    AddButton("reload", "vgui/touch/reload", "+reload", .77f, .72f, .85f, .88f, color, 0, 0, 0);
    AddButton("attack", "vgui/touch/shoot", "+attack", .87f, .49f, .97f, .68f, color, 0, 0, 0);
    AddButton("attack2", "vgui/touch/shoot_alt", "+attack2", .87f, .29f, .95f, .45f, color, 0, 0, 0);
    AddButton("scope", "vgui/touch/zoom", "cssource_scope", .77f, .29f, .85f, .45f, color, 0, 0, 0);
    AddButton("jump", "vgui/touch/jump", "+jump", .87f, .72f, .95f, .88f, color, 0, 0, 0);
    AddButton("duck", "vgui/touch/crouch", "+duck", .67f, .72f, .75f, .88f, color, 0, 0, 0);
    AddButton("use", "vgui/touch/use", "+use", .87f, .09f, .95f, .25f, color, 0, 0, 0);
}

void CTouchControls::ConfigureCSSourceButton(const CCommand &args)
{
    auto *button = FindButton(args.Arg(1));
    if (!button || args.ArgC() != 6)
    {
        Msg("Usage: cssource_touch_rect <name> <x> <y> <width> <height> (0..1)\n");
        return;
    }
    const float x = Q_atof(args[2]), y = Q_atof(args[3]);
    const float width = Q_atof(args[4]), height = Q_atof(args[5]);
    if (!(x >= 0 && y >= 0 && width >= .035f && height >= .055f && x + width <= 1 && y + height <= 1))
    {
        Warning("Invalid touch rectangle\n");
        return;
    }
    ResetCSSourceTouch();
    button->x1 = x;
    button->x2 = x + width;
    button->y1 = y;
    button->y2 = y + height;
    WriteConfig();
}

CON_COMMAND(cssource_touch_rect, "Move and size an existing touch control")
{
    gTouch.ConfigureCSSourceButton(args);
}

void CTouchControls::ScaleCSSourceButtons(float scale)
{
    ResetCSSourceTouch();
    for (auto it = btns.begin(); it != btns.end(); ++it)
    {
        auto *button = *it;
        if (button->type == touch_look)
            continue;
        const float x = (button->x1 + button->x2) / 2;
        const float y = (button->y1 + button->y2) / 2;
        const float w = (button->x2 - button->x1) * scale / 2;
        const float h = (button->y2 - button->y1) * scale / 2;
        if (w >= .0175f && h >= .0275f && x >= w && y >= h && x + w <= 1 && y + h <= 1)
        {
            button->x1 = x - w; button->x2 = x + w;
            button->y1 = y - h; button->y2 = y + h;
        }
    }
    WriteConfig();
}

void CTouchControls::ResetCSSourceTouch()
{
    if (!initialized)
        return;
    if (state != state_edit)
    {
        for (auto it = btns.begin(); it != btns.end(); ++it)
            ReleaseCSSourceButton(*it);
    }
    if (cssourceCrouch.reset())
        engine->ClientCmd_Unrestricted("-duck -2");
    move_finger = look_finger = resize_finger = -1;
    selection = NULL;
    forward = side = yaw = pitch = 0;
    m_flPreviousYaw = m_flPreviousPitch = 0;
}
