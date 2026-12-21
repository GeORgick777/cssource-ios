// SPDX-License-Identifier: Apache-2.0
#ifndef CSSOURCE_PERFORMANCE_WORKER_H
#define CSSOURCE_PERFORMANCE_WORKER_H

#include <chrono>
#include <condition_variable>
#include <mutex>
#include <memory>
#include <thread>

namespace cssource {

struct PerformanceSnapshot {
    FrameStatistics frames;
    PerformancePoint latest;
    std::array<PerformancePoint, pointHistorySize> points{};
    std::size_t count = 0;
    std::uint64_t dropped = 0;
    double peakFootprint = unavailable, delta30 = 0, delta300 = 0;
    bool haveDelta30 = false, haveDelta300 = false;
    double physicalMiB = unavailable;
    bool recording = false;
    char notice[160]{};
};

class PerformanceWorker {
public:
    using Clock = double (*)();
    using Sample = SystemSample (*)(bool);
    using Export = bool (*)(const PerformancePoint *, std::size_t, char *, std::size_t);

    PerformanceWorker(Clock clock, Sample sample, Export writer) : clock_(clock), sample_(sample), writer_(writer) {}
    ~PerformanceWorker() {
        stop_.store(true);
        wake_.notify_all();
        if (thread_.joinable()) thread_.join();
    }

    // Engine thread only. The worker is created on first enable or explicit command.
    bool start() {
        if (thread_.joinable()) return !stop_.load(std::memory_order_relaxed);
        try { thread_ = std::thread(&PerformanceWorker::run, this); }
        catch (...) { return false; }
        return true;
    }
    void configure(bool active, bool detailed, int period) {
        const unsigned state = (unsigned(period) << 2) | (detailed ? 2u : 0u) | (active ? 1u : 0u);
        if (state != engineState_) {
            if ((state ^ engineState_) & 1) ++epoch_;
            engineState_ = state;
            config_.store(state, std::memory_order_release);
            wake_.notify_one();
        }
    }
    void publishFrame(double time, double renderMs) {
        if (stop_.load(std::memory_order_relaxed)) return;
        if (!frames_.push({time, renderMs, epoch_})) {
            ++epoch_; // do not count time across an unobserved frame
            dropped_.fetch_add(1, std::memory_order_relaxed);
        }
    }
    void renderSample(const RenderSample &sample) { render_.push(sample); }
    void mapLoad(double seconds) { map_.store(seconds, std::memory_order_relaxed); }
    bool submit(PerformanceAction action) {
        if (!start() || !commands_.push(action)) return false;
        wake_.notify_one();
        return true;
    }
    bool snapshot(PerformanceSnapshot &out) {
        std::unique_lock<std::mutex> lock(snapshotMutex_, std::try_to_lock);
        if (!lock) return false;
        out = snapshot_;
        return true;
    }

private:
    void run() {
        try { runLoop(); }
        catch (...) {
            std::lock_guard<std::mutex> lock(snapshotMutex_);
            std::strcpy(snapshot_.notice, "Performance worker stopped after an error; game continues");
            stop_.store(true);
        }
    }

    void runLoop() {
        std::unique_ptr<Performance> storage(new Performance);
        std::unique_ptr<PerformanceSnapshot> published(new PerformanceSnapshot);
        std::unique_ptr<History<PerformancePoint, pointHistorySize>> recorded(new History<PerformancePoint, pointHistorySize>);
        auto &stats = *storage;
        auto &next = *published;
        std::vector<double> scratch;
        scratch.reserve(frameHistorySize);
        std::vector<PerformancePoint> exportRows;
        exportRows.reserve(pointHistorySize);
        auto &recording = *recorded;
        SystemSample previous;
        RenderSample metal;
        double lastSample = -1, nextSample = 0, peak = unavailable;
        bool activeBefore = false, saving = false;
        bool haveRecording = false;
        std::uint64_t droppedAtReset = 0;
        while (!stop_.load(std::memory_order_relaxed)) {
            const unsigned settings = config_.load(std::memory_order_acquire);
            const bool active = settings & 1, detailed = settings & 2;
            bool changed = active != activeBefore;
            if (changed) {
                stats.pause();
                metal = RenderSample{};
                lastSample = -1;
                nextSample = 0;
                activeBefore = active;
                if (!active) next.latest = PerformancePoint{};
            }
            FrameObservation frame{};
            while (frames_.pop(frame)) if (active) stats.frame(frame);
            RenderSample incoming;
            while (render_.pop(incoming)) {
                if (!active || !detailed) continue;
                const auto add = [](double &total, double value) {
                    if (measured(value)) total = (measured(total) ? total : 0) + value;
                };
                add(metal.gpuWindowMs, incoming.gpuWindowMs);
                add(metal.cpuSubmitMs, incoming.cpuSubmitMs);
                add(metal.gpuBuffers, incoming.gpuBuffers);
                add(metal.displayed, incoming.displayed);
                add(metal.notDisplayed, incoming.notDisplayed);
            }

            PerformanceAction action;
            while (commands_.pop(action)) {
                changed = true;
                switch (action) {
                    case PerformanceAction::Reset:
                        stats.reset(); peak = unavailable; droppedAtReset = dropped_.load();
                        next.latest = PerformancePoint{};
                        break;
                    case PerformanceAction::Clear: stats.clearHistory(); break;
                    case PerformanceAction::RecordStart:
                        recording.clear(); saving = true; haveRecording = true;
                        std::strcpy(next.notice, "Recording: latest five minutes");
                        break;
                    case PerformanceAction::RecordStop:
                        saving = false;
                        std::strcpy(next.notice, "Recording stopped; choose Export to save");
                        break;
                    case PerformanceAction::Export: {
                        const auto &source = haveRecording ? recording : stats.points;
                        exportRows.clear();
                        for (std::size_t i = 0; i < source.size(); ++i) exportRows.push_back(source.at(i));
                        if (exportRows.empty()) std::strcpy(next.notice, "Export: no samples");
                        else if (!writer_(exportRows.data(), exportRows.size(), next.notice, sizeof next.notice))
                            std::strcpy(next.notice, "Export failed; history retained");
                        break;
                    }
                    default: break;
                }
            }

            const double now = clock_();
            if (active && now >= nextSample) {
                auto system = sample_(detailed);
                const double interval = lastSample >= 0 ? now - lastSample : unavailable;
                if (lastSample >= 0) cpuLoad(system, previous, interval, cores_.load());
                previous = system;
                lastSample = now;
                nextSample = now + std::max(double(settings >> 2) / 1000, 0.25);
                next.latest = stats.sample(now, system, detailed ? metal : RenderSample{}, map_.load(), interval);
                metal = RenderSample{};
                if (saving) recording.push(next.latest);
                if (measured(system.footprintMiB)) peak = std::max(peak, system.footprintMiB);
                changed = true;
            }
            if (changed) {
                next.frames = stats.statistics(scratch);
                next.peakFootprint = peak;
                next.physicalMiB = measured(next.latest.system.physicalMiB) ? next.latest.system.physicalMiB : unavailable;
                next.count = stats.points.size();
                next.recording = saving;
                next.dropped = dropped_.load() - droppedAtReset;
                next.haveDelta30 = next.haveDelta300 = false;
                double age30 = -1, age300 = -1;
                for (std::size_t i = 0; i < next.count; ++i) {
                    auto &point = next.points[i];
                    point = stats.points.at(i);
                    if (!measured(point.system.footprintMiB)) continue;
                    const double age = next.latest.timestamp - point.timestamp;
                    if (age >= 29 && age <= 31) age30 = point.system.footprintMiB;
                    if (age >= 298 && age <= 302) age300 = point.system.footprintMiB;
                }
                if (measured(next.latest.system.footprintMiB)) {
                    if (age30 >= 0) { next.delta30 = next.latest.system.footprintMiB - age30; next.haveDelta30 = true; }
                    if (age300 >= 0) { next.delta300 = next.latest.system.footprintMiB - age300; next.haveDelta300 = true; }
                }
                std::lock_guard<std::mutex> lock(snapshotMutex_);
                snapshot_ = next;
            }
            std::unique_lock<std::mutex> lock(waitMutex_);
            wake_.wait_for(lock, active ? std::chrono::milliseconds(50) : std::chrono::milliseconds(1000));
        }
    }


public:
    void logicalCores(unsigned value) { cores_.store(value); }

private:
    Clock clock_;
    Sample sample_;
    Export writer_;
    unsigned epoch_ = 0, engineState_ = 0;
    std::atomic<unsigned> config_{0}, cores_{0};
    std::atomic<double> map_{unavailable};
    std::atomic<std::uint64_t> dropped_{0};
    std::atomic<bool> stop_{false};
    PerformanceQueue<FrameObservation, 4096> frames_;
    PerformanceQueue<RenderSample, 16> render_;
    PerformanceQueue<PerformanceAction, 32> commands_;
    std::mutex snapshotMutex_, waitMutex_;
    std::condition_variable wake_;
    PerformanceSnapshot snapshot_;
    std::thread thread_;
};

} // namespace cssource
#endif
