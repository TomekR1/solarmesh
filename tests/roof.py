"""Accelerated clock tests of production roofTick, measure and history functions."""
import os,subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
s=(root/'variants/sq6rt/Roof.cpp').read_text()
def part(a,b):return s[s.index(a):s.index(b,s.index(a))]
code=r'''
#include <cassert>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <atomic>
#include <algorithm>
#include <vector>
#include <Energy.h>
using std::max;
using QueueHandle_t=bool;
#define RTC_NOINIT_ATTR
static uint32_t t;
void saveStations(){}
int inaCalls,samples;void flightIna(int){++inaCalls;}void flightSample(){++samples;}void flightTick(){}
bool txChanged=false;int applied;void applyTx(){++applied;}
void upkeep(){}
bool proven=true;
bool wifiProven(){return proven;}
uint32_t millis(){return t;}
int mark,failed,alarm,finish;
bool statusOK=true,markOK=true,waitingReading=false;
const int P_LORA_BUSY=1,P_LORA_DIO_1=0,RADIOLIB_SX126X_STATUS_MODE_RX=0x50,ESP_OK=0;
int digitalRead(int){return 0;}
struct {bool isInRecvMode(){return true;}int getNoiseFloor(){return -114;}}radio_driver;
struct {int getStatus(){return statusOK?0x50:0;}} radio;
int esp_ota_mark_app_valid_cancel_rollback(){++mark;return markOK?0:1;}
void esp_task_wdt_reset(){}
int gone,lost,back;
void record(const char* x,int){if(!strcmp(x,"Low mV"))++alarm;if(!strcmp(x,"No battery mV"))++gone;if(!strcmp(x,"INA lost"))++lost;if(!strcmp(x,"INA back s"))++back;}
void serviceFault(const char* x){assert(!strcmp(x,"OTA"));++failed;}
void finishResume(){++finish;}
void loadMeter(){}
bool writing=false;
bool roofUploading(){return writing;}
std::vector<uint8_t> slots[2];
struct File {
 std::vector<uint8_t>* data;
 operator bool(){return true;}
 size_t size(){return data->size();}
 size_t read(uint8_t *p,size_t n){assert(size()==n);memcpy(p,data->data(),n);return n;}
 size_t write(uint8_t *p,size_t n){data->assign(p,p+n);return n;}
 void close(){}
};
struct {bool full=false;
 size_t totalBytes(){return 100000;}
 size_t usedBytes(){return full?99999:512;}
 File open(const char* path,const char*){return File{&slots[path[7]-'0']};}
 bool exists(const char* path){return !slots[path[7]-'0'].empty();}
}SPIFFS;
'''+part('struct Meter {','struct Report {')+part('void measure();','struct Peer {')+r'''
Reading input;
bool xQueueReceive(bool,Reading* p,int){
 if(!waitingReading)return false;
 waitingReading=false;*p=input;return true;
}
'''+part('void roofTick()', 'void roofRx(')+part('void noteMeter(int','String summary()')+r'''
void push(int seconds=1,int jump=1){
 t+=1000u*seconds;input.sequence+=jump;input.at=t;waitingReading=true;
 roofTick();
}
int main(int argc,char** argv){
 ready=measurements=pending=true;
 for(int r:meter.shunt)assert(r==100);
 for(int &r:meter.shunt)r=50;
 if(argc>1){
   statusOK=false;
   for(int i=1;i<=121;i++){t=i*1000;roofTick();}
   assert(!mark&&pending&&failed==1);
   puts("PASS: missing RX beyond 120 s rejects pending boot");return 0;
 }
 if(getenv("NOWIFI")){
   proven=false;
   for(int i=1;i<=600;i++){t=i*1000;roofTick();}
   assert(!mark&&pending&&!failed);
   t=601000;roofTick();assert(failed==1);
   puts("PASS: image without home Wi-Fi is held for 10 min, then rejected");return 0;
 }
 markOK=false;
 for(int i=1;i<=62;i++){t=i*1000;roofTick();}
 assert(mark==1&&pending&&!checkedRx);
 markOK=true;t+=1000;roofTick();assert(mark==2&&finish==1&&!pending&&checkedRx);
 input.bus[0]=10000;input.bus[1]=4000;input.bus[2]=5000;
 input.shunt[0]=10000;input.shunt[1]=5000;input.shunt[2]=1000;
 txChanged=true;push();push();assert(applied==1&&!txChanged);double before=rails[0].input;push(1,2);
 assert(gaps==1&&rails[0].input==before);
 push(4);assert(gaps==2&&rails[0].input==before);
 input.state=1;push();assert(!sample);
 input.state=0;push();assert(sample&&rails[0].input==before);
 input.bus[1]=3000;push();push();assert(alarm==1&&lowBattery);
 input.bus[1]=3352;push();assert(lowBattery);input.bus[1]=4000;push();assert(!lowBattery);
 // Battery cut off: panel and 5 V stay visible, its minimum is not spoiled.
 assert(lost==1&&back==1);
 const float low=minV;const double pv=rails[0].input,out=rails[2].input;
 input.state=6;input.bus[1]=0;input.shunt[1]=0;push();push();
 assert(sample&&sensorState==6&&lowBattery&&gone==1&&alarm==1&&minV==low);
 assert(rails[0].v>9&&rails[0].input>pv&&rails[2].input>out);
 input.state=0;input.bus[1]=4000;input.shunt[1]=5000;push();assert(!lowBattery&&sensorState==0);
 meterEpoch=0;measuredMs=5000;
 const double initial=rails[0].input;
 const uint64_t ms0=measuredMs;assert(ms0==5000);
 const int count=60*24*3600;
 for(int i=0;i<count;i++)push();
 assert(fabs(rails[0].input-initial-14400.)<0.01);
 assert(measuredMs-ms0==uint64_t(count)*1000);
 assert(head==0&&day6==4&&hour6==0);
 for(int i=1;i<24;i++)assert(per[i].count==3600&&per[i].ms==3600000);
 for(int i=0;i<7;i++)if(i!=day6)assert(days6[i].ms==86400000&&fabs(days6[i].pv-240.)<0.001);
 assert(generation==2880&&saveStatus==1);
 auto seq=generation;slots[seq&1][180]^=1;generation=0;
 restoreHistory();assert(generation==seq-1);
 writing=true;lastSave=t-1800000;checkpoint();assert(generation==seq-1);
 writing=false;SPIFFS.full=true;checkpoint();assert(generation==seq-1&&saveStatus==-1);
 meter.shunt[1]=100;generation=0;restoreHistory();assert(generation==0);
 puts("PASS: 60 simulated days, 5184000 readings, 32-bit rollover, 2880 checkpoints, damaged snapshot, calibration, full storage, OTA hold, low voltage, lost readings and boot confirmation");
}
'''
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'roof'
    subprocess.run(['g++','-std=c++11','-O2','-Ivariants/sq6rt','-x','c++','-','-o',exe],cwd=root,input=code,text=True,check=True)
    subprocess.run([exe,'bad-rx'],check=True)
    subprocess.run([exe],check=True,env={**os.environ,'NOWIFI':'1'})
    subprocess.run([exe],check=True)
