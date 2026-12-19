"""Compile the actual board startup functions against a deterministic fake SX1262."""
from pathlib import Path
import tempfile,subprocess
root=Path(__file__).resolve().parents[1]
s=(root/'variants/sq6rt/target.cpp').read_text()
main=(root/'examples/simple_repeater/main.cpp').read_text()
assert main.index('radio_init()')<main.index('roofBoot()')<main.index('roofReady()')
assert main.index('serviceUSB(')<main.index('if (serviceFailed())',main.index('void loop()'))
src=r'''
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <vector>
using namespace std;
constexpr int E22P_EN=10, P_LORA_BUSY=1,P_LORA_NSS=7,OUTPUT=1,HIGH=1,LOW=0;
constexpr int RADIOLIB_ERR_SPI_CMD_FAILED=-707,RADIOLIB_ERR_SPI_CMD_INVALID=-706;
constexpr int LORA_TX_POWER=0,LORA_SF=8,RADIOLIB_SX126X_SYNC_WORD_PRIVATE=0x12;
constexpr int SX126X_CURRENT_LIMIT=140,SX126X_RX_BOOSTED_GAIN=1;
constexpr float LORA_FREQ=869.618f,LORA_BW=62.5f;
#define SQ6RT_BOARD_TAG "SQ6RT-C3-E22P"
struct {void begin(){}} rtc_clock;
struct {void println(const char*){}void printf(const char*,const char*){}} Serial;
int en=1,spi=0,calls,failCount,failCode,dioError;
vector<int> clocks;
vector<float> volts;
void delay(int){}
int digitalRead(int){return 0;}
void digitalWrite(int pin,int level){if(pin==E22P_EN)en=level;}
void pinMode(int,int){}
extern uint32_t sq6rtTcxoUs;
void sq6rtTrace(uint8_t,uint8_t,int16_t);
struct CustomSX1262 {
 bool std_init(int*);
 int begin(float,float,int,int,int,int power,int,float v,bool){
   assert(!en && !power);
   clocks.push_back(sq6rtTcxoUs);volts.push_back(v);
   ++calls;
   if(calls<=failCount){
     sq6rtTrace(0x89,0x24,0);sq6rtTrace(0xc0,0x2a,failCode);
     return failCode;
   }
   return 0;
 }
 int setCRC(int){return 0;}
 int setCurrentLimit(int i){assert(i==140);return 0;}
 int setDio2AsRfSwitch(bool on){assert(on&&!en);return dioError;}
 int setRxBoostedGainMode(int){return 0;}
} radio;
'''+s[s.index('uint32_t sq6rtTcxoUs'):s.index('mesh::LocalIdentity')]+r'''
bool CustomSX1262::std_init(int*){return sq6rtBegin(*this,1.8f,8,false);}
void test(int count,int cause,int dio,bool ok,int attempts){
 calls=0; failCount=count; failCode=cause;dioError=dio;clocks.clear();volts.clear();
 assert(radio_init()==ok);
 assert(calls==attempts && en==ok);
 for(int i=0;i<attempts;i++)assert(volts[i]==(i<3?1.8f:0.0f));
}
int main(){
 test(0,0,0,true,1);
 test(2,-707,0,true,3);
 assert((clocks==vector<int>{5000,15000,30000}));
 test(3,-706,0,true,4);assert(strstr(radioInfo(),"XTAL"));
 test(4,-707,0,false,4);assert(strstr(radioInfo(),"SPI=89>C0 st=2A"));
 test(4,-2,0,false,3);
 test(0,0,-707,false,3);assert(strstr(radioInfo(),"DIO2"));
 puts("PASS: boot order, USB fault route, TCXO retry, XTAL, missing chip, SPI trace, DIO2 and RF gate");
}
'''
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'radio'
    subprocess.run(['g++','-std=c++11','-x','c++','-','-o',exe],input=src,text=True,check=True)
    subprocess.run([exe],check=True)
