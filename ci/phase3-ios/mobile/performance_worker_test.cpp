// SPDX-License-Identifier: Apache-2.0
#include "performance.h"
#include "performance_csv.h"
#include "performance_worker.h"
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <sstream>
#include <thread>

namespace {
std::atomic<unsigned> samples{0}, exports{0};
double clockNow() { return std::chrono::duration<double>(std::chrono::steady_clock::now().time_since_epoch()).count(); }
cssource::SystemSample sampleSystem(bool detailed) {
    samples.fetch_add(1);
    cssource::SystemSample s;
    s.userSeconds=2; s.systemSeconds=1; s.residentMiB=140; s.footprintMiB=160; s.thermal=detailed?2:-1;
    return s;
}
bool exportCsv(const cssource::PerformancePoint *rows,size_t count,char *notice,size_t size) {
    if(!count)return false;
    cssource::PerformanceMetadata metadata;
    std::strcpy(metadata.app,"1.1"); std::strcpy(metadata.build,"2.68.1");
    std::strcpy(metadata.device,"iPhone15,2"); std::strcpy(metadata.os,"16.0");
    std::ostringstream output;
    cssource::writePerformanceCsv(output,metadata,"2026-12-22T00:00:00Z",rows,count);
    const auto csv=output.str();
    assert(csv.find("N/A")!=std::string::npos && csv.find("footprint_mib")!=std::string::npos);
    assert(csv.find("token")==std::string::npos && csv.find("C:\\\\Users")==std::string::npos);
    std::snprintf(notice,size,"exported"); exports.fetch_add(1); return true;
}

struct Probe { cssource::PerformanceQueue<unsigned,3> queue; unsigned value=0; };
void queueWorker(Probe *probe,std::atomic<bool> *done) {
    for(unsigned i=0;i<10000;){unsigned value;if(probe->queue.pop(value)){assert(value==i++);probe->value=value;}}
    done->store(true,std::memory_order_release);
}
}

int main() {
    cssource::Performance stats;
    double time=0;
    stats.frame({time,1,1});
    for(unsigned i=0;i<1000;++i){time+=i<990?.01:.1;stats.frame({time,1,1});}
    std::vector<double> scratch;
    auto percentiles=stats.statistics(scratch);
    assert(std::abs(percentiles.low1-10)<.001 && std::abs(percentiles.low01-10)<.001);
    assert(std::abs(percentiles.p95-10)<.001 && std::abs(percentiles.p99-10)<.001);
    const auto count=percentiles.frames;
    stats.frame({time,1,1}); stats.frame({time-1,1,1});
    stats.frame({std::numeric_limits<double>::quiet_NaN(),1,1});
    assert(stats.statistics(scratch).frames==count);
    for(unsigned i=0;i<700;++i)stats.sample(i,{}, {},-1);
    assert(stats.points.size()==cssource::pointHistorySize);
    stats.clearHistory(); assert(stats.points.size()==0&&stats.statistics(scratch).frames==count);
    stats.reset(); assert(stats.statistics(scratch).frames==0);

    cssource::PerformanceSettings settings;
    using Action=cssource::PerformanceAction;
    assert(cssource::performanceCommand(settings,"on","")==Action::Settings&&settings.enabled);
    assert(cssource::performanceCommand(settings,"graphs","on")==Action::Settings&&settings.graphs);
    assert(cssource::performanceCommand(settings,"range","300")==Action::Settings&&settings.historySeconds==300);
    assert(cssource::performanceCommand(settings,"interval","1")==Action::Invalid);
    assert(cssource::performanceCommand(settings,"record","start")==Action::RecordStart);

    Probe probe;
    std::atomic<bool> done{false};
    std::thread consumer(queueWorker,&probe,&done);
    unsigned next=0;
    while(next<10000){if(probe.queue.push(next))++next;else std::this_thread::yield();}
    consumer.join(); assert(done.load()&&probe.value==9999);

    cssource::PerformanceWorker worker(clockNow,sampleSystem,exportCsv);
    worker.logicalCores(4); assert(worker.start()); worker.configure(true,true,500);
    assert(worker.submit(Action::RecordStart));
    for(int i=0;i<75;++i){worker.publishFrame(clockNow(),2);std::this_thread::sleep_for(std::chrono::milliseconds(10));}
    cssource::RenderSample gpu;gpu.gpuWindowMs=4;gpu.gpuBuffers=2;gpu.displayed=2;worker.renderSample(gpu);
    for(int i=0;i<60;++i){worker.publishFrame(clockNow(),2);std::this_thread::sleep_for(std::chrono::milliseconds(10));}
    assert(worker.submit(Action::RecordStop));assert(worker.submit(Action::Export));
    for(int i=0;i<60&&!exports.load();++i)std::this_thread::sleep_for(std::chrono::milliseconds(10));
    assert(exports.load()==1);
    cssource::PerformanceSnapshot snapshot;
    assert(worker.snapshot(snapshot)&&snapshot.count&&snapshot.frames.frames&&!snapshot.recording);
    bool measuredGpu=false;
    for(size_t i=0;i<snapshot.count;++i)if(snapshot.points[i].metal.gpuWindowMs==4)measuredGpu=true;
    assert(snapshot.latest.system.residentMiB==140&&measuredGpu);
    const auto before=samples.load();worker.configure(false,false,500);
    std::this_thread::sleep_for(std::chrono::milliseconds(650));assert(samples.load()==before);
    assert(worker.submit(Action::Clear));std::this_thread::sleep_for(std::chrono::milliseconds(150));
    assert(worker.snapshot(snapshot)&&snapshot.count==0&&!snapshot.recording);
    assert(worker.submit(Action::Reset));std::this_thread::sleep_for(std::chrono::milliseconds(150));
    assert(worker.snapshot(snapshot)&&snapshot.frames.frames==0);
}
