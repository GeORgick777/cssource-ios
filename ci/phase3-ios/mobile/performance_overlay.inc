// SPDX-License-Identifier: Apache-2.0
extern const cssource::Performance *CSSourcePerfOverlay(bool &graphs);
extern IMatSystemSurface *g_pMatSystemSurface;

static void CSSourceDrawPerformance(vgui::HFont font)
{
    bool graphs;
    const auto *perf = CSSourcePerfOverlay(graphs);
    if (!perf || !font || !g_pMatSystemSurface)
        return;
    int screenWidth, screenHeight;
    vgui::surface()->GetScreenSize(screenWidth, screenHeight);
    const int width = 298, x = MAX(8, (screenWidth - width) / 2), y = MAX(8, screenHeight / 26);
    vgui::surface()->DrawSetColor(16, 19, 21, 192);
    vgui::surface()->DrawFilledRect(x, y, x + width, y + (graphs ? 158 : 58));
    if (!perf->history.size())
    {
        g_pMatSystemSurface->DrawColoredText(font, x + 6, y + 6, 255, 255, 255, 255, "Performance: no samples");
        return;
    }
    const auto point = perf->history.at(perf->history.size() - 1);
    const int line = vgui::surface()->GetFontTall(font);
    g_pMatSystemSurface->DrawColoredText(font, x + 6, y + 4, 255, 255, 255, 255, "%.1f FPS / %.2f ms (peak %.1f)",
                    point.fps, point.meanFrameMs, perf->peakFrameMs);
    char cpu[24] = "--", memory[24] = "--";
    if (point.cpuPercent >= 0)
        Q_snprintf(cpu, sizeof cpu, "%.0f%%", point.cpuPercent);
    if (point.footprintMiB >= 0)
        Q_snprintf(memory, sizeof memory, "%.0f MiB", point.footprintMiB);
    g_pMatSystemSurface->DrawColoredText(font, x + 6, y + 4 + line, 255, 255, 255, 255, "CPU %s | Mem %s", cpu, memory);
    char gpu[30] = "GPU n/a";
    if (point.gpuWindowMs >= 0)
        Q_snprintf(gpu, sizeof gpu, "GPU %.1f ms/window", point.gpuWindowMs);
    g_pMatSystemSurface->DrawColoredText(font, x + 6, y + 4 + 2 * line, 206, 210, 213, 255,
                    "Render CPU %.1f ms | %s", point.renderCpuMs, gpu);
    if (!graphs || perf->history.size() < 2)
        return;
    struct Series {
        const char *label;
        double cssource::PerformancePoint::*value;
        double scale;
        int r, g, b;
    };
    const Series lines[] = {{"FPS", &cssource::PerformancePoint::fps, 120, 135, 214, 137},
                            {"ms", &cssource::PerformancePoint::meanFrameMs, 50, 252, 187, 100},
                            {"Mem", &cssource::PerformancePoint::footprintMiB, 2048, 131, 195, 252},
                            {"CPU", &cssource::PerformancePoint::cpuPercent, 400, 230, 145, 227}};
    for (int series = 0; series < ARRAYSIZE(lines); ++series)
    {
        const auto &item = lines[series];
        const int bottom = y + 79 + series * 24;
        g_pMatSystemSurface->DrawColoredText(font, x + 5, bottom - 18, item.r, item.g, item.b, 255, "%s", item.label);
        vgui::surface()->DrawSetColor(item.r, item.g, item.b, 240);
        for (size_t i = 1; i < perf->history.size(); ++i)
        {
            const double previous = perf->history.at(i - 1).*item.value;
            const double current = perf->history.at(i).*item.value;
            if (previous < 0 || current < 0)
                continue;
            const int left = x + width - 6 - 2 * int(perf->history.size() - i);
            const int a = bottom - int(19 * MIN(previous / item.scale, 1.0));
            const int b = bottom - int(19 * MIN(current / item.scale, 1.0));
            vgui::surface()->DrawLine(left - 2, a, left, b);
        }
    }
}
