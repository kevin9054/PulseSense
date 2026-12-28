// Shared desktop assertions for the two exported sketches. See wait_usb.js.
#pragma once
#include <cassert>
#include <cstdint>

struct WaitCapture {
  int strips = 0, top = 0;
  uint16_t left = 0;

  void draw(int x, int y, uint16_t *pixels, int w, int h) {
    assert(x == 158 && w == 3);
    assert((y == top && h == 8) || (y == top + 8 && h == 1));
    strips++;
    left = pixels[0];
    for (int i = 0; i < h; i++) {
      assert(pixels[3*i] == left);
      assert(pixels[3*i+1] == 0xf800 && pixels[3*i+2] == 0x001f);
    }
  }

  template<class Clock, class Tick, class Send>
  void exercise(Clock &now, bool &live, Tick tick, Send send) {
    now = UINT32_MAX - 50;
    tick();
    assert(strips == 1 && left == 0xf800);
    tick();
    assert(strips == 2);
    now = 58;  // 109 ms across the counter wrap
    tick();
    assert(strips == 2);
    now++;
    tick();
    assert(strips == 3 && left == 0x07e0);
    send("M,1,2\n");
    assert(strips == 4 && !live);
    now += 239;
    tick();
    assert(strips == 4);
    now++;
    tick();
    assert(strips == 5 && left == 0xf800);
    send("M,-1,-1,-1,-1,-1,-1,-1,-1\n");  // interrupt a partial frame
    assert(live && strips == 5);
    now += 5000;
    tick();
    assert(live && strips == 5);
    now++;
    tick();
    assert(!live && strips == 6 && left == 0xf800);
  }
};
