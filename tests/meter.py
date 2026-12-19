"""Production INA3221 link code against a simulated chip, bus and power faults."""
import subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
s=(root/'variants/sq6rt/Roof.cpp').read_text()
def part(a,b):return s[s.index(a):s.index(b,s.index(a))]
code=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <Energy.h>
enum{LOW=0,HIGH=1,INPUT_PULLUP=5,PULLUP=4,OUTPUT_OPEN_DRAIN=0x13};
#define PIN_INA_SDA 20
#define PIN_INA_SCL 21
struct Chip {
 bool power=true,connected=true,freeze=false,hold=false,sclShort=false;
 uint16_t conf=0x7127;int resets=0,ready=1,clocks=0;
 uint16_t bus[3]={10000,4000,5000};
 void cycle(){conf=0x7127;hold=false;freeze=false;}
 uint16_t get(uint8_t r){
  if(r==0xfe)return 0x5449;if(r==0xff)return 0x3220;
  if(r==0)return conf;
  if(r==0x0f)return freeze?0:1;
  if(r&1)return 1000;return bus[r/2-1];
 }
 void set(uint16_t v){if(v&0x8000){conf=0x7127;freeze=false;++resets;}else conf=v;}
}chip;
int level[32];bool opened=false;
void pinMode(int,int){assert(!opened);}
void delayMicroseconds(int){}
int digitalRead(int p){
 assert(!opened);
 if(!chip.power)return 0;
 return p==21?!chip.sclShort:!chip.hold;
}
void digitalWrite(int p,int v){
 assert(!opened);
 if(p==21&&v&&!level[21]&&chip.hold&&++chip.clocks>=5){chip.hold=false;chip.clocks=0;}
 level[p]=v;
}
struct Bus {
 uint8_t b[4];int n,reg,at;uint16_t value;
 bool up(){return opened&&chip.power&&chip.connected&&!chip.hold&&!chip.sclShort;}
 bool begin(int a,int c,int){assert(a==20&&c==21&&!opened);opened=true;return true;}
 void end(){opened=false;}
 void setTimeOut(int){}
 void beginTransmission(int a){assert(a==0x40);n=0;}
 void write(uint8_t x){assert(n<4);b[n++]=x;}
 int endTransmission(bool=true){
  if(!up())return 2;
  if(n)reg=b[0];
  if(n==3)chip.set(b[1]<<8|b[2]);
  return 0;
 }
 int requestFrom(int,int){if(!up())return 0;value=chip.get(reg);at=0;return 2;}
 int read(){return at++?value&255:value>>8;}
}Wire;
'''+part('struct Reading {','QueueHandle_t')+part('bool reg16(','void pollMeter(')+r'''
MeterLink l;
int step(){return readMeter(l).state;}
// Passes needed to get a valid sample again, with the time they take.
uint32_t heal(){uint32_t ms=0;for(int i=0;i<10;i++){ms+=l.configured?1000:sensorRetry(l.failures);if(!step())return ms;}assert(0);return 0;}
int main(){
 assert(step()==2&&step()==2&&step()==0&&chip.conf==0x7727);
 for(int i=0;i<1000;i++)assert(step()==0);
 chip.cycle();assert(step()==2&&step()==0);               // short supply dip
 chip.hold=true;assert(step()==9&&!chip.hold);assert(heal()<=12000); // cut in mid-byte
 chip.power=false;for(int i=0;i<500;i++)assert(step()==8);
 chip.power=true;chip.cycle();assert(heal()<=12000);        // long loss, no 5 min wait
 chip.connected=false;for(int i=0;i<50;i++)assert(step()==1);
 chip.connected=true;assert(heal()<=12000);
 chip.sclShort=true;for(int i=0;i<50;i++)assert(step()==9);
 chip.sclShort=false;assert(heal()<=12000);
 int before=chip.resets;chip.freeze=true;
 for(int i=0;i<4;i++)assert(step()==0);
 assert(step()==10);assert(heal()<=5000&&chip.resets==before+1);  // stopped converting
 chip.bus[1]=0;assert(step()==6&&step()==6&&l.configured);
 Reading r=readMeter(l);assert(r.bus[0]==10000&&r.bus[2]==5000);
 chip.bus[1]=4000;assert(step()==0);
 puts("PASS: INA3221 start, supply dip, held SDA, power loss, open wires, shorted SCL, frozen converter and absent battery");
}
'''
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'meter'
    subprocess.run(['g++','-std=c++11','-O2','-Wall','-Ivariants/sq6rt','-x','c++','-','-o',exe],cwd=root,input=code,text=True,check=True)
    subprocess.run([exe],check=True)
