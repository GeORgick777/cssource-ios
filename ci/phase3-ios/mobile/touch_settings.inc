// SPDX-License-Identifier: Apache-2.0
namespace {
vgui::DHANDLE<vgui::Frame> cssourceSettings;

class CSSourceMobileSettings : public vgui::Frame
{
public:
    CSSourceMobileSettings() : vgui::Frame(nullptr, "CSSourceMobileSettings")
    {
        SetTitle("Mobile controls and performance", true);
        SetDeleteSelfOnClose(true);
        SetSizeable(false);
        SetMoveable(true);
        SetSize(478, 352);
        const char *entries[][2] = {
            {"Collection on/off", "collect"}, {"Overlay on/off", "cssource_perf overlay"},
            {"Graphs on/off", "cssource_perf graphs"}, {"Reset performance", "cssource_perf reset"},
            {"Crouch hold/toggle", "crouch"}, {"Invert horizontal", "invertx"},
            {"Invert vertical", "inverty"}, {"Layout editor", "touch_enableedit"},
            {"Restore layout", "touch_loaddefaults"}, {"Show/Hide Scope", "scope"},
            {"Show/Hide Buy", "buy"}, {"Show/Hide Alt fire", "attack2"},
            {"Yaw +", "yawup"}, {"Yaw -", "yawdown"},
            {"Pitch +", "pitchup"}, {"Pitch -", "pitchdown"},
            {"Opacity +", "alphaup"}, {"Opacity -", "alphadown"},
            {"Wider buttons", "scaleup"}, {"Narrower buttons", "scaledown"}
        };
        for (int i = 0; i < ARRAYSIZE(entries); ++i)
        {
            auto *button = new vgui::Button(this, entries[i][1], entries[i][0]);
            button->SetBounds(11 + (i % 2) * 231, 33 + (i / 2) * 30, 224, 27);
            button->SetCommand(entries[i][1]);
            button->AddActionSignalTarget(this);
        }
    }

    void OnCommand(const char *command) override
    {
        if (!Q_stricmp(command, "collect")) Toggle("cssource_perf_enable");
        else if (!Q_stricmp(command, "crouch")) Toggle("cssource_touch_crouch_toggle");
        else if (!Q_stricmp(command, "invertx")) Toggle("cssource_touch_invert_x");
        else if (!Q_stricmp(command, "inverty")) Toggle("cssource_touch_invert_y");
        else if (!Q_stricmp(command, "yawup")) Adjust("touch_yaw", 10, 10, 360);
        else if (!Q_stricmp(command, "yawdown")) Adjust("touch_yaw", -10, 10, 360);
        else if (!Q_stricmp(command, "pitchup")) Adjust("touch_pitch", 10, 10, 360);
        else if (!Q_stricmp(command, "pitchdown")) Adjust("touch_pitch", -10, 10, 360);
        else if (!Q_stricmp(command, "alphaup")) Adjust("cssource_touch_opacity", .1f, .15f, 1);
        else if (!Q_stricmp(command, "alphadown")) Adjust("cssource_touch_opacity", -.1f, .15f, 1);
        else if (!Q_stricmp(command, "scaleup")) gTouch.ScaleCSSourceButtons(1.1f);
        else if (!Q_stricmp(command, "scaledown")) gTouch.ScaleCSSourceButtons(.91f);
        else if (!Q_stricmp(command, "scope") || !Q_stricmp(command, "buy") || !Q_stricmp(command, "attack2"))
        {
            const auto *button = gTouch.FindButton(command);
            if (button)
            {
                if (button->flags & TOUCH_FL_HIDE) gTouch.ShowButton(command);
                else gTouch.HideButton(command);
                gTouch.WriteConfig();
            }
        }
        else if (!Q_strnicmp(command, "cssource_perf ", 14) || !Q_stricmp(command, "touch_loaddefaults"))
            engine->ClientCmd_Unrestricted(command);
        else if (!Q_stricmp(command, "touch_enableedit"))
        {
            Close();
            engine->ClientCmd_Unrestricted(command);
        }
        else vgui::Frame::OnCommand(command);
    }

private:
    static void Toggle(const char *name)
    {
        ConVarRef value(name);
        if (value.IsValid()) value.SetValue(!value.GetBool());
    }
    static void Adjust(const char *name, float step, float low, float high)
    {
        ConVarRef value(name);
        if (value.IsValid())
        {
            const float next = value.GetFloat() + step;
            value.SetValue(next < low ? low : next > high ? high : next);
        }
    }
};
} // namespace

bool CSSourceSettingsVisible()
{
    auto *frame = cssourceSettings.Get();
    return frame && frame->IsVisible();
}

CON_COMMAND(cssource_mobile_settings, "Open mobile input and performance settings")
{
    if (!cssourceSettings.Get())
        cssourceSettings = new CSSourceMobileSettings;
    gTouch.ResetCSSourceTouch();
    cssourceSettings->MoveToCenterOfScreen();
    cssourceSettings->Activate();
    cssourceSettings->MoveToFront();
}
