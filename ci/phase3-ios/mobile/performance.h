// SPDX-License-Identifier: Apache-2.0
#ifndef CSSOURCE_PERFORMANCE_H
#define CSSOURCE_PERFORMANCE_H

#include <cmath>
#include <cstddef>

namespace cssource {

template <typename T, std::size_t Capacity>
class History {
public:
    void push(T value) {
        values_[next_] = value;
        next_ = (next_ + 1) % Capacity;
        if (size_ != Capacity)
            ++size_;
    }
    std::size_t size() const { return size_; }
    T at(std::size_t i) const { return values_[(next_ + Capacity - size_ + i) % Capacity]; }
    void reset() { size_ = next_ = 0; }

private:
    T values_[Capacity]{};
    std::size_t size_ = 0;
    std::size_t next_ = 0;
};

struct PerformancePoint {
    double fps, meanFrameMs, peakFrameMs, renderCpuMs;
    double cpuPercent, footprintMiB, gpuWindowMs;
};

// Owned exclusively by the engine thread. Input timestamps are monotonic
// seconds; this never reads a platform clock or samples the OS itself.
class Performance {
public:
    void endFrame(double timestamp, double renderMs) {
        if (!std::isfinite(timestamp) || !std::isfinite(renderMs) || renderMs < 0)
            return;
        ++frames;
        if (last_ >= 0 && timestamp > last_) {
            const double ms = (timestamp - last_) * 1000;
            ++intervals_;
            ++windowCount_;
            totalMs_ += ms;
            windowMs_ += ms;
            windowRenderMs_ += renderMs;
            if (ms > peakFrameMs)
                peakFrameMs = ms;
            if (ms > windowPeakMs_)
                windowPeakMs_ = ms;
        }
        last_ = timestamp;
    }

    bool sampleDue() const { return windowMs_ >= 250; }

    void sample(double cpu, double memory, double gpuWindowMs = -1) {
        if (!windowCount_)
            return;
        const double fps = 1000 * windowCount_ / windowMs_;
        if (!minimumFps || fps < minimumFps)
            minimumFps = fps;
        if (fps > maximumFps)
            maximumFps = fps;
        history.push({fps, windowMs_ / windowCount_, windowPeakMs_,
                      windowRenderMs_ / windowCount_, cpu, memory, gpuWindowMs});
        windowMs_ = windowPeakMs_ = windowRenderMs_ = 0;
        windowCount_ = 0;
    }

    void pause() {
        last_ = -1;
        windowMs_ = windowPeakMs_ = windowRenderMs_ = 0;
        windowCount_ = 0;
    }

    void reset() { *this = Performance{}; }

    double meanFps() const { return totalMs_ > 0 ? 1000 * intervals_ / totalMs_ : 0; }
    double meanFrameMs() const { return intervals_ ? totalMs_ / intervals_ : 0; }
    double elapsedSeconds() const { return totalMs_ / 1000; }

    unsigned long long frames = 0;
    double minimumFps = 0, maximumFps = 0, peakFrameMs = 0;
    History<PerformancePoint, 120> history;

private:
    double last_ = -1, totalMs_ = 0;
    double windowMs_ = 0, windowPeakMs_ = 0, windowRenderMs_ = 0;
    unsigned long long intervals_ = 0;
    unsigned windowCount_ = 0;
};

} // namespace cssource
#endif
