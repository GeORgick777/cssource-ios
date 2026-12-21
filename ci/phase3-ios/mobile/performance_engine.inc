// SPDX-License-Identifier: Apache-2.0
namespace {
ConVar perfEnabled("cssource_perf_enable", "0", FCVAR_ARCHIVE);
ConVar perfOverlay("cssource_perf_overlay", "0", FCVAR_ARCHIVE);
ConVar perfGraphs("cssource_perf_graphs", "0", FCVAR_ARCHIVE);
ConVar perfDetailed("cssource_perf_detailed", "0", FCVAR_ARCHIVE);
ConVar perfThermal("cssource_perf_thermal", "1", FCVAR_ARCHIVE);
ConVar perfExpanded("cssource_perf_expanded", "0", FCVAR_ARCHIVE);
ConVar perfRange("cssource_perf_history", "30", FCVAR_ARCHIVE);
ConVar perfInterval("cssource_perf_interval", "750", FCVAR_ARCHIVE);
ConVar perfPosition("cssource_perf_position", "0", FCVAR_ARCHIVE);
using MetalPerf = unsigned long long (*)(unsigned);
MetalPerf readMetal = nullptr;

double performanceClock()
{
    static const double scale = [] {
        mach_timebase_info_data_t timebase{};
        return mach_timebase_info(&timebase) == KERN_SUCCESS && timebase.denom ?
            double(timebase.numer) / timebase.denom / 1e9 : 0.0;
    }();
    return scale > 0 ? mach_absolute_time() * scale : Plat_FloatTime();
}

unsigned logicalCores()
{
    unsigned cores = 0;
    size_t size = sizeof cores;
    if (sysctlbyname("hw.logicalcpu", &cores, &size, nullptr, 0) != 0) return 0;
    return cores;
}

cssource::SystemSample sampleSystem(bool detailed)
{
    cssource::SystemSample sample;
    rusage usage{};
    if (getrusage(RUSAGE_SELF, &usage) == 0) {
        sample.userSeconds = usage.ru_utime.tv_sec + usage.ru_utime.tv_usec / 1e6;
        sample.systemSeconds = usage.ru_stime.tv_sec + usage.ru_stime.tv_usec / 1e6;
    }
    task_vm_info_data_t vm{};
    mach_msg_type_number_t count = TASK_VM_INFO_COUNT;
    if (task_info(mach_task_self(), TASK_VM_INFO, reinterpret_cast<task_info_t>(&vm), &count) == KERN_SUCCESS &&
        count >= TASK_VM_INFO_REV0_COUNT) {
        sample.residentMiB = cssource::toMiB(vm.resident_size);
        sample.residentPeakMiB = cssource::toMiB(vm.resident_size_peak);
        sample.virtualMiB = cssource::toMiB(vm.virtual_size);
        if (count >= TASK_VM_INFO_REV1_COUNT) sample.footprintMiB = cssource::toMiB(vm.phys_footprint);
    }
    if (detailed) {
        thread_act_array_t threads = nullptr;
        mach_msg_type_number_t number = 0;
        if (task_threads(mach_task_self(), &threads, &number) == KERN_SUCCESS) {
            sample.threads = number;
            for (mach_msg_type_number_t i = 0; i < number; ++i) mach_port_deallocate(mach_task_self(), threads[i]);
            if (threads) vm_deallocate(mach_task_self(), reinterpret_cast<vm_address_t>(threads), number * sizeof(thread_t));
        }
    }
    static const double physical = [] {
        uint64_t bytes = 0;
        size_t size = sizeof bytes;
        return sysctlbyname("hw.memsize", &bytes, &size, nullptr, 0) == 0 ? cssource::toMiB(bytes) : cssource::unavailable;
    }();
    sample.physicalMiB = physical;
    using Thermal = int (*)();
    static const auto thermal = reinterpret_cast<Thermal>(dlsym(RTLD_DEFAULT, "CSSourcePerformanceThermalState"));
    if (thermal) sample.thermal = thermal();
    return sample;
}

bool writePerformance(const cssource::PerformancePoint *rows, size_t count, char *notice, size_t capacity)
{
    using Documents = int (*)(char *, size_t);
    auto documents = reinterpret_cast<Documents>(dlsym(RTLD_DEFAULT, "CSSourcePerformanceDocuments"));
    char documentsPath[4096];
    if (!documents || !documents(documentsPath, sizeof documentsPath)) return false;
    const std::string directory = std::string(documentsPath) + "/Performance";
    if (mkdir(directory.c_str(), 0700) != 0 && errno != EEXIST) return false;
    cssource::PerformanceMetadata metadata;
    using BundleVersion = void (*)(char *, char *, size_t);
    auto version = reinterpret_cast<BundleVersion>(dlsym(RTLD_DEFAULT, "CSSourcePerformanceBundleVersion"));
    if (version) version(metadata.app, metadata.build, sizeof metadata.app);
    size_t size = sizeof metadata.device;
    if (sysctlbyname("hw.machine", metadata.device, &size, nullptr, 0) != 0) metadata.device[0] = 0;
    size = sizeof metadata.os;
    if (sysctlbyname("kern.osproductversion", metadata.os, &size, nullptr, 0) != 0) metadata.os[0] = 0;
    metadata.device[sizeof metadata.device - 1] = 0;
    metadata.os[sizeof metadata.os - 1] = 0;
    const time_t now = time(nullptr);
    struct tm utc{};
    char date[32]{};
    if (!gmtime_r(&now, &utc) || !strftime(date, sizeof date, "%Y-%m-%dT%H:%M:%SZ", &utc)) return false;
    std::ostringstream csv;
    cssource::writePerformanceCsv(csv, metadata, date, rows, count);
    const std::string content = csv.str();
    std::string temporary = directory + "/.perf-XXXXXX";
    const int fd = mkstemp(&temporary[0]);
    if (fd < 0) return false;
    FILE *file = fdopen(fd, "wb");
    bool ok = false;
    if (file) {
        const bool wrote = fwrite(content.data(), 1, content.size(), file) == content.size();
        ok = fclose(file) == 0 && wrote;
    } else close(fd);
    const std::string name = "perf-" + temporary.substr(temporary.size() - 6) + ".csv";
    if (ok) ok = link(temporary.c_str(), (directory + "/" + name).c_str()) == 0;
    unlink(temporary.c_str());
    if (ok) Q_snprintf(notice, capacity, "Exported: Files > SourceEngine > Performance > %s", name.c_str());
    return ok;
}

cssource::PerformanceWorker perfWorker(performanceClock, sampleSystem, writePerformance);
bool workerStarted = false, metalEnabled = false, launchConfigured = false;
double nextMetalSample = 0;

bool startPerformance()
{
    if (!workerStarted) {
        perfWorker.logicalCores(logicalCores());
        workerStarted = perfWorker.start();
    }
    return workerStarted;
}

cssource::PerformanceSettings performanceSettings()
{
    cssource::PerformanceSettings s;
    s.enabled = perfEnabled.GetBool(); s.overlay = perfOverlay.GetBool(); s.graphs = perfGraphs.GetBool();
    s.detailed = perfDetailed.GetBool(); s.thermal = perfThermal.GetBool(); s.expanded = perfExpanded.GetBool();
    const int range = perfRange.GetInt(), interval = perfInterval.GetInt();
    s.historySeconds = range == 60 || range == 300 ? range : 30;
    s.intervalMs = interval == 500 || interval == 1000 ? interval : 750;
    s.position = clamp(perfPosition.GetInt(), 0, 2);
    return s;
}

void applySettings(const cssource::PerformanceSettings &s)
{
    perfEnabled.SetValue(int(s.enabled)); perfOverlay.SetValue(int(s.overlay)); perfGraphs.SetValue(int(s.graphs));
    perfDetailed.SetValue(int(s.detailed)); perfThermal.SetValue(int(s.thermal)); perfExpanded.SetValue(int(s.expanded));
    perfRange.SetValue(s.historySeconds); perfInterval.SetValue(s.intervalMs); perfPosition.SetValue(s.position);
}

void runPerformanceCommand(const char *action, const char *value)
{
    auto s = performanceSettings();
    using Action = cssource::PerformanceAction;
    const auto command = cssource::performanceCommand(s, action, value);
    switch (command) {
        case Action::Settings:
            applySettings(s);
            if (startPerformance()) perfWorker.configure(s.enabled,s.detailed,s.intervalMs);
            return;
        case Action::Status: {
            static cssource::PerformanceSnapshot snap;
            if (!workerStarted || !perfWorker.snapshot(snap)) {
                Msg("Performance: monitor=%d overlay=%d graphs=%d detailed=%d; no current snapshot\n", s.enabled, s.overlay, s.graphs, s.detailed);
                return;
            }
            Msg("Performance: monitor=%d overlay=%d graphs=%d detailed=%d recording=%d intervals=%llu samples=%u dropped=%llu\n",
                s.enabled, s.overlay, s.graphs, s.detailed, snap.recording, (unsigned long long)snap.frames.frames,
                unsigned(snap.count), (unsigned long long)snap.dropped);
            Msg("FPS %.2f avg %.2f; frame %.2f ms; CPU %.1f%% of one core; footprint %.1f MiB; GPU %.2f ms/window; -1 = N/A\n",
                snap.frames.fps, snap.frames.averageFps, snap.frames.frameMs, snap.latest.system.cpuCorePercent,
                snap.latest.system.footprintMiB, snap.latest.metal.gpuWindowMs);
            if (snap.notice[0]) Msg("%s\n", snap.notice);
            return;
        }
        case Action::Compare:
            Msg("Run the same workload with: (1) off + overlay off; (2) on + overlay off; (3) on + overlay on + graphs off; (4) on + overlay on + expanded on + graphs on. Keep detailed fixed for modes 2–4.\n");
            return;
        case Action::Invalid: Warning("Unsupported performance command. "); /* fall through */
        case Action::Help:
            Msg("cssource_perf status|on|off|overlay|graphs|detailed|thermal|expanded [on|off], range 30|60|300, interval 500|750|1000, position top|left|right, reset, clear, record start|stop, export, compare\n");
            return;
        default:
            if (!startPerformance() || !perfWorker.submit(command)) Warning("Performance request could not be queued\n");
            else Msg("Performance request queued; see status or Dashboard\n");
    }
}

void launchPerformanceOptions()
{
    if (launchConfigured) return;
    launchConfigured = true;
    if (CommandLine()->FindParm("-cssource-perf")) perfEnabled.SetValue(1);
    if (CommandLine()->FindParm("-cssource-perf-off")) perfEnabled.SetValue(0);
    if (CommandLine()->FindParm("-cssource-perf-overlay")) perfOverlay.SetValue(1);
    if (CommandLine()->FindParm("-cssource-perf-graphs")) perfGraphs.SetValue(1);
    const char prefix[] = "-cssource-perf-command=";
    for (int i = 1; i < CommandLine()->ParmCount(); ++i) {
        const char *argument = CommandLine()->GetParm(i);
        if (!argument || Q_strnicmp(argument, prefix, sizeof prefix - 1)) continue;
        char command[64];
        Q_strncpy(command, argument + sizeof prefix - 1, sizeof command);
        char *value = strchr(command, ',');
        if (value) *value++ = 0;
        runPerformanceCommand(command, value ? value : "");
    }
}
} // namespace

cssource::PerformanceSettings CSSourcePerformanceSettings() { return performanceSettings(); }
bool CSSourcePerformanceSnapshot(cssource::PerformanceSnapshot &snapshot) { return workerStarted && perfWorker.snapshot(snapshot); }

CON_COMMAND(cssource_perf, "Control iOS performance monitoring; call without parameters for help")
{
    launchPerformanceOptions();
    if (args.ArgC() > 3) { Warning("Too many performance command arguments\n"); return; }
    runPerformanceCommand(args.Arg(1), args.Arg(2));
}

void CSSourcePerfRender(void (*render)())
{
    launchPerformanceOptions();
    const bool active = perfEnabled.GetBool() && (!game || game->IsActiveApp());
    if (active && !workerStarted && !startPerformance()) {
        perfEnabled.SetValue(0);
        Warning("Cannot start performance worker\n");
        render();
        return;
    }
    const bool detailed = active && perfDetailed.GetBool();
    if (workerStarted) {
        const int update = perfInterval.GetInt();
        perfWorker.configure(active, detailed, update == 500 || update == 1000 ? update : 750);
    }
    if (detailed && !metalEnabled) {
        readMetal = reinterpret_cast<MetalPerf>(dlsym(RTLD_DEFAULT, "CSSourceMetalPerf"));
        if (readMetal) readMetal(1);
        metalEnabled = true;
        nextMetalSample = 0;
    } else if (!detailed && metalEnabled) {
        if (readMetal) readMetal(0);
        metalEnabled = false;
    }
    if (!active) { render(); return; }
    const double start = performanceClock();
    render();
    const double end = performanceClock();
    perfWorker.publishFrame(end, (end - start) * 1000);
    if (metalEnabled && !readMetal && end >= nextMetalSample) {
        readMetal = reinterpret_cast<MetalPerf>(dlsym(RTLD_DEFAULT, "CSSourceMetalPerf"));
        if (readMetal) readMetal(1);
        nextMetalSample = end + 1;
    }
    if (metalEnabled && readMetal && end >= nextMetalSample) {
        cssource::RenderSample sample;
        const auto read = [](unsigned id) { const auto n = readMetal(id); return n == ~0ULL ? cssource::unavailable : double(n); };
        const double gpu = read(2), submit = read(3);
        if (cssource::measured(gpu)) sample.gpuWindowMs = gpu / 1e6;
        if (cssource::measured(submit)) sample.cpuSubmitMs = submit / 1e6;
        sample.gpuBuffers = read(4); sample.displayed = read(5); sample.notDisplayed = read(6);
        perfWorker.renderSample(sample);
        nextMetalSample = end + .25;
    }
    static double nextMapSample = 0;
    if (end >= nextMapSample) {
        static ConVarRef mapLoad("dev_loadtime_map_elapsed", true);
        perfWorker.mapLoad(mapLoad.IsValid() && mapLoad.GetFloat() > 0 ? mapLoad.GetFloat() : cssource::unavailable);
        nextMapSample = end + 1;
    }
}

void CSSourcePerformanceInactive()
{
    if (workerStarted) perfWorker.configure(false, false, 750);
    if (metalEnabled && readMetal) readMetal(0);
    metalEnabled = false;
}
