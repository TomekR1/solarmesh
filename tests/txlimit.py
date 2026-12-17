"""Transmit power limit: production code, resets and clock steps on air."""
import subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
s=(root/'variants/sq6rt/Roof.cpp').read_text()
def part(a,b):return s[s.index(a):s.index(b,s.index(a))]
code=r'''
#include <cassert>
#include <algorithm>
#include <ctime>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
using std::max;using std::min;
#define RTC_NOINIT_ATTR
enum{ESP_RST_POWERON=1,ESP_RST_SW=3,ESP_RST_PANIC,ESP_RST_INT_WDT,ESP_RST_TASK_WDT,ESP_RST_WDT,ESP_RST_BROWNOUT=9};
uint32_t t=100000;uint32_t millis(){return t;}
int nvs=-99;char last[40];
struct Preferences{bool begin(const char*,bool=false){return true;}
 int autoNvs=1;static int&av(){static int x=1;return x;}size_t putBool(const char*,bool v){av()=v;return 1;}bool getBool(const char*,bool){return av();}
 size_t putChar(const char*,int v){nvs=v;return 1;}int getChar(const char*,int d){return nvs==-99?d:nvs;}};
#include <FlightLog.h>
struct{uint32_t magic,up,tx,inaLost,inaNear,clock,heap;}trace;uint32_t txEnd;bool txEver=false,synced=false;FlightLog flight;
uint64_t rtcTicks=1;uint64_t rtc_time_get(){return rtcTicks;}uint32_t rtc_clk_slow_freq_get_hz(){return 150000;}
void pass(uint32_t ms){extern uint32_t t;t+=ms;rtcTicks+=ms*137ull;}   // the RC oscillator runs 9% slow
int restarted=0;void roofRestart(const char*,int){++restarted;}
const char flightNew[]="/tmp/f.a",flightOld[]="/tmp/f.b";bool ready=false,pending,up;bool roofUploading(){return up;}
struct P{int8_t tx_power_dbm=22;}prefs;struct{P*getNodePrefs(){return &prefs;}}the_mesh;
int constrain(int x,int a,int b){return x<a?a:x>b?b:x;}
'''+part('RTC_NOINIT_ATTR uint32_t onAir;','void record(const char *event,int code) {')+r'''
void record(const char*x,int n){snprintf(last,40,"%s %d",x,n);}
'''+part('bool roofQuiet() {','// Time since the last transmission')+part('void roofTxMax(const char','void roofBoot() {')+part('// Time since the last transmission','void flightSample()')+part('// The RTC counter runs','static void flightBoot(')+'void boot(int why){txMax=txFull;txUsed=0;txChanged=false;*last=0;\n'+part('  {\n    Preferences limit;','  // Power loss resets')+'}\n'+r'''
int main(){
 // Normal traffic and restarts outside a transmission change nothing.
 boot(ESP_RST_POWERON);assert(roofTxLimit(22)==22);
 for(int i=0;i<1000;i++){roofTx(true);t+=400;roofTx(false);t+=600;}
 boot(ESP_RST_INT_WDT);assert(txMax==22&&!*last);
 // A planned restart on air is no fault, a crash on air is.
 roofTxLimit(22);roofTx(true);boot(ESP_RST_SW);assert(txMax==22);
 roofTxLimit(22);roofTx(true);boot(ESP_RST_INT_WDT);
 assert(txMax==19&&!strcmp(last,"TX reset, max dBm 19")&&roofTxLimit(22)==19&&roofTxLimit(5)==5);
 boot(ESP_RST_INT_WDT);assert(txMax==19);                // same mark never counts twice
 // Clock stepping back while on air.
 roofTxLimit(22);roofTx(true);t-=24000;roofTx(false);assert(txMax==16&&txChanged);
 for(int i=0;i<9;i++){roofTxLimit(22);roofTx(true);boot(ESP_RST_BROWNOUT);}assert(txMax==10);
 onAir=0xdeadbeef;boot(ESP_RST_PANIC);assert(txMax==10);  // random memory after power-on
 char r[150];roofTxMax("99",r);assert(txMax==10&&!strncmp(r,"Err",3));
 roofTxMax("22",r);assert(txMax==22&&txChanged);roofTxMax("",r);assert(!strcmp(r,"TX max 22 dBm, set 22 dBm, auto on"));
 // Owner keeps the power for tests: recorded, not lowered, also after restarts.
 roofTxAuto("maybe",r);assert(!strncmp(r,"Err",3)&&txAuto);
 roofTxMax("13",r);roofTxAuto("off",r);assert(!strcmp(r,"TX max 22 dBm, set 22 dBm, auto off"));
 for(int i=0;i<5;i++){roofTxLimit(22);roofTx(true);boot(ESP_RST_INT_WDT);assert(txMax==22&&!txAuto&&!strcmp(last,"TX reset, max dBm 22"));}
 roofTxAuto("on",r);assert(txAuto);roofTxLimit(22);roofTx(true);boot(ESP_RST_INT_WDT);assert(txMax==19);roofTxMax("22",r);
 t=0xffffff00u;roofTxLimit(22);roofTx(true);t+=400;roofTx(false);assert(txMax==22);  // 49 day wrap
 assert(!roofQuiet());up=true;assert(roofQuiet());up=false;pending=true;assert(roofQuiet());
 // Flight recorder: faults on air are counted apart from the others.
 flightIna(0);pass(5000);flightIna(9);assert(trace.inaLost==1&&trace.inaNear==0);flightIna(9);assert(trace.inaLost==1);flightIna(6);
 roofTx(true);pass(300);roofTx(false);pass(700);flightIna(1);assert(trace.inaLost==2&&trace.inaNear==1);flightIna(0);
 roofTx(true);flightIna(8);assert(trace.inaNear==2);roofTx(false);flightIna(0);
 // Clock steps are seen, normal running, a blocked loop and the wrap are not.
 t=0xffff0000u;for(int i=0;i<5000;i++){pass(500);flightSteps();}pass(20000);flightSteps();assert(trace.clock==0);
 t-=24000;pass(500);flightSteps();assert(trace.clock==1);pass(500);flightSteps();assert(trace.clock==1);
 puts("PASS: power limit after resets and clock steps on air, floor, reset of the limit, timer wrap, silence during OTA and trial");
}
'''
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'tx'
    subprocess.run(['g++','-std=c++11','-Ivariants/sq6rt','-x','c++','-','-o',exe],input=code,text=True,check=True,cwd=root)
    subprocess.run([exe],check=True)
