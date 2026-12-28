// Native protocol harness for both fixed-display builds. No hardware IO.
#include <cassert>
#include <cstdio>
#include <iostream>
#include <string>
#include "wait_usb.h"

WaitCapture waiting;

unsigned long clockMs = 0;
unsigned long millis() { return clockMs; }

struct FakeSerial {
    std::string input, beaconText;
    size_t cursor = 0;
    void begin(int baud) { assert(baud == 115200); }
    bool available() { return cursor < input.size(); }
    char read() { return input.at(cursor++); }
    void println(std::string s) { beaconText = s; }
} Serial;

struct FakeSPI {
    void begin(int sck, int miso, int mosi, int cs) {
        assert(sck == 12 && miso == -1 && mosi == 11 && cs == 10);
    }
} SPI;

struct Adafruit_ILI9341 {
    Adafruit_ILI9341(int cs, int dc, int rst) {
        assert(cs == 10 && dc == 9 && rst == 4);
    }
    void begin(int) {}
    void setRotation(int) {}
    void fillScreen(int) {}
    void setTextSize(int) {}
    void setCursor(int, int) {}
    void setTextColor(int) {}
    void fillRect(int, int, int, int, int) {}
    void drawRGBBitmap(int x,int y,uint16_t *p,int w,int h) { waiting.draw(x,y,p,w,h); }
    void drawFastHLine(int, int, int, int) {}
    template<typename T> void print(T) {}
};

#ifdef TEST_WAIT_GIF
#include "PCMonitorGIF/PCMonitorGIF.ino"
#else
#include "../firmware/PCMonitor/PCMonitor.ino"
#endif

void feed(std::string s) {
    Serial.input = s;
    Serial.cursor = 0;
    loop();
}

int main() {
    setup();
    assert(!live);
#ifdef TEST_WAIT_GIF
    waiting.top = 131;
    waiting.exercise(clockMs,live,loop,feed);
#endif
    clockMs = 1000;
    loop();
    assert(Serial.beaconText == "PCMON1");
    feed("M,1,2\nM,40,2,3,40,2,3,4,5x\nM,1000,2,3,4,5,6,7,8\n");
    feed(std::string(120, 'a') + "\n");
    assert(!live);
    feed("M,51,0,38,");
    assert(!live);
    feed("46,0,12,55,-1\r\n");
    assert(live && oldValue[0] == 51 && oldValue[7] == -1);
    clockMs += 5000;
    loop();
    assert(live);
    clockMs++;
    loop();
    assert(!live);
    for (int v : oldValue) assert(v == -1);
    // Roundtrip the Python sender through the original loop and parser.
    std::string line;
    while (std::getline(std::cin, line)) {
        clockMs += 3000;
        feed(line + "\n");
        assert(live && lastFrame == clockMs);
        std::cout << "M";
        for (int v : oldValue) std::cout << "," << v;
        std::cout << "\n";
    }
}
