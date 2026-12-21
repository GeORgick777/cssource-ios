// SPDX-License-Identifier: Apache-2.0
#include "performance.h"
#include <cassert>

int main() {
    cssource::History<int, 3> history;
    for (int i = 0; i < 5; ++i)
        history.push(i);
    assert(history.size() == 3 && history.at(0) == 2 && history.at(2) == 4);
    history.clear();
    assert(history.size() == 0);

    cssource::Performance perf;
    for (int i = 0; i <= 20; ++i)
        perf.frame({i * .02, 4, 1});
    cssource::SystemSample system;
    system.userSeconds = 12; system.systemSeconds = 4; system.residentMiB = 150;
    system.footprintMiB = 154; system.virtualMiB = 512; system.residentPeakMiB = 180;
    system.threads = 36; system.physicalMiB = 4096; system.thermal = 2;
    cssource::RenderSample metal;
    metal.gpuWindowMs = 7; metal.gpuBuffers = 4; metal.cpuSubmitMs = 1.4;
    metal.displayed = 10; metal.notDisplayed = 1;
    auto point=perf.sample(8,system,metal,3.2);
    std::vector<double> scratch;
    auto stats=perf.statistics(scratch);
    assert(std::abs(stats.averageFps-50)<.001 && std::abs(stats.meanMs-20)<.001);
    assert(point.system.footprintMiB==154 && point.system.thermal==2 && point.metal.gpuBuffers==4 && point.mapLoadSeconds==3.2);
    perf.pause(); perf.frame({80,5,2});
    perf.frame({80.04,5,2}); perf.frame({80.08,5,2});
    point=perf.sample(80.08,system,{},-1);
    assert(std::abs(point.fps-25)<.001);
    perf.clearHistory(); assert(perf.points.size()==0);
    perf.reset(); assert(perf.statistics(scratch).frames==0);

    cssource::PerformanceSettings settings;
    using A=cssource::PerformanceAction;
    assert(cssource::performanceCommand(settings,"on","")==A::Settings && settings.enabled);
    assert(cssource::performanceCommand(settings,"graphs","on")==A::Settings && settings.graphs);
    assert(cssource::performanceCommand(settings,"range","300")==A::Settings && settings.historySeconds==300);
    assert(cssource::performanceCommand(settings,"interval","1")==A::Invalid);
    assert(cssource::performanceCommand(settings,"record","start")==A::RecordStart);

    cssource::SystemSample previous; previous.userSeconds=4; previous.systemSeconds=2;
    auto current=previous; current.userSeconds=4.2; current.systemSeconds=2.1;
    cssource::cpuLoad(current,previous,1,4);
    assert(std::abs(current.cpuCorePercent-30)<.001 && std::abs(current.cpuCapacityPercent-7.5)<.001);
    assert(cssource::toMiB(2ULL*1024*1024)==2);
}
