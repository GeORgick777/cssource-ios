// SPDX-License-Identifier: Apache-2.0
#ifndef CSSOURCE_PERFORMANCE_H
#define CSSOURCE_PERFORMANCE_H

#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <vector>

namespace cssource {

constexpr double unavailable = -1;

inline bool measured(double value) { return std::isfinite(value) && value >= 0; }

template <typename T, std::size_t Capacity>
class History {
public:
    void push(const T &value) {
        values_[next_] = value;
        next_ = (next_ + 1) % Capacity;
        size_ = size_ < Capacity ? size_ + 1 : Capacity;
    }
    std::size_t size() const { return size_; }
    const T &at(std::size_t i) const { return values_[(next_ + Capacity - size_ + i) % Capacity]; }
    void clear() { size_ = next_ = 0; }

private:
    std::array<T, Capacity> values_{};
    std::size_t size_ = 0, next_ = 0;
};

// One producer (Source frame thread) and one consumer (telemetry worker).
// Never wait for the consumer; lost observations are reported in the snapshot.
template <typename T, unsigned Capacity>
class PerformanceQueue {
public:
    bool push(const T &value) {
        const unsigned write = write_.load(std::memory_order_relaxed);
        const unsigned next = (write + 1) % Capacity;
        if (next == read_.load(std::memory_order_acquire))
            return false;
        values_[write] = value;
        write_.store(next, std::memory_order_release);
        return true;
    }
    bool pop(T &value) {
        const unsigned read = read_.load(std::memory_order_relaxed);
        if (read == write_.load(std::memory_order_acquire))
            return false;
        value = values_[read];
        read_.store((read + 1) % Capacity, std::memory_order_release);
        return true;
    }

private:
    std::array<T, Capacity> values_{};
    std::atomic<unsigned> read_{0}, write_{0};
};

struct PerformanceSettings {
    bool enabled = false, overlay = false, graphs = false, detailed = false;
    bool thermal = true, expanded = false;
    int historySeconds = 30, intervalMs = 750, position = 0;
};

enum class PerformanceAction { Invalid, Help, Status, Settings, Reset, Clear, RecordStart, RecordStop, Export, Compare };

inline PerformanceAction performanceCommand(PerformanceSettings &s, const char *action, const char *value) {
    const auto is = [&](const char *word) { return std::strcmp(action, word) == 0; };
    const auto arg = [&](const char *word) { return std::strcmp(value, word) == 0; };
    if (is("compare"))
        return arg("") ? PerformanceAction::Compare : PerformanceAction::Invalid;
    if (is("record"))
        return arg("start") ? PerformanceAction::RecordStart : arg("stop") ? PerformanceAction::RecordStop : PerformanceAction::Invalid;
    if (is("range") || is("interval") || is("position")) {
        const int values[] = {30, 60, 300};
        const int intervals[] = {500, 750, 1000};
        const char *const ranges[] = {"30", "60", "300"};
        const char *const periods[] = {"500", "750", "1000"};
        const char *const positions[] = {"top", "left", "right"};
        for (int i = 0; i < 3; ++i) {
            if (is("range") && arg(ranges[i])) { s.historySeconds = values[i]; return PerformanceAction::Settings; }
            if (is("interval") && arg(periods[i])) { s.intervalMs = intervals[i]; return PerformanceAction::Settings; }
            if (is("position") && arg(positions[i])) { s.position = i; return PerformanceAction::Settings; }
        }
        return PerformanceAction::Invalid;
    }
    bool *toggle = is("overlay") ? &s.overlay : is("graphs") ? &s.graphs : is("detailed") ? &s.detailed :
                   is("thermal") ? &s.thermal : is("expanded") ? &s.expanded : nullptr;
    if (toggle) {
        if (arg("")) *toggle = !*toggle;
        else if (arg("on") || arg("off")) *toggle = arg("on");
        else return PerformanceAction::Invalid;
        return PerformanceAction::Settings;
    }
    if (!arg("")) return PerformanceAction::Invalid;
    if (is("on") || is("off")) { s.enabled = is("on"); return PerformanceAction::Settings; }
    if (is("help") || is("")) return PerformanceAction::Help;
    if (is("status")) return PerformanceAction::Status;
    if (is("reset")) return PerformanceAction::Reset;
    if (is("clear")) return PerformanceAction::Clear;
    if (is("export")) return PerformanceAction::Export;
    return PerformanceAction::Invalid;
}

struct FrameObservation {
    double timestamp, renderMs;
    unsigned epoch;
};

struct SystemSample {
    double userSeconds = unavailable, systemSeconds = unavailable;
    double cpuCorePercent = unavailable, cpuCapacityPercent = unavailable, threads = unavailable;
    double residentMiB = unavailable, footprintMiB = unavailable, virtualMiB = unavailable;
    double residentPeakMiB = unavailable, physicalMiB = unavailable;
    int thermal = -1;
};

inline double toMiB(std::uint64_t bytes) { return bytes / (1024.0 * 1024.0); }

inline void cpuLoad(SystemSample &next, const SystemSample &previous, double elapsed, unsigned cores) {
    if (elapsed <= 0 || !std::isfinite(elapsed) || !measured(previous.userSeconds) || !measured(previous.systemSeconds) ||
        !measured(next.userSeconds) || !measured(next.systemSeconds) ||
        next.userSeconds < previous.userSeconds || next.systemSeconds < previous.systemSeconds)
        return;
    const double percent = 100 * (next.userSeconds - previous.userSeconds +
                                  next.systemSeconds - previous.systemSeconds) / elapsed;
    // macOS sampling quantization can slightly exceed the advertised capacity.
    if (!measured(percent) || (cores && percent > cores * 105.0)) return;
    next.cpuCorePercent = percent;
    if (cores) next.cpuCapacityPercent = std::min(100.0, percent / cores);
}

struct RenderSample {
    double gpuWindowMs = unavailable, cpuSubmitMs = unavailable, gpuBuffers = unavailable;
    double displayed = unavailable, notDisplayed = unavailable;
};

struct PerformancePoint {
    double timestamp = unavailable, intervalSeconds = unavailable, fps = unavailable, frameMs = unavailable;
    double renderWallMs = unavailable, mapLoadSeconds = unavailable;
    SystemSample system;
    RenderSample metal;
};

struct FrameStatistics {
    std::uint64_t frames = 0;
    double elapsed = 0, fps = unavailable, averageFps = unavailable, minFps = unavailable, maxFps = unavailable;
    double frameMs = unavailable, meanMs = unavailable, minMs = unavailable, maxMs = unavailable;
    double p95 = unavailable, p99 = unavailable, low1 = unavailable, low01 = unavailable;
};

constexpr std::size_t frameHistorySize = 8192;
constexpr std::size_t pointHistorySize = 601; // Five minutes at the fastest (500 ms) sampling interval.

class Performance {
public:
    void frame(const FrameObservation &observation) {
        if (!measured(observation.timestamp) || !measured(observation.renderMs)) return;
        if (!seeded_ || observation.epoch != epoch_) {
            seeded_ = true;
            epoch_ = observation.epoch;
            previous_ = observation.timestamp;
            smoothMs_ = lastMs_ = unavailable;
            return;
        }
        const double elapsed = observation.timestamp - previous_;
        if (elapsed <= 0 || !std::isfinite(elapsed)) return;
        previous_ = observation.timestamp;
        const double ms = elapsed * 1000;
        if (!std::isfinite(ms)) return;
        lastMs_ = ms;
        smoothMs_ = smoothMs_ > 0 ? smoothMs_ + .125 * (ms - smoothMs_) : ms;
        minMs_ = minMs_ > 0 ? std::min(minMs_, ms) : ms;
        maxMs_ = std::max(maxMs_, ms);
        ++count_;
        totalMs_ += ms;
        ++windowCount_;
        windowMs_ += ms;
        windowRenderMs_ += observation.renderMs;
        intervals_.push(ms);
    }

    void pause() {
        seeded_ = false;
        smoothMs_ = lastMs_ = unavailable;
        windowMs_ = windowRenderMs_ = 0;
        windowCount_ = 0;
    }

    PerformancePoint sample(double timestamp, const SystemSample &system, const RenderSample &metal,
                            double mapLoad, double intervalSeconds = unavailable) {
        PerformancePoint point;
        point.timestamp = timestamp;
        point.intervalSeconds = intervalSeconds;
        if (windowCount_) {
            point.fps = 1000 * windowCount_ / windowMs_;
            point.frameMs = windowMs_ / windowCount_;
            point.renderWallMs = windowRenderMs_ / windowCount_;
        }
        point.system = system;
        point.metal = metal;
        point.mapLoadSeconds = mapLoad;
        windowMs_ = windowRenderMs_ = 0;
        windowCount_ = 0;
        points.push(point);
        return point;
    }

    FrameStatistics statistics(std::vector<double> &scratch) const {
        FrameStatistics out;
        out.frames = count_;
        out.elapsed = totalMs_ / 1000;
        out.fps = smoothMs_ > 0 ? 1000 / smoothMs_ : unavailable;
        out.frameMs = lastMs_;
        if (count_) {
            out.meanMs = totalMs_ / count_;
            out.averageFps = 1000 / out.meanMs;
            out.minMs = minMs_;
            out.maxMs = maxMs_;
            out.minFps = 1000 / maxMs_;
            out.maxFps = 1000 / minMs_;
        }
        scratch.clear();
        for (std::size_t i = 0; i < intervals_.size(); ++i) scratch.push_back(intervals_.at(i));
        std::sort(scratch.begin(), scratch.end());
        const auto n = scratch.size();
        if (n >= 20) out.p95 = scratch[(95 * n + 99) / 100 - 1];
        if (n >= 100) out.p99 = scratch[(99 * n + 99) / 100 - 1];
        if (n >= 100) out.low1 = slowestFps(scratch, (n + 99) / 100);
        if (n >= 1000) out.low01 = slowestFps(scratch, (n + 999) / 1000);
        return out;
    }

    void reset() {
        pause();
        intervals_.clear();
        count_ = 0;
        totalMs_ = 0;
        minMs_ = maxMs_ = unavailable;
    }
    void clearHistory() { points.clear(); }

    History<PerformancePoint, pointHistorySize> points;

private:
    static double slowestFps(const std::vector<double> &sorted, std::size_t count) {
        double total = 0;
        for (std::size_t i = sorted.size() - count; i < sorted.size(); ++i) total += sorted[i];
        return 1000 * count / total;
    }

    History<double, frameHistorySize> intervals_;
    bool seeded_ = false;
    unsigned epoch_ = 0, windowCount_ = 0;
    std::uint64_t count_ = 0;
    double previous_ = 0, totalMs_ = 0, windowMs_ = 0, windowRenderMs_ = 0;
    double lastMs_ = unavailable, smoothMs_ = unavailable, minMs_ = unavailable, maxMs_ = unavailable;
};

} // namespace cssource
#endif
