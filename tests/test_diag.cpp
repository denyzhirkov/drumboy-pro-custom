#include "Diag.h"
#include <cassert>
#include <stdint.h>

using namespace diag;
AudioMeter diag::audio;

// one block: starts at t, FILTER costs f, the rest of cost is OUTPUT
static void block(AudioMeter& m, uint32_t t, uint32_t f, uint32_t cost) {
    m.begin(t);
    m.cur.voices = f ? 3 : 1;
    m.mark(ST_FILTER, t + f);
    m.mark(ST_OUTPUT, t + cost);
    m.end(t + cost);
}

int main() {
    // The period is the average start distance, also over the wrap of the cycle counter.
    AudioMeter m = AudioMeter();
    uint32_t t = UINT32_MAX - 400000u * 3;
    for (int i = 0; i < 1025; i++, t += 400000u) block(m, t, 1000, 100000);
    assert(m.period == 400000u && m.missed == 0);
    assert(m.worst.total == 100000u && m.worst.stage[ST_FILTER] == 1000 && m.worst.stage[ST_OUTPUT] == 99000);
    assert(m.worst.voices == 3);

    // WORST keeps the breakdown of one block, PEAK the longest run of each stage.
    block(m, t, 0, 200000); t += 400000u;
    assert(m.worst.total == 200000u && m.worst.stage[ST_FILTER] == 0 && m.peak[ST_FILTER] == 1000 && m.worst.voices == 1);

    // LIVE starts again after it was taken, WORST stays.
    m.takeLive();
    block(m, t, 500, 50000); t += 400000u;
    assert(m.live.total == 50000u && m.worst.total == 200000u);

    // An overload counts once, although the next block then starts late.
    block(m, t, 0, 650000); t += 650000u;
    assert(m.missed == 1);
    block(m, t, 0, 1000); t += 400000u;
    assert(m.missed == 1 && m.maxGap == 650000u);
    // A late start without an overload counts too; a small jitter does not.
    t += 250000u; block(m, t, 0, 1000); t += 400000u;
    assert(m.missed == 2);
    t += 5000u; block(m, t, 0, 1000); t += 400000u;
    assert(m.missed == 2);
    m.resetMax();
    assert(m.missed == 0 && m.worst.total == 0 && m.maxGap == 0 && m.period == 400000u);

    assert(permille(200000, 400000) == 500 && permille(1, 0) == 0 && permille(4000000000u, 400000) == 10000000u);

    TimeMeter tm = TimeMeter();
    assert(tm.average() == 0);
    tm.add(10, 1); tm.add(50, 7); tm.add(30, 2);
    assert(tm.average() == 30 && tm.max == 50 && tm.maxTag == 7);

    // A kit: its samples are part of it; a sample alone is its own load.
    LoadMeter l = LoadMeter();
    l.begin(LOAD_KIT, 1000, SdCounters{100, 10, 1});
    for (int i = 0; i < 2; i++) { l.begin(LOAD_SAMPLE, 2000, SdCounters{}); l.sample(500); l.end(3000, SdCounters{}); }
    assert(l.finished == 0);
    l.end(6000, SdCounters{900, 30, 5});
    assert(l.finished == 1 && l.last.kind == LOAD_KIT && l.last.us == 5000 && l.last.samples == 2 && l.last.bytes == 1000);
    assert(l.last.sdCycles == 800 && l.last.sdSectors == 20 && l.last.sdCalls == 4);
    l.begin(LOAD_SAMPLE, 0, SdCounters{}); l.sample(7); l.end(9, SdCounters{});
    assert(l.last.kind == LOAD_SAMPLE && l.last.samples == 1 && l.last.us == 9);

    // The data check sees one changed bit and a swapped order.
    uint32_t w[3] = {1, 2, 3};
    const uint32_t h = hashWords(2166136261u, w, 3);
    w[1] ^= 0x80000000u; assert(hashWords(2166136261u, w, 3) != h);
    w[1] = 3; w[2] = 2; assert(hashWords(2166136261u, w, 3) != h);
}
