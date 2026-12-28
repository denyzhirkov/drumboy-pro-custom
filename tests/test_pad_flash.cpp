#include "PadFlash.h"
#include <cassert>
#include <stdint.h>

int main() {
    PadFlash pads[10];
    for (auto& p : pads) assert(!p.update(0, true) && !p.visible());
    // Press pad 3: only index 2 repaints and remains active for 100 ms.
    pads[2].trigger();
    for (int i=0; i<10; i++) assert(pads[i].update(1000,true)==(i==2));
    assert(pads[2].visible());
    assert(!pads[2].update(1099,true));
    assert(pads[2].update(1100,true) && !pads[2].visible());
    assert(!pads[2].update(1101,true));
    // Simultaneous pads, independent timers, retrigger while already visible.
    pads[0].trigger(); pads[9].trigger();
    assert(pads[0].update(2000,true)); assert(pads[9].update(2005,true));
    pads[0].trigger(); assert(!pads[0].update(2060,true) && pads[0].visible());
    assert(pads[9].update(2105,true) && !pads[9].visible());
    assert(!pads[0].update(2159,true));
    assert(pads[0].update(2160,true) && !pads[0].visible());
    // Hidden screen cancels pending and active pulses; no redraw over overlay.
    pads[2].trigger(); assert(!pads[2].update(3000,false) && !pads[2].visible());
    assert(!pads[2].update(3100,true));
    pads[2].trigger(); assert(pads[2].update(3200,true));
    assert(!pads[2].update(3201,false) && !pads[2].visible());
    assert(!pads[2].update(3202,true));
    // Tick wrap, including an event on tick zero.
    pads[2].trigger(); assert(pads[2].update(UINT32_MAX-49,true));
    assert(!pads[2].update(49,true));
    assert(pads[2].update(50,true) && !pads[2].visible());
    pads[2].trigger(); assert(pads[2].update(0,true));
    assert(pads[2].update(100,true));
}
