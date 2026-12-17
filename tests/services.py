"""Compile the production service loop with simulated clock, NVS, WLAN and BLE."""
from pathlib import Path
import tempfile,subprocess
root=Path(__file__).resolve().parents[1]
s=(root/'variants/sq6rt/Manage.cpp').read_text()
def section(a,b):return s[s.index(a):s.index(b,s.index(a))]
code=r'''
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <string>
#include <atomic>
#include <deque>
using String=std::string;
#define RTC_NOINIT_ATTR
uint32_t t=5000;
uint32_t millis(){return t;}
void delay(unsigned n){t+=n;}
bool spareSSID=false;char joined;int resetReason=1;bool brownout=false;
constexpr int ESP_RST_BROWNOUT=9;int esp_reset_reason(){return resetReason;}
bool haveSSID=true,nvs=true,pending=false,apOK=true,bleOK=true,modeOK=true;
unsigned restarts,routeSets,starts,checks,approved,down,bleInits,bleStops;
int saved,policy=3;
struct IPAddress{IPAddress(uint32_t){} String toString(){return "address";}};
struct {void println(const char*){}void printf(const char*,const char*){}}Serial;
struct {void restart(){++restarts;}}ESP;
struct {bool bad=false,on=false;
 void shutdown(){on=false;}void begin(){++starts;on=!bad;}
 bool listening(){return on;} void handleClient(){assert(on);}
}web;
struct {unsigned calls;void poll(uint32_t ip){assert(ip);++calls;}void stop(){}}solar;
unsigned adverts;
struct Net {bool up,link;uint32_t ip;} iface{true,true,0};
Net* netif_default=&iface;
bool netif_is_up(Net*n){return n->up;}
bool netif_is_link_up(Net*n){return n->link;}
uint32_t netif_ip4_addr(Net*n){return n->ip;}
uint32_t ip4_addr_get_u32(uint32_t n){return n;}
void etharp_gratuitous(Net*){++adverts;}
void tcpip_try_callback(void(*fn)(void*),void*ptr){fn(ptr);}
enum{WIFI_OFF,WIFI_STA,WIFI_AP};enum{WIFI_FAST_SCAN,WIFI_ALL_CHANNEL_SCAN};enum{WIFI_CONNECT_AP_BY_SIGNAL};
struct {
 int state=0;uint32_t ip=0;bool sleep=false;
 unsigned rejoins=0;
 bool rejoinOK=true;bool reconnect(){assert(state==WIFI_STA);++rejoins;ip=0;return rejoinOK;}
 void persistent(bool){}
 bool mode(int m){if(!modeOK)return false;state=m;if(m!=WIFI_STA)ip=0;return true;}
 int getMode(){return state;}
 void setSleep(bool s){sleep=s;}
 void setAutoReconnect(bool yes){assert(yes);}
 int scanComplete(){return 0;} bool isConnected(){++checks;return state==WIFI_STA&&ip;}
 uint32_t localIP(){return ip;}
 uint32_t softAPIP(){return 44;}
 bool softAP(const char*,const char*){return apOK;}
 int scanMethod=0,sortMethod=-1;void setScanMethod(int m){scanMethod=m;}void setSortMethod(int m){sortMethod=m;}
 int channel(){return 6;}String BSSIDstr(){return "AA:BB:CC:DD:EE:FF";}
 void begin(const char* s,const char*){assert(scanMethod==1&&sortMethod==0);joined=*s;}
 int rssi=-60;int RSSI(){return rssi;}uint32_t gatewayIP(){return 1;}
}WiFi;
void roofMark(const char*){}
unsigned notes;void roofNote(const char*){++notes;}
extern int8_t txNow;
// Replies out of 12 at 8, 13 and 18 dBm.
struct {int at[3]={12,12,12};int last=-1;unsigned runs=0;
 bool start(uint32_t ip,unsigned n){assert(ip==1);++runs;const int k=at[txNow==34?0:txNow==52?1:2];last=n==12?k:k>6?3:k>0;return true;}
 int result(){return last;}
}probe;
constexpr int ESP_OK=0;int8_t txNow=80;
int esp_wifi_get_max_tx_power(int8_t *p){*p=txNow;return 0;}
int esp_wifi_set_max_tx_power(int8_t p){txNow=p;return 0;}
struct Preferences {
 bool begin(const char*,bool=false){return nvs;}
 bool isKey(const char*){return saved;}
 void end(){}
 int getUChar(const char* key,int){return !strcmp(key,"window")?policy:saved;}
 void remove(const char*){saved=0;}
 size_t getBytes(const char* key,void *p,size_t n){if(!strcmp(key,"network2")){if(!spareSSID)return 0;*(char*)p='Y';return n;}if(!haveSSID)return 0;*(char*)p='X';return n;}
};
uint32_t esp_random(){return 7;}
bool roofPending(){return pending;}
void roofOnline(bool){}
void setupRoutes(){++routeSets;}
void roofWeb(){}
bool credentials(){return nvs;}
struct {bool armed=false;uint32_t last=0;
 bool active(){return armed;}void clear(){armed=false;}
}ota;
using QueueHandle_t=bool;
bool queueOK=true;
bool xQueueCreate(int,size_t){return queueOK;}
struct NimBLECharacteristic {String output;void setValue(const char* x){output=x;}}out;
namespace NimBLEDevice {
 bool active;
 bool getInitialized(){return active;}
 void deinit(bool yes){assert(yes);active=false;++bleStops;}
}
bool scanning=false;
'''+section('constexpr uint32_t windowMs','class SolarServer')+section('const char *fault =','bool credentials()')+r'''
uint32_t scanAt;void finishScan(){scanning=false;}
#define WIFI_SCAN_RUNNING -1
std::deque<Request> queue;
void xQueueReset(bool){queue.clear();}
bool xQueueReceive(bool,Request *r,int){
 if(queue.empty())return false;
 *r=queue.front();queue.pop_front();return true;
}
bool network(const char*,char*){++approved;return true;}
bool serviceAdmin(const char* cmd,char*reply){strcpy(reply,cmd);return true;}
void localCommand(const char*,char*){}
uint32_t bootNonce;
bool resumeSet;
void finishResume();
'''+section('bool nextLevel(int from)','class Incoming :')+section('void removeResume()','bool allowed();')+section('void resumeAfterUpdate()','void serviceEvent(')+section('void stopBLE()', 'bool beginBLE()')+r'''
bool beginBLE(){
 if(!inbox)return false;
 assert(!NimBLEDevice::active);NimBLEDevice::active=true;result=&out;++bleInits;return bleOK;
}
'''+section('bool serviceActive()', 'void serviceFault(')+section('void serviceLoop()', 'WebServer &roofServer()')+r'''
bool requestWifi(const char* cmd,char*reply) {
'''+section('  if (!strcmp(cmd,"wifi") && ota.active()', '  if (!strcmp(cmd,"ota abort"))')+section('  userOff=!strcmp(cmd,"off");','bool serviceActive()')+r'''
void tick(uint32_t ms){t+=ms;serviceLoop();}
void request(Mode mode){requested=mode;started=t;tick(1000);}
int main(){
 serviceLoop();assert(!webIP&&!starts);
 saved=2;resumeAfterUpdate();serviceLoop();assert(!saved&&webIP==44);
 request(Off);assert(!serviceActive()&&!web.on);
 saved=1;pending=true;resumeAfterUpdate();tick(1000);
 assert(station()&&!webIP&&saved==1);pending=false;finishResume();assert(!saved);
 WiFi.ip=11;web.bad=true;tick(250);assert(bindRetries==1&&!webIP);
 web.bad=false;tick(1700);assert(!webIP);tick(300);assert(webIP==11);
 checks=0;for(int i=0;i<1000;i++)tick(0);assert(checks==4);
 WiFi.ip=15;tick(250);assert(webIP==15);
 WiFi.ip=0;tick(250);assert(!webIP&&wifiLosses==1);tick(299000);assert(station()&&WiFi.rejoins);WiFi.rejoins=0;
 tick(1100);tick(1);assert(accessPoint()&&webIP==44);
 request(Both);assert(result&&station()&&WiFi.sleep);
 WiFi.ip=41;tick(250);assert(webIP==41);
 queue.push_back(Request{"  svc status\r\n"});tick(3);assert(out.output=="svc status");
 unsigned polls=solar.calls;ota.armed=true;ota.last=t;queue.push_back(Request{"net demo"});tick(2);assert(!approved);assert(solar.calls>polls);
 WiFi.ip=0;tick(46000);assert(current==Both&&requested==Both&&!webIP);
 WiFi.ip=55;tick(250);assert(webIP==55);
 tick(300001);assert(!ota.active()&&station());
 request(Wifi);assert(!result&&WiFi.sleep&&!NimBLEDevice::active);
 bleOK=false;request(Both);assert(!result&&current==Wifi&&webIP==55&&bleFailures==1);
 bleOK=true;request(Bluetooth);assert(!webIP&&result&&current==Bluetooth);
 queue.push_back(Request{"unused"});request(Off);assert(queue.empty()&&!result);
 haveSSID=false;request(Wifi);tick(800);assert(current==AP);
 haveSSID=true;request(Off);apOK=false;
 request(AP);tick(900);tick(900);assert(current==Off&&!serviceActive()&&WiFi.state==WIFI_OFF);
 apOK=true;nvs=false;request(AP);assert(!webIP&&requested==Off);nvs=true;
 fault="INIT";haveSSID=false;request(Wifi);tick(1000);assert(current==Rescue&&webIP==44);
 fault=nullptr;haveSSID=true;
 t=0xffffff00u;request(Bluetooth);tick(900001);assert(!serviceActive());
 t=0xfffe0000u;request(Wifi);WiFi.ip=42;tick(1000);
 tick(899000);assert(serviceActive()&&webIP==42);tick(2698000);assert(serviceActive());tick(1000);assert(!serviceActive()&&!webIP);
 policy=9;resumeAfterUpdate();assert(requested==Wifi);tick(1000);WiFi.ip=42;tick(300);
 for(int i=0;i<40;i++){panelRequest();tick(180000);}assert(station()&&webIP==42);
 for(unsigned mins:{5,15,30,60}){
   wifiPolicy=mins==5?0:mins==15?1:mins==30?2:3;
   tick(1000);request(Wifi);WiFi.ip=42;tick(mins*60000-1500);assert(station());
   ota.armed=true;ota.last=t;tick(2000);assert(station());
   ota.clear();tick(1000);assert(!serviceActive());
 }
 for(unsigned i=0;i<10000;i++){
   request(Both);assert(result&&station());
   WiFi.ip=15;tick(250);assert(webIP==15);
   request(AP);assert(!result&&webIP==44);
   request(Off);assert(!webIP&&!web.on&&!serviceActive());
 }
 assert(bleInits==bleStops&&routeSets==1&&!restarts);
 // No HTTP requests after OTA, despite DHCP and a listening socket.
 char reply[150]{};
 t=0xffffc000u;saved=1;policy=9;resumeAfterUpdate();tick(1100);
 WiFi.ip=111;tick(250);assert(webIP==111&&afterOta);
 tick(29998);assert(station()&&!recoveries);
 tick(1);assert(current==Off&&requested==Wifi&&!webIP&&!web.on&&recoveries==1);
 tick(748);assert(current==Off);tick(1);assert(station());
 WiFi.ip=112;tick(250);assert(webIP==112&&web.on&&!WiFi.sleep);
 tick(30001);requestWifi("wifi",reply);tick(1);assert(recoveries==1&&!retryWifi);
 tick(120000);assert(recoveries==1&&station()&&WiFi.sleep);
 ota.armed=true;ota.last=t;tick(1);assert(!WiFi.sleep);
 tick(44000);panelRequest();tick(44000);assert(!WiFi.sleep&&ota.active()&&!WiFi.rejoins);ota.clear();tick(2);assert(!WiFi.sleep);tick(46001);assert(WiFi.sleep);
 puts("PASS STA awake during OTA, 90 s service window and sleep restored"); // only one automatic retry
 panelRequest();requestWifi("wifi",reply);tick(10);assert(recoveries==1&&retryWifi);panelRequest();assert(!retryWifi);
 tick(30000);requestWifi("wifi",reply);assert(!strcmp(reply,"OK reconnect"));
 ota.armed=true;ota.last=t;tick(500);assert(!retryWifi&&webIP==112&&ota.active());
 ota.clear();requestWifi("wifi",reply);tick(1);assert(recoveries==2&&!webIP);
 tick(751);WiFi.ip=113;tick(250);assert(webIP==113);
 tick(65000);request(Off);saved=1;resumeAfterUpdate();tick(1000);
 WiFi.ip=114;tick(250);assert(afterOta);tick(22000);panelRequest();tick(60000);
 assert(webIP==114&&recoveries==2&&!afterOta&&!restarts);
 request(Off);saved=2;resumeAfterUpdate();tick(1000);tick(65000);
 assert(accessPoint()&&recoveries==2&&webIP==44);
 request(Off);saved=1;resumeAfterUpdate();tick(1000);WiFi.ip=115;tick(250);
 tick(25000);request(Off);tick(40000);assert(!serviceActive()&&recoveries==2);
 puts("PASS post-OTA WiFi restart once, 30 s idle, 60 s cooldown, DHCP change, svc wifi, active HTTP, active OTA, AP, Off, timer wrap, no ESP reset");
 request(Wifi); WiFi.ip=117;tick(500);panelRequest();
 ota.armed=true;ota.last=t;const auto startedOta=ota.last;
 tick(44999);assert(!WiFi.rejoins&&webIP==117);
 tick(1);assert(WiFi.rejoins==1&&!webIP&&ota.active()&&ota.last==startedOta);
 WiFi.ip=118;tick(1000);tick(65000);assert(webIP==118&&WiFi.rejoins==1&&ota.active());
 panelRequest();ota.last=t;tick(30000);ota.last=t;tick(30000);
 assert(WiFi.rejoins==1&&webIP==118&&ota.active());
 tick(15000);assert(WiFi.rejoins==2&&!webIP&&ota.active());
 tick(255001);assert(!ota.active()&&!restarts);request(Off);
 puts("PASS stalled STA OTA, no rejoin before 45 s, HTTP and OTA activity protect transfer, single rejoin per outage, DHCP, session preserved, idle expiry");
 tick(61000);policy=wifiPolicy=9;request(Wifi);
 iface.ip=WiFi.ip=140;tick(300);assert(adverts==1);
 tick(1500);assert(adverts==1);
 requestWifi("wifi",reply);tick(2);assert(adverts==2&&!WiFi.sleep);
 tick(15000);assert(adverts==3);
 iface.ip=141;tick(15000);assert(adverts==3);
 iface.link=false;iface.ip=140;tick(15000);assert(adverts==3);
 iface.link=true;tick(15000);assert(adverts==4);
 WiFi.ip=0;tick(46000);assert(station());tick(255000);tick(5);assert(accessPoint()&&autoAP);
 tick(100000);panelRequest();tick(111000);assert(accessPoint());
 scanning=true;scanAt=t;tick(9500);assert(accessPoint());scanning=false;
 ota.armed=true;ota.last=t;tick(120000);assert(accessPoint());
 ota.clear();tick(1);assert(current==Wifi&&!autoAP);
 WiFi.ip=141;tick(500);assert(webIP==141);
 requestWifi("ap",reply);tick(1000);tick(200000);assert(accessPoint()&&!autoAP);
 requestWifi("wifi",reply);tick(1000);WiFi.ip=142;tick(250);panelRequest();
 ota.armed=true;ota.last=t;unsigned before=WiFi.rejoins;
 requestWifi("wifi",reply);tick(1);assert(!strcmp(reply,"OK OTA WiFi")&&WiFi.rejoins==before);
 WiFi.rejoinOK=false;tick(46000);assert(WiFi.rejoins==before+1&&ota.active());
 tick(50000);assert(WiFi.rejoins==before+1);WiFi.rejoinOK=true;
 tick(11000);assert(WiFi.rejoins==before+2&&ota.active());
 WiFi.ip=143;tick(250);tick(61000);assert(webIP==143);
 requestWifi("wifi",reply);tick(1);assert(WiFi.rejoins==before+3&&ota.active());
 WiFi.ip=144;tick(300);panelRequest();ota.last=t;tick(30000);assert(webIP==144&&ota.active());
 ota.clear();request(Off);
 puts("PASS STA announcements, DHCP lease change, link loss, automatic AP return, explicit AP preservation, active client, scan, active OTA, failed reconnect, radio wake and resume");
 // The driver accepts reconnect, but the access point is still down.
 // No address is acquired and no HTTP request can resume the session.
 tick(61000);request(Wifi);WiFi.ip=151;tick(300);panelRequest();
 ota.armed=true;ota.last=t;const auto firstWrite=t;
 unsigned tries=WiFi.rejoins;
 tick(45001);assert(WiFi.rejoins==tries+1&&!webIP&&ota.active());
 tick(59000);assert(WiFi.rejoins==tries+1&&!webIP);
 tick(1000);assert(WiFi.rejoins==tries+2&&ota.active()&&ota.last==firstWrite);
 WiFi.ip=152;tick(300);assert(webIP==152&&web.on&&ota.active());
 panelRequest();ota.last=t;tick(32000);panelRequest();ota.last=t;tick(29000);assert(ota.active()&&webIP==152&&WiFi.rejoins==tries+2);
 ota.clear();request(Off);
 puts("PASS accepted reconnect without DHCP, bounded retry after 60s, OTA still active, HTTP back on new IP");
 tick(61000);request(Wifi);WiFi.ip=153;tick(300);panelRequest();
 unsigned resets=recoveries;
 tick(4000);requestWifi("wifi",reply);tick(24500);assert(webIP==153);
 panelRequest();tick(32000);assert(webIP==153&&!retryWifi&&recoveries==resets);
 panelRequest();tick(5000);requestWifi("wifi",reply);tick(24500);assert(webIP==153);
 tick(501);assert(current==Off&&requested==Wifi&&recoveries==resets+1);
 tick(800);WiFi.ip=154;tick(300);assert(webIP==154&&web.on&&!restarts);
 request(Off);
 puts("PASS early svc wifi deferred to 30s idle, authenticated HTTP cancels it, only WiFi restarted when silent");
 // --- unattended operation ---
 tick(61000);spareSSID=true;policy=wifiPolicy=9;request(Wifi);assert(joined=='X');
 tick(300001);tick(1);assert(netSlot==1);tick(800);tick(1);assert(station()&&joined=='Y');
 WiFi.ip=161;tick(300);assert(webIP==161&&netSlot==1);
 WiFi.ip=0;tick(300);tick(300001);tick(800);tick(1);assert(accessPoint()&&autoAP&&!netSlot);
 tick(120001);tick(800);tick(1);assert(station()&&joined=='X');WiFi.ip=162;tick(300);assert(webIP==162);
 netChanged=true;modeAfterPost=t;tick(900);assert(webIP==162);tick(200);assert(current==Off);tick(800);assert(station()&&joined=='X');
 WiFi.ip=163;tick(300);assert(webIP==163);spareSSID=false;
 puts("PASS new network, fallback to the previous one, then own AP, then back to the chosen network");
 unsigned rejoin=recoveries;tick(61000);
 int waited=61;for(;recoveries==rejoin;waited++){assert(waited<3700);tick(1000);}assert(waited>3500);tick(1000);tick(1);assert(station());WiFi.ip=164;tick(300);assert(webIP==164);
 puts("PASS idle association renewed every 1 h");
 requested=Off;tick(1000);assert(current==Off);tick(1);tick(599000);assert(requested==Off);tick(1001);tick(1);assert(requested==Wifi);
 tick(1000);requestWifi("off",reply);tick(1000);for(int i=0;i<2000;i++)tick(1000);assert(requested==Off&&current==Off);
 puts("PASS always-on policy returns after a driver failure and respects svc off");
 requestWifi("wifi",reply);tick(1000);WiFi.ip=165;tick(300);
 fault="TX";faultedAt=t;panelSeen=false;wifiPolicy=0;
 for(int i=0;i<1790;i++)tick(1000);assert(!rebootAt&&station());
 panelRequest();for(int i=0;i<200;i++)tick(1000);assert(!rebootAt&&station());
 for(int i=0;i<110 && !restarts;i++)tick(1000);assert(restarts==1);restarts=0;rebootAt=0;faultedAt=t-1800000;panelSeen=false;
 ota.armed=true;ota.last=t;tick(1000);assert(!rebootAt);ota.clear();
 requestWifi("off",reply);tick(1);assert(requested==Wifi);
 fault=nullptr;rebootAt=0;restarts=0;request(Off);
 puts("PASS radio fault keeps Wi-Fi open beyond the session limit and restarts after 30 min without a panel user or upload");
 policy=3;saved=0;pending=false;resumeAfterUpdate();assert(bootWindow&&requested==Wifi);tick(1000);WiFi.ip=166;tick(300);
 tick(598000);assert(station());tick(3000);tick(800);assert(current==Off);
 resumeAfterUpdate();tick(1000);WiFi.ip=167;tick(300);panelRequest();assert(!bootWindow);tick(700000);assert(station());request(Off);
 resetReason=ESP_RST_BROWNOUT;requested=Off;resumeAfterUpdate();assert(!bootWindow&&requested==Off);resetReason=1;
 saved=1;pending=true;resumeAfterUpdate();tick(1000);assert(!wifiProven());goodNet[0]=false;WiFi.ip=0;tick(46000);tick(800);tick(1);assert(accessPoint()&&webIP&&!wifiProven());
 requestWifi("wifi",reply);tick(1000);WiFi.ip=168;tick(300);assert(wifiProven());pending=false;viaWifi=false;request(Off);
 puts("PASS 10 min session after every start, skipped after brown-out, OTA proof needs the home network and not the own AP");
 policy=wifiPolicy=2;requestWifi("wifi",reply);WiFi.ip=0;tick(1000);tick(1);assert(station()&&txNow==34);
 tick(14000);tick(250);assert(txNow==52);tick(14000);tick(250);assert(txNow==72);
 probe.at[0]=5;probe.at[1]=9;probe.at[2]=12;
 WiFi.ip=170;tick(300);assert(webIP==170);for(int i=0;i<40;i++)tick(500);assert(txNow==72&&!tuning&&score[0]==5&&score[2]==12);
 txNow=80;tick(300);assert(txNow==72);
 auto retune=[&]{requestWifi("off",reply);tick(1000);requestWifi("wifi",reply);tick(1000);WiFi.ip=170;tick(300);for(int i=0;i<40;i++)tick(500);assert(!tuning);};
 probe.at[1]=11;probe.at[2]=12;retune();assert(txNow==52);      // one answer more is no gain
 probe.at[0]=probe.at[1]=probe.at[2]=12;retune();assert(txNow==34);
 probe.at[0]=probe.at[1]=probe.at[2]=0;retune();assert(txNow==34&&!routerAnswers);
 WiFi.rssi=-86;retune();assert(txNow==52&&!routerAnswers);
 unsigned rec=recoveries;for(int i=0;i<900;i++)tick(1000);assert(recoveries==rec); // a router without ping is not a fault
 probe.at[0]=probe.at[1]=probe.at[2]=12;retune();
 // Full power breaks the link on this board: tried once, never again.
 requestWifi("off",reply);tick(1000);requestWifi("wifi",reply);tick(1000);WiFi.ip=170;tick(300);
 for(int i=0;i<40&&wifiLevel!=2;i++)tick(500);assert(wifiLevel==2);WiFi.ip=0;tick(300);tick(300);assert(badLevels==4&&txNow==34);
 WiFi.ip=170;tick(300);for(int i=0;i<40;i++){tick(500);assert(wifiLevel!=2);}assert(!tuning&&txNow==34);
 // Associated, but the router stopped answering.
 tick(61000);probe.at[0]=0;rec=recoveries;for(int i=0;i<400&&recoveries==rec;i++)tick(1000);assert(recoveries==rec+1);
 probe.at[0]=12;tick(1000);WiFi.ip=170;tick(300);assert(webIP==170);
 puts("PASS Wi-Fi power by measured losses, harmful level skipped, silent router reconnects, router without ping tolerated");
 requestWifi("wifi",reply);for(int i=0;i<1900;i++){if(i%5==0)panelRequest();tick(1000);}assert(station()&&webIP&&!WiFi.sleep);
 for(int i=0;i<130;i++)tick(1000);assert(!serviceActive());
 requestWifi("wifi",reply);tick(1000);WiFi.ip=171;tick(300);
 int secs=0;for(;station()&&secs<9000;secs++){panelRequest();tick(1000);}assert(secs>5300&&secs<5500);tick(1000);request(Off);
 puts("PASS open panel is not cut off by the time limit, closed 2 min after the last request, one extra hour at most");
 // A router that is gone: stay a client for 5 min, own AP for 2 min, again and
 // again, one restart after an hour, none when the owner uses the own AP.
 wifiPolicy=policy=9;tick(61000);requestWifi("wifi",reply);tick(1000);WiFi.ip=180;tick(300);assert(goodNet[0]&&webIP==180);
 tick(400000);WiFi.ip=0;tick(300);unsigned kicks=WiFi.rejoins;int asClient=0,asAP=0,all=0;
 for(;!restarts&&all<5000;all++){tick(1000);station()?++asClient:++asAP;}
 assert(restarts==1&&all>3500&&all<3800&&asClient>2*asAP&&WiFi.rejoins>kicks+100&&notes);
 restarts=0;rebootAt=0;lastOnline=t;goodNet[0]=false;for(int i=0;i<8000;i++)tick(1000);assert(!restarts);
 request(Off);requestWifi("off",reply);tick(1000);
 puts("PASS lost router: repeated attempts, five minutes before the own AP, one restart after 60 min");
 t=0xffffff00u;rebootAt=(t+4000)|1;tick(3900);assert(!restarts);tick(102);assert(restarts==1);
 puts("PASS: 5,15,30,60 min, always, autostart, OTA at timeout, 10000 BOTH/AP/OFF cycles, 4 link checks per 1000 ms, BLE failure & queue, WiFi loss, recovery, DHCP, AP failure, NVS, rescue, OTA resume, timeout, rollover and reboot");
}
'''
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'service'
    subprocess.run(['g++','-std=c++11','-O1','-x','c++','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
