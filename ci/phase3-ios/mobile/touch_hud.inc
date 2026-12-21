// SPDX-License-Identifier: Apache-2.0
namespace {
cssource::SafeArea CSSourceTouchSafeArea()
{
    using ReadArea = void (*)(float *);
    static const auto read = reinterpret_cast<ReadArea>(dlsym(RTLD_DEFAULT, "CSSourceReadSafeArea"));
    float bounds[4] = {0, 0, 1, 1};
    if (read)
        read(bounds);
    return cssource::normalizedSafeArea(bounds[0], bounds[1], bounds[2], bounds[3]);
}

const char *const cssourceIconNames[] = {
    "attack", "attack2", "reload", "scope", "zoom", "invprev", "invnext",
    "jump", "duck", "use", "menu", "buy", "edit", "close_edit", "perf"
};

bool CSSourceIcon(const char *name)
{
    for (const char *icon : cssourceIconNames)
        if (!Q_stricmp(name, icon)) return true;
    return false;
}

void CSSourceGlyph(vgui::ISurface *surface, const char *name, int x, int y, int r)
{
    const auto line = [&](int a, int b, int c, int d) {
        surface->DrawLine(x + a * r / 8, y + b * r / 8, x + c * r / 8, y + d * r / 8);
    };
    if (!Q_stricmp(name, "attack") || !Q_stricmp(name, "attack2") ||
        !Q_stricmp(name, "scope") || !Q_stricmp(name, "zoom"))
    {
        const bool scope = !Q_stricmp(name, "scope") || !Q_stricmp(name, "zoom");
        surface->DrawOutlinedCircle(x, y, scope ? 2 * r / 3 : r / 2, 24);
        line(-8, 0, -3, 0); line(3, 0, 8, 0); line(0, -8, 0, -3); line(0, 3, 0, 8);
        if (!Q_stricmp(name, "attack2")) { line(4, 4, 7, 7); line(7, 4, 4, 7); }
    }
    else if (!Q_stricmp(name, "reload"))
    {
        surface->DrawOutlinedCircle(x, y, 5 * r / 8, 20);
        line(5, -6, 7, -2); line(7, -2, 2, -2);
    }
    else if (!Q_stricmp(name, "invprev") || !Q_stricmp(name, "invnext") ||
             !Q_stricmp(name, "jump") || !Q_stricmp(name, "duck"))
    {
        const int up = !Q_stricmp(name, "invprev") || !Q_stricmp(name, "jump") ? -1 : 1;
        line(-6, -2 * up, 0, 4 * up); line(0, 4 * up, 6, -2 * up);
        if (!Q_stricmp(name, "jump") || !Q_stricmp(name, "duck")) { line(0, -5 * up, 0, 4 * up); }
    }
    else if (!Q_stricmp(name, "buy"))
    {
        line(-7, -6, -5, -6); line(-5, -6, -3, 2); line(-3, 2, 5, 2);
        line(-4, -3, 7, -3); line(7, -3, 5, 2); line(-3, 5, -2, 5); line(4, 5, 5, 5);
    }
    else if (!Q_stricmp(name, "use") || !Q_stricmp(name, "close_edit"))
    {
        line(-6, 0, 5, 0); line(0, -5, 5, 0); line(0, 5, 5, 0);
    }
    else if (!Q_stricmp(name, "perf"))
    {
        line(-7, 4, -3, 0); line(-3, 0, 0, 2); line(0, 2, 4, -5); line(4, -5, 7, -2);
    }
    else
    {
        line(-7, -4, 7, -4); line(-7, 0, 7, 0); line(-7, 4, 7, 4);
        if (!Q_stricmp(name, "edit")) { line(-3, -6, -3, -2); line(4, -2, 4, 2); line(0, 2, 0, 6); }
    }
}

ConVar cssource_touch_opacity("cssource_touch_opacity", "0.75", FCVAR_ARCHIVE,
                            "Mobile controls opacity", true, .15f, true, 1.f);
}

void CTouchControls::PaintCSSourceControls()
{
    auto *surface = vgui::surface();
    const auto area = CSSourceTouchSafeArea();
    for (auto it = btns.begin(); it != btns.end(); ++it)
    {
        const auto *button = *it;
        if (button->flags & TOUCH_FL_HIDE || (button->type != touch_move && !CSSourceIcon(button->name)))
            continue;
        const int x = int((area.left + area.width * (button->x1 + button->x2) / 2) * screen_w);
        const int y = int((area.top + area.height * (button->y1 + button->y2) / 2) * screen_h);
        const int radius = int(MIN((button->x2 - button->x1) * area.width * screen_w,
                                   (button->y2 - button->y1) * area.height * screen_h) / 2) - 2;
        if (radius < 8)
            continue;
        const int alpha = int(cssource_touch_opacity.GetFloat() * button->color.a);
        const int inset = radius * 7 / 10;
        surface->DrawSetColor(11, 15, 19, alpha);
        surface->DrawFilledRect(x - inset, y - inset, x + inset, y + inset);
        surface->DrawSetColor(242, 245, 246, button->finger >= 0 ? 255 : alpha);
        surface->DrawOutlinedCircle(x, y, radius, 32);
        if (button->type == touch_move)
        {
            const int knobX = x - int(side * inset);
            const int knobY = y - int(forward * inset);
            surface->DrawOutlinedCircle(knobX, knobY, radius / 3, 24);
        }
        else
            CSSourceGlyph(surface, button->name, x, y, radius * 2 / 3);
    }
}
