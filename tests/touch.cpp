// Native integration harness. Pin roles and drawing bounds are part of the test.
#include <cassert>
#include <cstdint>
#include <string>
#include <iostream>
#include <sstream>
#include <cstdlib>
#include "wait_usb.h"

WaitCapture waiting;

enum { HSPI, INPUT_PULLUP, LOW=0 };
uint32_t clockMs;
uint32_t millis(){return clockMs;}
void pinMode(int p,int m){assert(p==18 && m==INPUT_PULLUP);}
int digitalRead(int p){assert(p==18);return 1;}

struct SPIClass {
  int bus;
  SPIClass(int n): bus(n) {}
  void begin(int clk,int miso,int mosi,int cs){
    if(bus==HSPI) assert(clk==14 && miso==17 && mosi==16 && cs==15);
    else assert(clk==12 && miso==-1 && mosi==11 && cs==10);
  }
} SPI(99);
struct TS_Point {int x,y,z;};
struct XPT2046_Touchscreen {
  XPT2046_Touchscreen(int n){assert(n==15);}
  void begin(SPIClass &port){assert(port.bus==HSPI);}
  void setRotation(int n){assert(n==1);}
  bool touched(){return false;}
  TS_Point getPoint(){return {0,0,0};}
};
struct Preferences {
  int saved=0;
  bool begin(std::string,bool){return true;}
  int getUChar(std::string,int){return saved;}
  void putUChar(std::string,int n){saved=n;}
};
struct SerialMock {
  std::string input, last;
  void begin(int n){assert(n==115200);}
  void println(std::string s){last=s;}
  bool available(){return !input.empty();}
  char read(){char c=input[0];input.erase(0,1);return c;}
} Serial;
struct GFXcanvas16 {
  uint16_t pix[320*58];
  int x=0,y=0,size=1,bottom=0;
  GFXcanvas16(int w,int h){assert(w==320 && h==58);}
  uint16_t *getBuffer(){return pix;}
  void setTextWrap(bool){}
  void setCursor(int a,int b){x=a;y=b;}
  void setTextColor(int){}
  void setTextSize(int s){size=s;}
  void fillScreen(int){bottom=0;}
  void edge(int a,int b){
    assert(a>=0 && a<320 && b>=0 && b<58);
    if(b>bottom)bottom=b;
  }
  void fillRect(int a,int b,int w,int h,int){edge(a,b);edge(a+w-1,b+h-1);}
  void drawCircle(int a,int b,int r,int){edge(a-r,b-r);edge(a+r,b+r);}
  void drawFastHLine(int a,int b,int w,int c){fillRect(a,b,w,1,c);}
  void drawFastVLine(int a,int b,int h,int c){fillRect(a,b,1,h,c);}
  void fillRoundRect(int a,int b,int w,int h,int,int c){fillRect(a,b,w,h,c);}
  void drawLine(int a,int b,int c,int d,int){edge(a,b);edge(c,d);}
  void drawPixel(int a,int b,int){edge(a,b);}
  template<typename T> void print(T n){
    std::ostringstream out;
    out<<n;
    x+=6*size*int(out.str().size());
    edge(x-1,y+8*size-1);
  }
};
extern GFXcanvas16 band;
struct Adafruit_ILI9341 {
  Adafruit_ILI9341(int a,int b,int c){assert(a==10 && b==9 && c==4);}
  void begin(int){}
  void setRotation(int){}
  void fillScreen(int){}
  void fillRect(int x,int y,int w,int h,int){assert(x==0 && y==32 && w==320 && h==174);}
  void setTextColor(int){}
  void setCursor(int,int){}
  void print(std::string){}
  void drawRGBBitmap(int x,int y,uint16_t *p,int w,int h){
    if(w!=320) { waiting.draw(x,y,p,w,h); return; }
    assert(y>=0 && y+h<=240 && x==0 && w==320 && band.bottom<h);
  }
};

#ifdef TEST_WAIT_GIF
#include "PulseSenseTouchGIF/PulseSenseTouchGIF.ino"
#else
#include "../firmware/PulseSenseTouch/PulseSenseTouch.ino"
#endif

void stroke(int x,int y,int u,int v){
  gesture(true,x,y,clockMs+=10);
  gesture(true,u,v,clockMs+=50);
  gesture(false,0,0,clockMs+=15); // brief contact loss
  assert(tracking);
  gesture(false,0,0,clockMs+=30);
  assert(!tracking);
}
void calibrate(int code){
  stage=1;
  bool swapped=code>2, reverse=code%2==0;
  int a=reverse?3600:400,b=4000-a;
  int x=swapped?3450:a, y=swapped?a:3450;
  stroke(x,y,x,y);
  assert(stage==2);
  x=swapped?3450:b;y=swapped?b:3450;
  stroke(x,y,x,y);
  assert(stage==0 && prefs.saved==code);
  setup();
  assert(stage==0 && axis==code);
  page=0;
  stroke(x,y,swapped?3450:a,swapped?a:3450);
  assert(page==1);
  stroke(swapped?3450:a,swapped?a:3450,x,y);
  assert(page==0);
}
int main(){
  setup();
  assert(stage==1);
#ifdef TEST_WAIT_GIF
  waiting.top=114;
  waiting.exercise(clockMs,live,loop,[](std::string s){Serial.input=s;loop();});
  assert(stage==1);
#endif
  stroke(410,3520,410,3520);stroke(430,3500,430,3500);
  assert(stage==1);
  for(int code=1;code<=4;code++) calibrate(code);
  calibrate(1);
  stroke(200,500,290,480);stroke(400,500,500,3200);stroke(200,500,2500,3000);
  assert(page==0);
  stroke(500,2100,3200,2100);
  assert(page==3);
  stroke(3200,2100,500,2100);
  assert(page==0);
  gesture(true,500,500,clockMs+=20);
  gesture(true,500,500,clockMs+=1900);
  gesture(false,0,0,clockMs+=55);
  assert(stage==1);
  calibrate(1);
  Serial.input="M,999,100,999,999,100,999,100,100\n";
  loop();
  assert(live && used==1);
  for(int i=0;i<4;i++) {page=i;showPage();}
  Serial.input="M,99,101,0,44,0,15,1,1\nM,1,2\n";
  loop();assert(used==1);
  clockMs+=5001;
  loop();
  assert(!live && used==0 && peaks[0]==-1 && Serial.last=="PCMON1");
  clockMs=UINT32_MAX-1500;
  std::string s;
  int n=0;
  while(std::getline(std::cin,s)) {
    if(n%15==0) stroke(3500,2000,500,2000);
    clockMs+=1000;
    Serial.input=s+"\r\n";
    loop();
    assert(live && lastFrame==clockMs);
    std::cout<<"M";
    for(int x:values) std::cout<<","<<x;
    std::cout<<"\n";
    n++;
  }
  assert(used==128);
}
