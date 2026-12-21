// SPDX-License-Identifier: Apache-2.0
#include "performance.h"
#include <cassert>

int main() {
    cssource::History<int, 3> history;
    for (int i = 0; i < 5; ++i)
        history.push(i);
    assert(history.size() == 3 && history.at(0) == 2 && history.at(2) == 4);
    history.reset();
    assert(history.size() == 0);

    cssource::Performance perf;
    for (int i = 0; i <= 20; ++i)
        perf.endFrame(i * .02, 4);
    assert(perf.sampleDue() && perf.frames == 21);
    perf.sample(73, 154, 7);
    assert(std::abs(perf.meanFps() - 50) < .001);
    assert(std::abs(perf.history.at(0).meanFrameMs - 20) < .001);
    assert(perf.history.at(0).cpuPercent == 73 && perf.history.at(0).footprintMiB == 154);
    assert(perf.history.at(0).gpuWindowMs == 7);
    perf.pause();
    perf.endFrame(80, 5);
    assert(perf.peakFrameMs < 21 && !perf.sampleDue());
    for (int i = 1; i <= 10; ++i)
        perf.endFrame(80 + i * .04, 5);
    perf.sample(-1, -1);
    assert(std::abs(perf.minimumFps - 25) < .001);
    assert(std::abs(perf.maximumFps - 50) < .001);
    assert(std::abs(perf.history.at(1).renderCpuMs - 5) < .001);
    perf.reset();
    assert(perf.frames == 0 && perf.history.size() == 0 && perf.meanFps() == 0);
}
