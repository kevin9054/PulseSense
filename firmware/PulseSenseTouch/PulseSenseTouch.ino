// PulseSense | ESP32-S3 + ILI9341 + XPT2046. Same PCMON1 protocol as PCMonitor.
#include <SPI.h>
#include <Preferences.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ILI9341.h>
#include <XPT2046_Touchscreen.h>
#include <stdlib.h>
#include <stdint.h>

// The middle 174 rows are free while waiting. Keep calibration and navigation visible.
#ifdef PULSESENSE_WAIT_GIF
#include "src/WaitPlayer.h"
WaitPlayer waitPlayer;
#endif

Adafruit_ILI9341 lcd(10,9,4);
SPIClass touchBus(HSPI);
XPT2046_Touchscreen touch(15);
Preferences prefs;
GFXcanvas16 band(320,58);  // 37,120 bytes. Blit complete rows, no full-screen allocation.

enum Palette { BG=0x0863, CARD=0x10E5, INK=0xEF9E, DIM=0x9DB8, TRACK=0x21EB,
               SKY=0x467F, MINT=0x46F4, GOLD=0xFE09, LILAC=0xB4FF };
int accents[] = {MINT,SKY,MINT,LILAC};
int page=0, values[8], peaks[8];
bool live=false, prefsOK=false;
uint32_t lastFrame=0, beacon=0, lastPoll=0;
char lineBuffer[96];
int lengthUsed=0;

// 1..4 encode increasing X, decreasing X, increasing Y, decreasing Y.
int axis=0, stage=0, leftX=0, leftY=0;
bool tracking=false, holdHandled=false;
int startX=0, startY=0, endX=0, endY=0, samples=0, travel=0;
uint32_t started=0, lastSeen=0;

struct PointInTime {
  uint32_t when;
  int16_t cpu, gpu, ram, vram;
};
PointInTime history[128];
int head=0, used=0;

void label(int x,int y,int size,int color) {
  band.setCursor(x,y);
  band.setTextColor(color);
  band.setTextSize(size);
}
void beginBand(int color) { band.fillScreen(color); }
void flushBand(int y,int height) {
  lcd.drawRGBBitmap(0,y,band.getBuffer(),320,height);
}
void valueAt(int x,int y,int size,int color,int n,char unit) {
  label(x,y,size,color);
  if(n<0) band.print("--"); else band.print(n);
  band.print(unit);
}
void gauge(int x,int y,int w,int pct,int color) {
  band.fillRect(x,y,w,6,TRACK);
  if(pct>0) band.fillRect(x,y,w*pct/100,6,color);
}
void drawHeader() {
  beginBand(BG);
  band.fillRect(9,7,4,18,accents[page]);
  label(21,9,2,INK);
  if(page==0) band.print("PULSESENSE");
  if(page==1) band.print("CPU / 9800X3D");
  if(page==2) band.print("GPU / 4070S");
  if(page==3) band.print("MEMORY");
  label(231,12,1,live?MINT:GOLD);
  if(live) band.print("LIVE"); else band.print("WAIT USB");
  label(290,12,1,DIM); band.print(page+1); band.print("/4");
  flushBand(0,32);
}
void drawFooter() {
  beginBand(BG);
  if(stage) {
    int x=stage==1?22:297;
    band.drawCircle(x,16,10,GOLD);
    band.drawFastHLine(x-6,16,13,GOLD);
    band.drawFastVLine(x,10,13,GOLD);
    label(65,10,2,GOLD);
    if(stage==1) band.print("1/2 TAP LEFT"); else band.print("2/2 TAP RIGHT");
  } else {
    label(10,10,2,DIM); band.print("<");
    label(300,10,2,DIM); band.print(">");
    for(int i=0;i<4;++i) band.fillRoundRect(108+27*i,13,21,7,3,i==page?accents[i]:TRACK);
  }
  flushBand(206,34);
}
void overview(int row) {
  beginBand(row==1?BG:CARD);
  if(row<2) {
    int i=row*3, color=accents[row+1];
    label(12,12,2,color); band.print(row==0?"CPU":"GPU");
    valueAt(68,12,2,INK,values[i],'C');
    valueAt(155,12,2,INK,values[i+1],'%');
    valueAt(246,12,2,INK,values[i+2],'W');
    gauge(12,40,296,values[i+1],color);
  } else {
    label(12,12,2,LILAC); band.print("RAM");
    valueAt(88,12,2,INK,values[6],'%');
    label(168,12,2,GOLD); band.print("VRAM");
    valueAt(252,12,2,INK,values[7],'%');
    gauge(12,40,140,values[6],LILAC);
    gauge(168,40,140,values[7],GOLD);
  }
  flushBand(32+58*row,58);
}
void details(int row) {
  beginBand(row?BG:CARD);
  int i=(page-1)*3;
  int color=accents[page];
  if(page==3) {
    color=row?GOLD:LILAC;
    label(12,11,2,color); band.print(row?"VRAM":"RAM");
    valueAt(87,6,3,INK,values[6+row],'%');
    label(201,14,1,DIM); band.print("PEAK");
    valueAt(244,10,2,INK,peaks[6+row],'%');
    gauge(12,43,296,values[6+row],color);
  } else if(!row) {
    valueAt(12,10,5,color,values[i],'C');
    label(194,9,1,DIM); band.print("PEAK TEMP");
    valueAt(194,25,3,INK,peaks[i],'C');
  } else {
    label(12,12,1,DIM); band.print("LOAD");
    valueAt(58,7,2,INK,values[i+1],'%');
    label(170,12,1,DIM); band.print("POWER");
    valueAt(240,7,2,INK,values[i+2],'W');
    gauge(12,38,296,values[i+1],color);
  }
  flushBand(32+58*row,58);
}
void graphLine(int field,int color) {
  int px=-1, py=0;
  for(int k=used;k>0;k--) {
    PointInTime &p=history[(head+128-k)%128];
    uint32_t age=lastFrame-p.when;
    if(age>60000) continue;
    int v=field==0?p.cpu:field==3?p.gpu:field==6?p.ram:p.vram;
    if(v<0) {px=-1; continue;}
    int x=307-int(age*294UL/60000UL);
    int y=52-(v>100?100:v)*33/100;
    if(px>=0) {
      band.drawFastHLine(px,py,x-px+1,color);
      if(y!=py) band.drawLine(x,py,x,y,color);
    } else band.drawPixel(x,y,color);
    px=x; py=y;
  }
}
void drawGraph() {
  beginBand(CARD);
  label(12,5,1,DIM);
  if(page==3) band.print("60s   RAM / VRAM   0-100%");
  else band.print("60s   TEMPERATURE   0-100C");
  for(int y=19;y<=52;y+=11) band.drawFastHLine(12,y,296,TRACK);
  if(page==3) { graphLine(6,LILAC); graphLine(7,GOLD); }
  else graphLine(page==1?0:3,accents[page]);
  flushBand(148,58);
}
void showPage() {
  drawHeader();
#ifdef PULSESENSE_WAIT_GIF
  if(!live) { drawFooter(); return; }
#endif
  if(!page) { for(int i=0;i<3;i++) overview(i); }
  else { details(0); details(1); drawGraph(); }
  drawFooter();
}
void clearSession() {
  live=false;
#ifdef PULSESENSE_WAIT_GIF
  waitPlayer.reset();
  lcd.fillRect(0,32,320,174,BG);
#endif
  head=used=0;
  for(int i=0;i<8;i++) values[i]=peaks[i]=-1;
}
void frame(uint32_t now) {
  if(lineBuffer[0]!='M' || lineBuffer[1]!=',') return;
  int a[8];
  char *s=lineBuffer+2;
  for(int i=0;i<8;i++) {
    char *e;
    long v=strtol(s,&e,10);
    int limit=(i==1 || i==4 || i>=6)?100:999;
    if(e==s || v< -1 || v>limit || *e!=(i==7?'\0':',')) return;
    a[i]=int(v);
    s=e+1;
  }
  bool changed[8];
  for(int i=0;i<8;i++) {
    changed[i]=values[i]!=a[i];
    values[i]=a[i];
    if(a[i]>peaks[i]) peaks[i]=a[i];
  }
  history[head]={now,int16_t(a[0]),int16_t(a[3]),int16_t(a[6]),int16_t(a[7])};
  head=(head+1)%128;
  if(used<128) used++;
  lastFrame=now;
  if(!live) {
    live=true;
#ifdef PULSESENSE_WAIT_GIF
    showPage();  // Replace the entire animation even if some fields are missing.
    return;
#else
    drawHeader();
#endif
  }
  if(page==0) {
    if(changed[0]||changed[1]||changed[2]) overview(0);
    if(changed[3]||changed[4]||changed[5]) overview(1);
    if(changed[6]||changed[7]) overview(2);
  } else {
    if(page==3) {
      if(changed[6]) details(0);
      if(changed[7]) details(1);
    } else {
      int i=(page-1)*3;
      if(changed[i]) details(0);
      if(changed[i+1]||changed[i+2]) details(1);
    }
    drawGraph();
  }
}

void finishGesture() {
  tracking=false;
  if(holdHandled || samples<2) return;
  if(stage) {
    if(travel>480) return;  // calibration requires two separate stationary taps
    if(stage==1) {
      leftX=endX; leftY=endY;
      stage=2;
    } else {
      int dx=endX-leftX, dy=endY-leftY;
      if(abs(dx)>1600 && abs(dx)>2*abs(dy)) axis=dx>0?1:2;
      else if(abs(dy)>1600 && abs(dy)>2*abs(dx)) axis=dy>0?3:4;
      else { stage=1; drawFooter(); return; }
      if(prefsOK && prefs.getUChar("axis",0)!=axis) prefs.putUChar("axis",axis);
      stage=0;
    }
    drawFooter();
    return;
  }
  int dx=endX-startX, dy=endY-startY;
  int along=axis<=2?dx:dy, across=axis<=2?dy:dx;
  if(axis==2 || axis==4) along=-along;
  if(abs(along)<630 || abs(along)*2<abs(across)*3) return;
  page=(page+(along<0?1:3))%4;
  showPage();
}
void gesture(bool down,int x,int y,uint32_t now) {
  if(!down) {
    if(tracking && now-lastSeen>=40) finishGesture();
    return;
  }
  if(!tracking) {
    tracking=true; holdHandled=false;
    startX=x; startY=y;
    samples=travel=0;
    started=now;
  }
  lastSeen=now;
  samples++;
  endX=x; endY=y;
  int d=abs(x-startX)+abs(y-startY);
  if(d>travel) travel=d;
  if(!holdHandled && travel<350 && now-started>=1800) {
    stage=1;
    holdHandled=true;
    drawFooter();
  }
}
void pollTouch(uint32_t now) {
  if(now-lastPoll<10) return;
  lastPoll=now;
  if(digitalRead(18)==LOW && touch.touched()) {
    TS_Point p=touch.getPoint();
    if(p.z>0 && p.x>0 && p.y>0 && p.x<4095 && p.y<4095) {
      gesture(true,p.x,p.y,now);
      return;
    }
  }
  gesture(false,0,0,now);
}
void setup() {
  Serial.begin(115200);
  SPI.begin(12,-1,11,10);
  lcd.begin(10000000);
  lcd.setRotation(1);
  if(!band.getBuffer()) {
    lcd.fillScreen(BG);
    lcd.setTextColor(GOLD);
    lcd.setCursor(10,20);
    lcd.print("Canvas allocation failed");
    return;
  }
  band.setTextWrap(false);
  pinMode(18,INPUT_PULLUP);
  touchBus.begin(14,17,16,15);  // CLK, T_DO, T_DIN, T_CS
  touch.begin(touchBus);
  touch.setRotation(1);
  prefsOK=prefs.begin("ps-touch",false);
  if(prefsOK) axis=prefs.getUChar("axis",0);
  stage=axis>=1 && axis<=4?0:1;
  clearSession();
  showPage();
}
void loop() {
  if(!band.getBuffer()) return;
  uint32_t now=millis();
  if(live && now-lastFrame>5000) {clearSession(); showPage();}
  while(Serial.available()) {
    char ch=Serial.read();
    if(ch=='\n') {
      if(lengthUsed>0 && lengthUsed<95) {
        lineBuffer[lengthUsed]=0;
        frame(millis());
      }
      lengthUsed=0;
    } else if(ch==0) lengthUsed=95;
    else if(ch!='\r' && lengthUsed<95) lineBuffer[lengthUsed++]=ch;
  }
  now=millis();
  if(now-beacon>=1000) {Serial.println("PCMON1"); beacon=now;}
  pollTouch(now);
#ifdef PULSESENSE_WAIT_GIF
  if(!live) waitPlayer.tick(lcd,millis(),174);
#endif
}
