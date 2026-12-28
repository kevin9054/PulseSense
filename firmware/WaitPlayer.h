#pragma once
#include <stdint.h>
#include <Adafruit_ILI9341.h>
#include "WaitFrames.h"

// The offline tool bundles both headers in the generated sketch's src/ directory.
static_assert(WA_W > 0 && WA_W <= 320 && WA_H > 0 && WA_H <= 174, "Invalid image size");
static_assert(WA_NBYTES + 1 == sizeof(waBytes), "Incomplete frame data");

class WaitPlayer {
  uint16_t pixels[8 * WA_W];
  uint32_t pos = 0, started = 0, duration = 0;
  int row = 0;
  bool failed = false;

  uint8_t nextByte() {
    return uint8_t(waBytes[pos++]);
  }

  uint16_t color() {
    uint16_t lo = nextByte();
    return lo | (uint16_t(nextByte()) << 8);
  }

  // Each packet stores 1..128 pixels. Bit 7 repeats one RGB565 value.
  bool decodeRow(uint16_t *dst) {
    int x = 0;
    while (x < WA_W) {
      if (pos >= WA_NBYTES) return false;
      uint8_t tag = nextByte();
      int count = (tag & 127) + 1;
      bool run = tag & 128;
      if (count > WA_W - x || pos + (run ? 2 : 2 * count) > WA_NBYTES) return false;
      if (run) {
        uint16_t value = color();
        while (count--) dst[x++] = value;
      } else {
        while (count--) dst[x++] = color();
      }
    }
    return true;
  }

public:
  void reset() {
    pos = started = duration = 0;
    row = 0;
    failed = false;
  }

  // Yield to serial input and touch after at most eight rows, even on the first frame.
  void tick(Adafruit_ILI9341 &lcd, uint32_t now, int areaHeight) {
    if (failed) return;
    if (row == 0) {
      if (uint32_t(now - started) < duration) return;
      if (pos == WA_NBYTES) pos = 0;
      if (pos + 4 > WA_NBYTES) { failed = true; return; }
      started = now;
      duration = 0;
      for (int k = 0; k < 4; k++) duration |= uint32_t(nextByte()) << (8 * k);
    }
    int rows = WA_H - row;
    if (rows > 8) rows = 8;
    for (int i = 0; i < rows; i++) {
      if (!decodeRow(pixels + i * WA_W)) { failed = true; return; }
    }
    lcd.drawRGBBitmap((320 - WA_W) / 2, 32 + (areaHeight - WA_H) / 2 + row,
                      pixels, WA_W, rows);
    row += rows;
    if (row == WA_H) row = 0;
  }
};
