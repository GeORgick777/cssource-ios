// SPDX-License-Identifier: Apache-2.0
#ifndef CSSOURCE_PERFORMANCE_CSV_H
#define CSSOURCE_PERFORMANCE_CSV_H

#include <iomanip>
#include <locale>
#include <ostream>

namespace cssource {

struct PerformanceMetadata {
    char app[32]{}, build[32]{}, device[32]{}, os[32]{};
};

inline void writePerformanceCsv(std::ostream &out, const PerformanceMetadata &meta, const char *utc,
                                const PerformancePoint *rows, std::size_t count) {
    out.imbue(std::locale::classic());
    out << "app_version,build_version,export_utc,renderer,device,ios,seconds_from_start,sample_interval_s,fps,frame_ms,render_wall_ms,"
           "cpu_one_core_pct,cpu_capacity_pct,cpu_user_s,cpu_system_s,threads,resident_mib,footprint_mib,virtual_mib,"
           "resident_peak_mib,physical_mib,gpu_buffer_ms_window,gpu_buffers,metal_commit_cpu_ms_window,"
           "presented_callbacks,not_displayed_callbacks,thermal_state,map_load_s\n";
    const auto text = [&](const char *value) {
        if (!*value) { out << "N/A"; return; }
        out << '"';
        for (; *value; ++value) {
            if (*value == '"') out << '"';
            if (*value != '\r' && *value != '\n') out << *value;
        }
        out << '"';
    };
    const auto metric = [&](double value) {
        out << ',';
        if (measured(value)) out << std::fixed << std::setprecision(6) << value;
        else out << "N/A";
    };
    const char *const thermal[] = {"Nominal", "Fair", "Serious", "Critical"};
    for (std::size_t i = 0; i < count; ++i) {
        const auto &p = rows[i];
        text(meta.app); out << ','; text(meta.build); out << ','; text(utc);
        out << ",D3D9Metal,"; text(meta.device); out << ','; text(meta.os);
        metric(p.timestamp - rows[0].timestamp); metric(p.intervalSeconds); metric(p.fps); metric(p.frameMs); metric(p.renderWallMs);
        metric(p.system.cpuCorePercent); metric(p.system.cpuCapacityPercent);
        metric(p.system.userSeconds); metric(p.system.systemSeconds); metric(p.system.threads);
        metric(p.system.residentMiB); metric(p.system.footprintMiB); metric(p.system.virtualMiB);
        metric(p.system.residentPeakMiB); metric(p.system.physicalMiB);
        metric(p.metal.gpuWindowMs); metric(p.metal.gpuBuffers); metric(p.metal.cpuSubmitMs);
        metric(p.metal.displayed); metric(p.metal.notDisplayed);
        out << ',' << (p.system.thermal >= 0 && p.system.thermal < 4 ? thermal[p.system.thermal] : "N/A");
        metric(p.mapLoadSeconds); out << '\n';
    }
}

} // namespace cssource
#endif
