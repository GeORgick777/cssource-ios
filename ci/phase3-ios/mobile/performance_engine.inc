// SPDX-License-Identifier: Apache-2.0
namespace {
cssource::Performance cssourcePerf;
ConVar cssource_perf_enable("cssource_perf_enable", "0", FCVAR_ARCHIVE);
ConVar cssource_perf_overlay("cssource_perf_overlay", "0", FCVAR_ARCHIVE);
ConVar cssource_perf_graphs("cssource_perf_graphs", "0", FCVAR_ARCHIVE);
double cssourceLastCPU = -1;
double cssourceLastCPUSample = -1;
bool cssourceWasCollecting = false;

void CSSourcePerfLaunchOptions()
{
    static bool initialized = false;
    if (initialized)
        return;
    initialized = true;
    if (CommandLine()->FindParm("-cssource-perf"))
        cssource_perf_enable.SetValue(1);
    if (CommandLine()->FindParm("-cssource-perf-off"))
        cssource_perf_enable.SetValue(0);
    if (CommandLine()->FindParm("-cssource-perf-overlay"))
        cssource_perf_overlay.SetValue(1);
    if (CommandLine()->FindParm("-cssource-perf-graphs"))
        cssource_perf_graphs.SetValue(1);
}

void CSSourcePerfSample(double now)
{
    double cpu = -1, memory = -1;
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage) == 0)
    {
        const double used = usage.ru_utime.tv_sec + usage.ru_stime.tv_sec +
            (usage.ru_utime.tv_usec + usage.ru_stime.tv_usec) / 1000000.0;
        if (cssourceLastCPUSample >= 0 && now > cssourceLastCPUSample && used >= cssourceLastCPU)
            cpu = 100 * (used - cssourceLastCPU) / (now - cssourceLastCPUSample);
        cssourceLastCPU = used;
        cssourceLastCPUSample = now;
    }
    task_vm_info_data_t info{};
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, reinterpret_cast<task_info_t>(&info), &count) == KERN_SUCCESS &&
        count >= TASK_VM_INFO_REV1_COUNT)
        memory = info.phys_footprint / (1024.0 * 1024.0);
    cssourcePerf.sample(cpu, memory);
}

void CSSourcePerfReset()
{
    cssourcePerf.reset();
    cssourceLastCPU = cssourceLastCPUSample = -1;
}
} // namespace

const cssource::Performance *CSSourcePerfOverlay(bool &graphs)
{
    graphs = cssource_perf_graphs.GetBool();
    return cssource_perf_overlay.GetBool() ? &cssourcePerf : nullptr;
}

bool CSSourcePerfOverlayVisible()
{
    return cssource_perf_overlay.GetBool();
}

CON_COMMAND(cssource_perf, "Performance monitoring: on/off, overlay [on/off], graphs [on/off], reset, status")
{
    const char *action = args.Arg(1);
    if (!Q_stricmp(action, "on") || !Q_stricmp(action, "off"))
        cssource_perf_enable.SetValue(!Q_stricmp(action, "on") ? 1 : 0);
    else if (!Q_stricmp(action, "reset"))
        CSSourcePerfReset();
    else if (!Q_stricmp(action, "overlay") || !Q_stricmp(action, "graphs"))
    {
        ConVar &setting = !Q_stricmp(action, "overlay") ? cssource_perf_overlay : cssource_perf_graphs;
        if (args.ArgC() == 2)
            setting.SetValue(setting.GetBool() ? 0 : 1);
        else if (!Q_stricmp(args.Arg(2), "on") || !Q_stricmp(args.Arg(2), "off"))
            setting.SetValue(!Q_stricmp(args.Arg(2), "on") ? 1 : 0);
        else
        {
            Msg("Usage: cssource_perf %s [on|off]\n", action);
            return;
        }
    }
    else if (args.ArgC() != 1 && Q_stricmp(action, "status"))
    {
        Msg("Usage: cssource_perf <on|off|overlay [on|off]|graphs [on|off]|reset|status>\n");
        return;
    }
    ConVarRef mapLoad("dev_loadtime_map_elapsed");
    Msg("Performance: collecting=%d overlay=%d graphs=%d frames=%llu mean=%.1f FPS / %.2f ms range=%.1f..%.1f peak=%.2f ms measured=%.1f s\n",
        cssource_perf_enable.GetBool(), cssource_perf_overlay.GetBool(), cssource_perf_graphs.GetBool(),
        cssourcePerf.frames, cssourcePerf.meanFps(), cssourcePerf.meanFrameMs(), cssourcePerf.minimumFps, cssourcePerf.maximumFps,
        cssourcePerf.peakFrameMs, cssourcePerf.elapsedSeconds());
    if (mapLoad.IsValid() && mapLoad.GetFloat() > 0)
        Msg("Last map load: %.2f s\n", mapLoad.GetFloat());
    if (cssourcePerf.history.size())
    {
        const auto point = cssourcePerf.history.at(cssourcePerf.history.size() - 1);
        Msg("Latest: %.1f FPS %.2f ms, render CPU wall %.2f ms, CPU %.1f%%, footprint %.1f MiB (-1 = unavailable); GPU utilization unavailable\n",
            point.fps, point.meanFrameMs, point.renderCpuMs, point.cpuPercent, point.footprintMiB);
    }
}

void CSSourcePerfRender(void (*render)())
{
    CSSourcePerfLaunchOptions();
    if (!cssource_perf_enable.GetBool() || (game && !game->IsActiveApp()))
    {
        if (cssourceWasCollecting)
        {
            cssourcePerf.pause();
            cssourceLastCPU = cssourceLastCPUSample = -1;
            cssourceWasCollecting = false;
        }
        render();
        return;
    }
    cssourceWasCollecting = true;
    const double start = Plat_FloatTime();
    render();
    const double end = Plat_FloatTime();
    cssourcePerf.endFrame(end, (end - start) * 1000);
    if (cssourcePerf.sampleDue())
        CSSourcePerfSample(end);
}
