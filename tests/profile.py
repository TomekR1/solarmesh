"""Inject failures into all seven stages of the saved profile and into RX health."""
from pathlib import Path
import tempfile,subprocess
root=Path(__file__).resolve().parents[1]
s=(root/'src/helpers/radiolib/CustomSX1262Wrapper.h').read_text()
health=(root/'variants/sq6rt/target.cpp').read_text()
body=r'''
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <cstring>
#define SQ6RT_SERVICE
int8_t roofTxLimit(int8_t x){return x>19?19:x;}
struct PacketMillis {uint32_t preambleMillis,payloadMillis;};
struct CustomSX1262{
 int calls=0,bad=0,status=0x50;
 int check(){return ++calls==bad?-707:0;}
 int setFrequency(float){return check();}
 int setSpreadingFactor(uint8_t){return check();}
 int setBandwidth(float){return check();}
 int setCodingRate(uint8_t){return check();}
 int setPreambleLength(uint16_t){return check();}
 int power=0;int setOutputPower(int8_t p){power=p;return check();}
 int setRxBoostedGainMode(bool){return check();}
 void setPreambleMillis(uint32_t){}
 void setMaxPayloadMillis(uint32_t){}
 int getStatus(){return status;}
}radio;
struct Driver{
 CustomSX1262* _radio=&radio;
 unsigned _preamble_sf=0;
 int preambleLengthForSF(unsigned){return 32;}
 PacketMillis calcMaxPacketMillis(int,float,int,int){return {100,400};}
 bool inRx=true;
 bool isInRecvMode(){return inRx;}
'''+s[s.index('  int16_t configureProfile'):s.index('  bool lastRxHadCRC')].replace(' override','')+r'''
}radio_driver;
const int P_LORA_BUSY=1,P_LORA_DIO_1=0,RADIOLIB_SX126X_STATUS_MODE_RX=0x50;
bool pins[2]={};
uint32_t t;
uint32_t millis(){return t;}
int digitalRead(int i){return pins[i];}
const char* reason=nullptr;
void serviceFault(const char* x){reason=x;}
'''+health[health.index('void checkRadioHealth()'):]+r'''
void tick(int n){while(n--){t+=2000;checkRadioHealth();}}
int main(){
 for(int i=0;i<=7;i++){
   radio.bad=i;radio.calls=0;
   assert(radio_driver.configureBoot(869.618f,62.5f,8,8,0,true)==(i?-707:0));
   assert(radio.calls==(i?i:7));
 }
 radio.bad=0;assert(!radio_driver.configureBoot(869.618f,62.5f,8,8,22,true)&&radio.power==19);
 radio.status=0;tick(2);assert(!reason);
 radio.status=0x50;tick(1);radio.status=0;
 pins[0]=true;tick(5);assert(!reason);
 pins[0]=false;radio_driver.inRx=false;tick(5);assert(!reason);
 radio_driver.inRx=true;tick(2);assert(!reason);tick(1);assert(!strcmp(reason,"RX/SPI"));
 reason=nullptr;radio.status=0x50;tick(1);
 pins[1]=true;tick(2);assert(!reason);pins[1]=false;tick(1);
 pins[1]=true;tick(3);assert(!strcmp(reason,"BUSY"));
 puts("PASS: saved profile success and 7 errors, transient RX vs persistent fault, IRQ and TX exclusion, BUSY");
}
'''
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'profile'
    subprocess.run(['g++','-std=c++11','-x','c++','-','-o',exe],input=body,text=True,check=True)
    subprocess.run([exe],check=True)
