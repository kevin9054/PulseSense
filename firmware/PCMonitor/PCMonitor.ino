#include <SPI.h>
#include <Adafruit_GFX.h>
#include <Adafruit_ILI9341.h>

// Enabled by the offline GIF exporter. The original sketch remains standalone.
#ifdef PULSESENSE_WAIT_GIF
#include "src/WaitPlayer.h"
WaitPlayer waitPlayer;
#endif

Adafruit_ILI9341 lcd(10,9,4);
int oldValue[8];
unsigned long lastFrame=0, beacon=0;
bool live=false;
char buf[96];
int pos=0;

void statusBar(bool online) {
  lcd.fillRect(211,6,109,20,0);
  lcd.setTextSize(2);
  lcd.setCursor(218,8);
  lcd.setTextColor(online?0x57EE:0xFD87);
  if(online) lcd.print("LIVE"); else lcd.print("WAIT USB");
}
void metric(int i,int value) {
  if(oldValue[i]==value) return;
  oldValue[i]=value;
  int x[]={10,114,218,10,114,218,10,170};
  int y=i<3?56:i<6?132:207;
  int c=i<3?0x46DF:i<6?0x7F32:0xFCB0;
  lcd.fillRect(x[i],y,100,27,0);
  lcd.setCursor(x[i],y);
  lcd.setTextColor(c);
  lcd.setTextSize(3);
  if(value<0) lcd.print("--"); else lcd.print(value);
  lcd.setTextSize(2);
  lcd.print(i>=6 || i%3==1?'%':i%3==0?'C':'W');
}
void drawTitle() {
  lcd.fillScreen(0);
  lcd.setTextSize(2);
  lcd.setTextColor(0xFFFF);
  lcd.setCursor(10,8); lcd.print("PC MONITOR");
}
void drawMonitor() {
  drawTitle();
  lcd.setCursor(10,34); lcd.print("RYZEN 7 9800X3D");
  lcd.setCursor(10,110); lcd.print("RTX 4070 SUPER");
  lcd.setCursor(10,184); lcd.print("RAM");
  lcd.setCursor(170,184); lcd.print("VRAM");
  for(int y=93;y<=169;y+=76) lcd.drawFastHLine(10,y,300,0x328A);
  // Invalidate the cache so even missing values (-1) are redrawn after a GIF.
  for(int i=0;i<8;i++) oldValue[i]=-2;
}
void clearValues() {
#ifdef PULSESENSE_WAIT_GIF
  waitPlayer.reset();
  drawTitle();
  for(int i=0;i<8;i++) oldValue[i]=-1;
#else
  for(int i=0;i<8;i++) metric(i,-1);
#endif
  statusBar(false);
}
void setup(){
  Serial.begin(115200);
  SPI.begin(12,-1,11,10);
  lcd.begin(10000000);
  lcd.setRotation(1);
#ifndef PULSESENSE_WAIT_GIF
  drawMonitor();
#endif
  clearValues();
}
void frame(){
  int a[8]; char extra;
  if(sscanf(buf,"M,%d,%d,%d,%d,%d,%d,%d,%d%c",&a[0],&a[1],&a[2],&a[3],&a[4],&a[5],&a[6],&a[7],&extra)!=8) return;
  for(int i=0;i<8;i++) if(a[i]<-1 || a[i]>999) return;
  if(!live) {
#ifdef PULSESENSE_WAIT_GIF
    drawMonitor();
#endif
    statusBar(true);
  }
  live=true;
  lastFrame=millis();
  for(int i=0;i<8;i++) metric(i,a[i]);
}
void loop(){
  while(Serial.available()){
    char ch=Serial.read();
    if(ch=='\n'){
      if(pos<95){buf[pos]=0;frame();}
      pos=0;
    } else if(ch!='\r' && pos<95) buf[pos++]=ch;
  }
  if(live && millis()-lastFrame>5000){live=false;clearValues();}
  if(millis()-beacon>=1000){Serial.println("PCMON1");beacon=millis();}
#ifdef PULSESENSE_WAIT_GIF
  if(!live) waitPlayer.tick(lcd,millis(),208);
#endif
}
