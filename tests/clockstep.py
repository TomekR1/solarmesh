"""Production flightSteps(): a jump of the processor clock restarts the node, a slow loop does not."""
import subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
s=(root/'variants/sq6rt/Roof.cpp').read_text()
a=s.index('static void flightSteps()');body=s[a:s.index('static void flightBoot(',a)]
code=r'''
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
uint32_t ms=1000;uint64_t rt=1000000;
uint32_t millis(){return ms;}uint64_t rtc_time_get(){return rt*136;}uint32_t rtc_clk_slow_freq_get_hz(){return 136000;}
bool pending=false,busy=false,ready=true;bool roofUploading(){return busy;}
int8_t txUsed=22;long txAgo(){return 0;}uint32_t flightClock(){return 0;}
struct{unsigned clock;}trace;
const char *flightNew="",*flightOld="";
struct{int rows=0,saved=0;template<class...A>void add(A...){++rows;}void flush(const char*,const char*,long){saved=rows;}}flight;
int restarts=0,code;
static void roofRestart(const char*,int c){++restarts;code=c;}
'''+body+r'''
void run(uint32_t real,int32_t step=0){rt+=real;ms+=real+step;flightSteps();}
int main(){
 for(int i=0;i<2000;i++)run(500);assert(!restarts&&!trace.clock);
 run(20000);run(700,60);run(500,-900);assert(!restarts&&!trace.clock);      // slow loop, small error
 run(60000,2500);assert(!restarts&&!trace.clock);                            // RTC oscillator is not exact
 pending=true;run(500,-1073754);assert(!restarts&&trace.clock==1);           // never during an update trial
 busy=true;pending=false;run(500);assert(!restarts);busy=false;run(500);
 assert(restarts==1&&code==-1073&&flight.saved==1);
 puts("PASS clock jump is logged and restarts the node after an update, slow loop and oscillator error do not");
}
'''
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'c'
    subprocess.run(['g++','-std=c++11','-x','c++','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
