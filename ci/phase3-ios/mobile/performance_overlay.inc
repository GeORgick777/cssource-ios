// SPDX-License-Identifier: Apache-2.0
extern cssource::PerformanceSettings CSSourcePerformanceSettings();
extern bool CSSourcePerformanceSnapshot(cssource::PerformanceSnapshot &snapshot);

namespace {
cssource::PerformanceSnapshot performanceUI;
double nextPerformanceUI = 0;
vgui::DHANDLE<vgui::Frame> performanceDashboard;
vgui::DHANDLE<vgui::Panel> performanceParent;

vgui::HFont performanceFont(vgui::Panel *panel)
{
    auto *scheme = vgui::scheme()->GetIScheme(panel->GetScheme());
    return scheme ? scheme->GetFont("DefaultFixedDropShadow", false) : 0;
}

void metric(char *out, size_t size, double value, const char *format = "%.2f")
{
    if (cssource::measured(value)) Q_snprintf(out, size, format, value);
    else Q_snprintf(out, size, "N/A");
}

void performanceText(vgui::HFont font, int x, int y, const char *label, double value, const char *units = "")
{
    char number[32];
    metric(number, sizeof number, value);
    g_pMatSystemSurface->DrawColoredText(font, x, y, 238, 244, 248, 255, "%s %s %s", label, number, units);
}

enum class Series { FPS, Frame, CPU, Resident, GPU, Render, Submit };
double performanceValue(const cssource::PerformancePoint &point, Series series)
{
    switch (series) {
        case Series::FPS: return point.fps;
        case Series::Frame: return point.frameMs;
        case Series::CPU: return point.system.cpuCorePercent;
        case Series::Resident: return point.system.residentMiB;
        case Series::GPU: return point.metal.gpuWindowMs;
        case Series::Render: return point.renderWallMs;
        case Series::Submit: return point.metal.cpuSubmitMs;
    }
    return cssource::unavailable;
}

void performanceGraph(vgui::HFont font, int x, int y, int width, int height,
                      Series series, const char *label, int duration)
{
    const auto &snapshot = performanceUI;
    double peak = 0;
    unsigned valid = 0;
    const double end = snapshot.count ? snapshot.points[snapshot.count - 1].timestamp : 0;
    for (size_t i = 0; i < snapshot.count; ++i) {
        if (end - snapshot.points[i].timestamp > duration) continue;
        const double value = performanceValue(snapshot.points[i], series);
        if (cssource::measured(value)) { peak = MAX(peak, value); ++valid; }
    }
    vgui::surface()->DrawSetColor(110, 124, 140, 120);
    vgui::surface()->DrawOutlinedRect(x, y, x + width, y + height);
    g_pMatSystemSurface->DrawColoredText(font, x + 4, y + 2, 185, 212, 237, 255, "%s", label);
    if (valid < 2) {
        g_pMatSystemSurface->DrawColoredText(font, x + 4, y + height / 2, 210, 210, 210, 255, "Collecting data / N/A");
        return;
    }
    peak = peak > 0 ? peak : 1;
    char scale[24];
    metric(scale, sizeof scale, peak);
    g_pMatSystemSurface->DrawColoredText(font, x + width - 66, y + 2, 190, 200, 210, 255, "%s", scale);
    vgui::surface()->DrawSetColor(110, 220, 185, 230);
    for (size_t i = 1; i < snapshot.count; ++i) {
        const auto &previous = snapshot.points[i - 1], &current = snapshot.points[i];
        if (end - previous.timestamp > duration || current.timestamp - previous.timestamp > 2.1) continue;
        const double a = performanceValue(previous, series), b = performanceValue(current, series);
        if (!cssource::measured(a) || !cssource::measured(b)) continue;
        const int x1 = x + int(width * (1 - (end - previous.timestamp) / duration));
        const int x2 = x + int(width * (1 - (end - current.timestamp) / duration));
        const int y1 = y + height - 2 - int((height - 21) * a / peak);
        const int y2 = y + height - 2 - int((height - 21) * b / peak);
        vgui::surface()->DrawLine(x1, y1, x2, y2);
    }
}

const char *performanceThermal(int value)
{
    static const char *const names[] = {"Nominal", "Fair", "Serious", "Critical"};
    return value >= 0 && value < 4 ? names[value] : "N/A";
}

class CSSourcePerformancePanel final : public vgui::Panel
{
public:
    explicit CSSourcePerformancePanel(vgui::Panel *parent) : Panel(parent, "CSSourcePerformance") {
        SetPaintBackgroundEnabled(false);
        SetMouseInputEnabled(false);
        SetKeyBoardInputEnabled(false);
        SetCursor(vgui::dc_none);
        SetZPos(151);
    }
    void Paint() override {
        const auto settings = CSSourcePerformanceSettings();
        if (!settings.overlay) return;
        const auto font = performanceFont(this);
        if (!font || !g_pMatSystemSurface) return;
        const int width = 330;
        int parentWidth, parentHeight;
        GetSize(parentWidth, parentHeight);
        const int x = settings.position == 1 ? 24 : settings.position == 2 ? MAX(24, parentWidth - width - 24) :
                                                              MAX(24, (parentWidth - width) / 2);
        const int y = settings.position == 0 ? 24 : MAX(24, parentHeight / 5);
        const int height = settings.expanded ? (settings.graphs ? 395 : 220) : settings.graphs ? 192 : 108;
        vgui::surface()->DrawSetColor(12, 16, 20, 200);
        vgui::surface()->DrawFilledRect(x, y, x + width, y + height);
        if (!settings.enabled || !performanceUI.frames.frames) {
            g_pMatSystemSurface->DrawColoredText(font,x+8,y+8,240,240,240,255,"%s",settings.enabled ? "Collecting data..." : "Monitoring disabled");
            return;
        }
        performanceText(font,x+8,y+6,"FPS",performanceUI.frames.fps);
        performanceText(font,x+170,y+6,"Frame",performanceUI.frames.frameMs,"ms");
        performanceText(font,x+8,y+24,"CPU",performanceUI.latest.system.cpuCorePercent,"% / core");
        performanceText(font,x+8,y+42,"Resident",performanceUI.latest.system.residentMiB,"MiB");
        performanceText(font,x+8,y+60,"GPU buffers",performanceUI.latest.metal.gpuWindowMs,"ms/window");
        if (settings.thermal)
            g_pMatSystemSurface->DrawColoredText(font,x+8,y+78,240,240,240,255,"Thermal: %s",performanceThermal(performanceUI.latest.system.thermal));
        if (!settings.expanded) {
            if (settings.graphs) performanceGraph(font,x+8,y+108,310,70,Series::FPS,"FPS",settings.historySeconds);
            return;
        }
        performanceText(font,x+8,y+100,"Average FPS",performanceUI.frames.averageFps);
        performanceText(font,x+8,y+118,"1% low",performanceUI.frames.low1,"FPS");
        performanceText(font,x+8,y+136,"0.1% low",performanceUI.frames.low01,"FPS");
        performanceText(font,x+8,y+154,"Frame P99",performanceUI.frames.p99,"ms");
        performanceText(font,x+8,y+172,"Render CPU wall",performanceUI.latest.renderWallMs,"ms");
        performanceText(font,x+8,y+190,"Footprint",performanceUI.latest.system.footprintMiB,"MiB");
        if (settings.graphs) {
            performanceGraph(font,x+8,y+220,310,75,Series::FPS,"FPS",settings.historySeconds);
            performanceGraph(font,x+8,y+305,310,75,Series::Frame,"Frame ms",settings.historySeconds);
        }
    }
};

class CSSourcePerformanceDashboard final : public vgui::Frame
{
public:
    explicit CSSourcePerformanceDashboard(vgui::Panel *parent) : Frame(parent, "CSSourcePerfDashboard") {
        SetTitle("Performance Dashboard", true);
        SetSize(910, 600);
        SetSizeable(false);
        SetDeleteSelfOnClose(true);
        const char *const controls[][2] = {
            {"Monitor on/off","monitor"},{"Overlay","overlay"},{"Graphs","graphs"},{"Detailed","detailed"},
            {"Thermal","thermal"},{"Compact/Expanded","expanded"},{"30 seconds","range 30"},{"60 seconds","range 60"},
            {"5 minutes","range 300"},{"500 ms","interval 500"},{"750 ms","interval 750"},{"1000 ms","interval 1000"},
            {"Reset statistics","reset"},{"Clear history","clear"},{"Record start","record start"},{"Record stop","record stop"},
            {"Export CSV","export"},{"Overlay top","position top"},{"Overlay left","position left"},{"Overlay right","position right"},
            {"Render / commit graph","rendergraph"}
        };
        for (int i = 0; i < ARRAYSIZE(controls); ++i) {
            auto *button = new vgui::Button(this, controls[i][1], controls[i][0]);
            button->SetBounds(i == 20 ? 715 : 10 + (i % 5) * 178, i == 20 ? 527 : 31 + (i / 5) * 27, 171, 24);
            button->SetCommand(controls[i][1]);
            button->AddActionSignalTarget(this);
        }
    }
    void OnCommand(const char *command) override {
        if (!Q_stricmp(command,"Close")) { Frame::OnCommand(command); return; }
        if (!Q_stricmp(command,"rendergraph")) { showSubmit_ = !showSubmit_; return; }
        const char *action = command;
        if (!Q_stricmp(command,"monitor")) action = CSSourcePerformanceSettings().enabled ? "off" : "on";
        Cbuf_AddText(CFmtStr("cssource_perf %s\n",action));
    }
    void Paint() override {
        Frame::Paint();
        const auto font = performanceFont(this);
        if (!font || !g_pMatSystemSurface) return;
        const auto &s = performanceUI;
        const auto settings = CSSourcePerformanceSettings();
        g_pMatSystemSurface->DrawColoredText(font,12,145,220,230,245,255,"Monitor %s | overlay %s | graphs %s | detailed %s | recording %s | %d s / %d ms",
            settings.enabled?"on":"off",settings.overlay?"on":"off",settings.graphs?"on":"off",settings.detailed?"on":"off",s.recording?"on":"off",settings.historySeconds,settings.intervalMs);
        performanceText(font,12,168,"FPS",s.frames.fps); performanceText(font,230,168,"Average",s.frames.averageFps);
        performanceText(font,450,168,"1% low",s.frames.low1); performanceText(font,675,168,"0.1% low",s.frames.low01);
        performanceText(font,12,188,"Frame",s.frames.frameMs,"ms"); performanceText(font,230,188,"Mean",s.frames.meanMs,"ms");
        performanceText(font,450,188,"P95",s.frames.p95,"ms"); performanceText(font,675,188,"P99",s.frames.p99,"ms");
        performanceText(font,12,208,"Min",s.frames.minMs,"ms"); performanceText(font,230,208,"Max",s.frames.maxMs,"ms");
        performanceText(font,450,208,"FPS min",s.frames.minFps); performanceText(font,675,208,"FPS max",s.frames.maxFps);
        performanceText(font,12,228,"CPU/core",s.latest.system.cpuCorePercent,"%"); performanceText(font,230,228,"CPU/capacity",s.latest.system.cpuCapacityPercent,"%");
        performanceText(font,450,228,"User",s.latest.system.userSeconds,"s"); performanceText(font,675,228,"System",s.latest.system.systemSeconds,"s");
        performanceText(font,12,248,"Resident",s.latest.system.residentMiB,"MiB"); performanceText(font,230,248,"Resident peak",s.latest.system.residentPeakMiB,"MiB");
        performanceText(font,450,248,"Footprint",s.latest.system.footprintMiB,"MiB"); performanceText(font,675,248,"Virtual",s.latest.system.virtualMiB,"MiB");
        performanceText(font,12,268,"GPU buffers",s.latest.metal.gpuWindowMs,"ms/window"); performanceText(font,230,268,"Render CPU",s.latest.renderWallMs,"ms");
        performanceText(font,450,268,"commit CPU",s.latest.metal.cpuSubmitMs,"ms/window"); performanceText(font,675,268,"Shown callbacks",s.latest.metal.displayed);
        int screenWidth, screenHeight;
        vgui::surface()->GetScreenSize(screenWidth,screenHeight);
        g_pMatSystemSurface->DrawColoredText(font,12,290,230,235,240,255,"Thermal %s | D3D9Metal | VGUI %dx%d | measured %.1fs | lost samples %llu | GPU utilization N/A",
            settings.thermal ? performanceThermal(s.latest.system.thermal) : "hidden",screenWidth,screenHeight,s.frames.elapsed,(unsigned long long)s.dropped);
        if (settings.graphs) {
            performanceGraph(font,12,315,286,78,Series::FPS,"FPS",settings.historySeconds);
            performanceGraph(font,310,315,286,78,Series::Frame,"Frame ms",settings.historySeconds);
            performanceGraph(font,608,315,286,78,Series::CPU,"CPU / core %",settings.historySeconds);
            performanceGraph(font,12,402,286,78,Series::Resident,"Resident MiB",settings.historySeconds);
            performanceGraph(font,310,402,286,78,Series::GPU,"GPU ms/window",settings.historySeconds);
            performanceGraph(font,608,402,286,78,showSubmit_ ? Series::Submit : Series::Render,
                             showSubmit_ ? "commit CPU ms/window" : "render CPU wall ms",settings.historySeconds);
        }
        performanceText(font,12,490,"Footprint peak",s.peakFootprint,"MiB");
        // Memory deltas may be negative, unlike unavailable absolute metrics.
        char delta30[24] = "N/A", delta300[24] = "N/A";
        if (s.haveDelta30) Q_snprintf(delta30,sizeof delta30,"%+.1f MiB",s.delta30);
        if (s.haveDelta300) Q_snprintf(delta300,sizeof delta300,"%+.1f MiB",s.delta300);
        g_pMatSystemSurface->DrawColoredText(font,310,490,220,230,240,255,"Footprint change 30s: %s / 5min: %s",delta30,delta300);
        performanceText(font,12,510,"Threads",s.latest.system.threads);
        performanceText(font,310,510,"Physical device memory",s.physicalMiB,"MiB");
        performanceText(font,608,510,"Map load",s.latest.mapLoadSeconds,"s");
        g_pMatSystemSurface->DrawColoredText(font,12,536,180,220,255,255,"%s",s.notice[0]?s.notice:"Collecting data; CSV export: Files > SourceEngine > Performance");
        g_pMatSystemSurface->DrawColoredText(font,12,557,195,200,210,255,"Percentiles: latest <=8192 intervals; low FPS requires >=100 / >=1000 intervals. GPU time is not display FPS.");
    }
private:
    bool showSubmit_ = false;
};
} // namespace

void CSSourceUpdatePerformancePanels(vgui::Panel *parent)
{
    performanceParent = parent;
    const auto settings = CSSourcePerformanceSettings();
    static vgui::DHANDLE<CSSourcePerformancePanel> overlay;
    if (!overlay.Get() && settings.overlay) overlay = new CSSourcePerformancePanel(parent);
    int width,height;
    parent->GetSize(width,height);
    if (overlay.Get()) { overlay->SetVisible(settings.overlay); overlay->SetBounds(0,0,width,height); }
    const double now = Plat_FloatTime();
    if ((settings.overlay || (performanceDashboard.Get() && performanceDashboard->IsVisible())) && now >= nextPerformanceUI) {
        CSSourcePerformanceSnapshot(performanceUI);
        nextPerformanceUI = now + .25;
    }
}

CON_COMMAND(cssource_perf_dashboard, "Open performance settings, history and recording")
{
    if (!performanceParent.Get()) { Warning("Performance UI is not initialized\n"); return; }
    if (!performanceDashboard.Get()) performanceDashboard = new CSSourcePerformanceDashboard(performanceParent.Get());
    performanceDashboard->MoveToCenterOfScreen();
    performanceDashboard->DoModal();
    performanceDashboard->MoveToFront();
}
