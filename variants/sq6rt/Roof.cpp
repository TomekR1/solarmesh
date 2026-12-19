#include "Manage.h"
#include "Energy.h"
#include "Stations.h"
#include "Vault.h"
#include "../../examples/simple_repeater/MyMesh.h"
#include <Preferences.h>
#include <esp_task_wdt.h>
#include <esp_timer.h>
#include <esp_ota_ops.h>
#include <WebServer.h>
#include <PubSubClient.h>
#include <mbedtls/gcm.h>
#include <StreamString.h>
#include <esp_sntp.h>
#include <atomic>
static std::atomic<bool> synced{false};
extern MyMesh the_mesh;
extern RADIO_CLASS radio;
extern WebServer &roofServer();
extern bool roofAuth();
extern "C" bool verifyRollbackLater() {return true;}

namespace {
struct Meter {
  int shunt[3]={100,100,100};  // R100 on all three INA3221 channels
  int alarm=3300;
  bool confirmed=false;
} meter;
struct Reading {
  uint32_t at,sequence;
  uint16_t bus[3],shunt[3];
  int state;
};
QueueHandle_t measurements;
std::atomic<bool> polling{false};
Rail rails[3];
uint32_t gaps;

int sensorState;
float volts,amps,minV,maxA,mAh,wh;
uint16_t powerTable[32]{};
uint32_t lastRxMs;
bool seenRx;
bool lowBattery;
bool sample;
uint32_t lastMeasure;
uint32_t broker;
// Epoch changes at boot and whenever the energy accumulators are cleared.
uint32_t meterEpoch;
uint64_t measuredMs;
QueueHandle_t reports;
struct Report {uint32_t ip; char payload[576];};
void publisher(void*) {
  Report message;
  for (;;) {
    if (!xQueueReceive(reports,&message,portMAX_DELAY)) continue;
    WiFiClient socket;
    PubSubClient client(socket);
    client.setServer(IPAddress(message.ip),1883);
    client.setSocketTimeout(2);
    if (client.setBufferSize(128,640) && client.connect("SQ6RT-Solar")) {
      client.publish("sq6rt/solar/state",message.payload,true);
      client.disconnect();
    }
  }
}

void measure();
void loadMeter();
RTC_NOINIT_ATTR uint32_t retry;
// Last place the main loop passed, kept over a watchdog restart.
RTC_NOINIT_ATTR char place[12];
constexpr uint32_t retryMagic=0x5a6e1101;
bool ready,pending,online,checkedRx;
uint32_t relayed,attempts,acks,waiting,probeStart,rtt;
int lastSignal;
float lastSnr;
struct Hour {
  uint32_t rx,tx,forward;
  int32_t dbm,snr;
  int noise;
  float energy, voltsSum, peak, pvWh, loadWh, pvVolts, loadVolts, pvPeak, loadPeak, inWh, outWh;
  unsigned samples;
};
Hour hours[24];
Period6 per[24];
struct Point6 {uint32_t at; uint16_t mv[3]; int32_t ma10[3];};
Point6 recent[120];
unsigned cursor6;
struct Day6 {uint32_t ms;double pv,load,in,out;};
Day6 days6[7];
unsigned day6,hour6;

unsigned head;
uint32_t hourAt;
// Two independent snapshots. Never write the last known good copy.
struct Snapshot {
  uint32_t version,seq,minuteMs,index,day,hour;
  Hour buckets[24];
  Period6 stats[24];
  Day6 days[7];
  int shunts[3];
  uint32_t checksum;
  uint32_t crc() const { return historyCRC(this,offsetof(Snapshot,checksum)); }
  bool valid() const {
    return version==0x6301 && index<24 && hour<24 && day<7 &&
      minuteMs<3600000 && checksum==crc() && !memcmp(shunts,meter.shunt,sizeof(shunts));
  }
};
const char* files[]={"/energy0.dat","/energy1.dat"};
uint32_t generation,lastSave;
int saveStatus;
bool readHistory(Snapshot& x,int i) {
  if (!SPIFFS.exists(files[i])) return false;
  File f=SPIFFS.open(files[i],"r");
  return f && f.size()==sizeof(x) && f.read(reinterpret_cast<uint8_t*>(&x),sizeof(x))==sizeof(x) &&
         x.valid() && (x.seq&1)==i;
}
void restoreHistory() {
  std::unique_ptr<Snapshot> buf(new(std::nothrow) Snapshot);
  if (!buf) {saveStatus=-1;return;}
  auto& x=*buf;
  for (int i=0;i<2;++i) {
    if (!readHistory(x,i) || x.seq<=generation) continue;
    generation=x.seq;
    head=x.index;day6=x.day;hour6=x.hour;
    hourAt=millis()-x.minuteMs;
    memcpy(hours,x.buckets,sizeof(hours));
    memcpy(per,x.stats,sizeof(per));
    memcpy(days6,x.days,sizeof(days6));
    saveStatus=1;
  }
}
void checkpoint() {
  if (!ready || pending || roofUploading() || millis()-lastSave<1800000 ||
      !radio_driver.isInRecvMode() || digitalRead(P_LORA_DIO_1) || digitalRead(P_LORA_BUSY)) return;
  lastSave=millis();
  saveStatus=-1;
  if (SPIFFS.totalBytes()<SPIFFS.usedBytes()+65536) return;
  std::unique_ptr<Snapshot> buf(new(std::nothrow) Snapshot{});
  if (!buf) return;
  auto& x=*buf;
  x.version=0x6301; x.seq=generation+1; x.minuteMs=lastSave-hourAt;
  x.index=head; x.day=day6; x.hour=hour6;
  memcpy(x.buckets,hours,sizeof(hours));
  memcpy(x.stats,per,sizeof(per));
  memcpy(x.days,days6,sizeof(days6));
  memcpy(x.shunts,meter.shunt,sizeof(meter.shunt));
  x.checksum=x.crc();
  int i=x.seq&1;
  File f=SPIFFS.open(files[i],"w");
  if (!f || f.write((uint8_t*)&x,sizeof(x))!=sizeof(x)) return;
  f.close();
  if (readHistory(x,i) && x.seq==generation+1) {generation=x.seq;saveStatus=1;}
}
struct Peer {
  char key[9],name[32];
  int8_t snr4;
  int16_t dbm;
  uint32_t count,seen;
  int32_t lat,lon;
};
Peer peers[50];
struct Journal {unsigned next; char rows[12][48];} journal;
#include "FlightLog.h"
#include <soc/rtc.h>
// INA3221 bus: C3 SuperMini 20/21 (R03), ESP32-S3 board 8/9 (R04) - set in platformio.ini.
#ifndef PIN_INA_SDA
#define PIN_INA_SDA 20
#endif
#ifndef PIN_INA_SCL
#define PIN_INA_SCL 21
#endif
FlightLog flight;
static const char flightNew[]="/spiffs/flight.a",flightOld[]="/spiffs/flight.b";
constexpr uint32_t traceMagic=0x5a17ce01;
// Counters of this run, readable after a crash.
RTC_NOINIT_ATTR struct Trace {uint32_t magic,up,tx,inaLost,inaNear,clock,heap;} trace;
uint32_t txEnd;
bool txEver;
std::atomic<unsigned> wifiDrops{0};
std::atomic<int> wifiReason{0};
float low5,high5;
// 1 W next to the C3 can stop it or set its clock back. Power in use while a
// packet is on air, kept over a reset. Every such hit takes 3 dB, down to 10.
RTC_NOINIT_ATTR uint32_t onAir;
constexpr uint32_t onAirMagic=0x7a5c0000;
constexpr int8_t txFull=22,txFloor=10;
int8_t txMax=txFull,txUsed=0;
uint32_t txStart;
bool txChanged,wasPending,txAuto=true;   // txAuto: lower the limit after a fault on air
void record(const char *event,int code);
void txHit(int8_t used,const char *reason) {
  if (!txAuto || used<=txFloor) {record(reason,used);return;}
  txMax=max(int(txFloor),used-3);
  Preferences store;
  if (store.begin("diag")) store.putChar("txMax",txMax);
  record(reason,txMax);
  txChanged=true;
}
void record(const char *event,int code) {
  Preferences store;
  if (!store.begin("roof")) return;
  if (!journal.next && store.isKey("events") && store.getBytesLength("events")==sizeof(journal))
    store.getBytes("events",&journal,sizeof(journal));
  snprintf(journal.rows[journal.next++%12],48,"%lu / %lus  %s %d", (unsigned long)(synced?time(nullptr):0),millis()/1000,event,code);
  store.putBytes("events",&journal,sizeof(journal));
}
void rollback() {
  if (pending) {
    record("OTA rollback",0);
    esp_ota_mark_app_invalid_rollback_and_reboot();
  }
}
}
void roofMark(const char *text) {strncpy(place,text,sizeof(place)-1);}
bool roofQuiet() {return pending || roofUploading();}
int8_t roofTxLimit(int8_t dbm) {return txUsed=min(dbm,txMax);}
void roofTx(bool on) {
  if (on) {txStart=millis();onAir=onAirMagic|uint8_t(txUsed);++trace.tx;return;}
  onAir=0;txEnd=millis();txEver=true;
  if (int32_t(millis()-txStart)<0) txHit(txUsed,"TX clock, max dBm");
}
// Time since the last transmission, 0 while on air, -1 before the first one.
static long txAgo() {return onAir ? 0 : txEver ? long(uint32_t(millis()-txEnd)) : -1;}
static uint32_t flightClock() {return synced ? uint32_t(time(nullptr)) : 0;}
void flightIna(int state) {
  static bool lost;
  static uint32_t since;
  const bool bad=state==1 || state>=8;
  if (bad && !lost) {
    lost=true;since=millis();
    const long ago=txAgo();
    ++trace.inaLost;
    // One reading a second, so a hit on air shows up to about 2 s later.
    if (ago>=0 && ago<2000) ++trace.inaNear;
    flight.add(false,since,flightClock(),"INA LOST state=%d tx_ago=%ldms dbm=%d",state,ago,txUsed);
  } else if (lost && (!state || state==6)) {
    lost=false;
    flight.add(false,millis(),flightClock(),"INA BACK after=%lums",(unsigned long)(millis()-since));
  }
}
void roofNote(const char *text) {flight.add(true,millis(),flightClock(),"%s",text);}
void flightSample() {
  const float v=rails[2].v,ma=rails[2].ma;
  if (!low5 || v<low5) low5=v;
  if (ma>high5) high5=ma;
}
static void roofRestart(const char *reason,int code);
// The RTC counter runs from its own oscillator and unmasks a main clock that
// steps while the program is running.
static void flightSteps() {
  static uint64_t rtc;
  static uint32_t main;
  const uint64_t ticks=rtc_time_get();
  const uint32_t now=millis();
  static int broken;
  if (rtc) {
    const int32_t real=int32_t((ticks-rtc)*1000/rtc_clk_slow_freq_get_hz());
    const int32_t off=int32_t(now-main)-real;
    if (abs(off)>5000+real/2) broken=off/1000;
    if (abs(off)>1000+real/4) {
      ++trace.clock;
      flight.add(false,now,flightClock(),"CLOCK STEP %ldms tx_ago=%ldms dbm=%d",(long)off,txAgo(),txUsed);
    }
  }
  rtc=ticks;main=now;
  if (!broken) return;
  // All waiting times of the program and of the Wi-Fi driver are wrong now. On
  // 17 Dec the clock went back 1074 s and Wi-Fi was dead for that long. Start
  // again at once; the power limit has already been lowered by roofTx().
  if (pending || roofUploading()) return;   // a restart here would undo an update
  if (ready) flight.flush(flightNew,flightOld,40000);
  roofRestart("Clock step s",broken);
}
static void flightBoot(int why) {
  static const char *const names[]={"UNKNOWN","POWERON","EXT","SOFTWARE","PANIC","INT_WDT","TASK_WDT","WDT","DEEPSLEEP","BROWNOUT","SDIO"};
  const char *name=why>=0 && why<11 ? names[why] : "?";
  if (trace.magic==traceMagic && why!=ESP_RST_POWERON) {
    char where[12];
    strncpy(where,place,11);where[11]=0;
    for (char *c=where;*c;c++) if (*c<33 || *c>126 || *c=='|') *c='?';
    const bool air=(onAir&0xffffff00u)==onAirMagic;
    flight.add(true,millis(),0,"BOOT %s fw=6.6-rc23 prev_up=%lus on_air=%d dbm=%d place=%s tx=%lu ina_lost=%lu ina_near_tx=%lu clock_steps=%lu heap=%lu",
      name,(unsigned long)trace.up,air,air?int(int8_t(onAir&0xff)):0,where,(unsigned long)trace.tx,(unsigned long)trace.inaLost,
      (unsigned long)trace.inaNear,(unsigned long)trace.clock,(unsigned long)trace.heap);
  } else flight.add(true,millis(),0,"BOOT %s fw=6.6-rc23 no trace",name);
  memset(&trace,0,sizeof(trace));
  trace.magic=traceMagic;
  WiFi.onEvent([](WiFiEvent_t,WiFiEventInfo_t info) {
    wifiReason=info.wifi_sta_disconnected.reason;++wifiDrops;
  },ARDUINO_EVENT_WIFI_STA_DISCONNECTED);
}
// Battery temperature: DS18B20 on the R04 board (PIN_BATT_1W). Own task, since
// a conversion takes 750 ms; results go out in atomics, flightTick() logs them.
#include "BattTemp.h"
std::atomic<int> battCenti{0},battState{batt::OFF};
std::atomic<uint32_t> battAt{0},battReads{0},battFails{0};
#ifdef PIN_BATT_1W
#include <OneWire.h>
static void pollBattTemp(void*) {
  OneWire bus(PIN_BATT_1W);
  vTaskDelay(pdMS_TO_TICKS(7000));
  for (;;) {
    int centi=0,state=batt::ABSENT;
    // A transmission can spoil a read: one more try 1.5 s later.
    for (int attempt=0;attempt<2 && state!=batt::OK;attempt++) {
      if (attempt) vTaskDelay(pdMS_TO_TICKS(1500));
      if (!batt::start(bus)) {state=batt::ABSENT;continue;}
      vTaskDelay(pdMS_TO_TICKS(800));
      state=batt::finish(bus,centi);
    }
    bus.depower();
    if (state==batt::OK) {battCenti=centi;battAt=millis()|1u;++battReads;}
    else ++battFails;
    battState=state;
    vTaskDelay(pdMS_TO_TICKS(30000));
  }
}
#endif
static void battStart() {
#ifdef PIN_BATT_1W
  battState=batt::WAIT;
  if (xTaskCreate(pollBattTemp,"ds18b20",2560,nullptr,1,nullptr)!=pdPASS) battState=batt::OFF;
#endif
}
static const char *battName(int state) {
  static const char *const names[]={"ok","off","absent","crc","no_conversion","wait"};
  return state>=0 && state<6 ? names[state] : "?";
}
// Sensor faults and charging below 0 C go to the journal, each at most hourly.
static void battFlight() {
  static int noted=batt::WAIT;
  static uint32_t faultAt,coldAt;
  const int state=battState;
  if (state!=noted && state!=batt::WAIT && state!=batt::OFF &&
      (state==batt::OK || !faultAt || millis()-faultAt>=3600000u)) {
    if (state!=batt::OK) faultAt=millis()|1u;
    flight.add(true,millis(),flightClock(),"BATT TEMP %s %.2fC reads=%lu fails=%lu",battName(state),
      battCenti/100.0,(unsigned long)battReads,(unsigned long)battFails);
    noted=state;
  }
  if (state==batt::OK && battCenti<0 && sample && amps>20 && (!coldAt || millis()-coldAt>=3600000u)) {
    coldAt=millis()|1u;
    flight.add(true,millis(),flightClock(),"COLD CHARGE %.2fC bat=%+.0fmA pv=%.2fV",battCenti/100.0,amps,rails[0].v);
  }
}
void flightTick() {
  static uint32_t ticked,stated,wrote;
  static unsigned drops;
  static bool linked,first=true;
  if (millis()-ticked<500) return;
  ticked=millis();
  flightSteps();
  trace.up=millis()/1000;
  trace.heap=ESP.getFreeHeap();
  if (online!=linked) {
    linked=online;
    if (online) flight.add(false,millis(),flightClock(),"WIFI UP rssi=%d channel=%d ap=%s",int(WiFi.RSSI()),int(WiFi.channel()),WiFi.BSSIDstr().c_str());
  }
  const unsigned lost=wifiDrops;
  if (lost!=drops) {
    // First failure of an outage, then one row a minute with the sum.
    static uint32_t dropAt;
    static bool told;
    if (linked) told=false;
    if (!told || millis()-dropAt>=60000) {
      flight.add(false,millis(),flightClock(),"WIFI DROP reason=%d count=%u tx_ago=%ldms",wifiReason.load(),lost-drops,txAgo());
      told=!linked;dropAt=millis();drops=lost;
    }
  }
  battFlight();
  if (millis()-stated>=(first?60000u:600000u)) {
    stated=millis();first=false;
    flight.add(true,millis(),flightClock(),
      "STAT rssi=%d heap=%u/%u tx=%lu rx=%lu dbm=%d max=%d%s ina_lost=%lu near_tx=%lu clock=%lu v5=%.3f min=%.3f peak=%.0fmA bat=%.3fV %.0fmA pv=%.2fV temp=%.0f skip=%u",
      online?int(WiFi.RSSI()):0,unsigned(ESP.getFreeHeap()),unsigned(ESP.getMinFreeHeap()),(unsigned long)trace.tx,
      (unsigned long)radio_driver.getPacketsRecv(),txUsed,txMax,txAuto?"":" locked",(unsigned long)trace.inaLost,(unsigned long)trace.inaNear,
      (unsigned long)trace.clock,rails[2].v,low5,high5,rails[1].v,rails[1].ma,rails[0].v,temperatureRead(),flight.skipped);
    low5=high5=0;
  }
  // Writing the flash stops the program for a moment: only between packets.
  if (flight.waiting() && ready && !roofUploading() && millis()-wrote>=2000 && radio_driver.isInRecvMode() &&
      !digitalRead(P_LORA_DIO_1) && !digitalRead(P_LORA_BUSY)) {
    wrote=millis();
    if (SPIFFS.totalBytes()>=SPIFFS.usedBytes()+131072) flight.flush(flightNew,flightOld,40000);
  }
}
void roofTxMax(const char *value,char *reply) {
  if (*value) {
    const int n=atoi(value);
    Preferences store;
    if (n<txFloor || n>txFull || !store.begin("diag") || store.putChar("txMax",n)!=1) {strcpy(reply,"Err: svc txmax 10-22");return;}
    txMax=n;txChanged=true;
  }
  snprintf(reply,150,"TX max %d dBm, set %d dBm, auto %s",txMax,the_mesh.getNodePrefs()->tx_power_dbm,txAuto?"on":"off");
}
// Off: the power stays as set, for tests. Faults are still recorded, and a
// jump of the processor clock still restarts the node.
void roofTxAuto(const char *value,char *reply) {
  if (*value) {
    const bool off=!strcmp(value,"off");
    Preferences store;
    if ((!off && strcmp(value,"on")) || !store.begin("diag") || store.putBool("txAuto",!off)!=1) {strcpy(reply,"Err: svc txauto on/off");return;}
    txAuto=!off;
    if (off) {roofTxMax("22",reply);return;}
  }
  roofTxMax("",reply);
}
void roofBoot() {
  sntp_set_time_sync_notification_cb([](timeval*){ synced=true; });
  esp_task_wdt_init(60,true);
  esp_task_wdt_add(nullptr);
  esp_ota_img_states_t state;
  pending=esp_ota_get_state_partition(esp_ota_get_running_partition(),&state)==ESP_OK && state==ESP_OTA_IMG_PENDING_VERIFY;
  if (esp_reset_reason()==ESP_RST_POWERON) retry=0;
  const int why=esp_reset_reason();
  record("boot",why);
  flightBoot(why);
  if (why==ESP_RST_TASK_WDT || why==ESP_RST_INT_WDT || why==ESP_RST_WDT || why==ESP_RST_PANIC) {
    place[sizeof(place)-1]=0;
    char text[24]="stop ";
    for (int i=0;place[i];i++) {const char c=place[i];text[5+i]=c>32 && c<127 && c!='|' ? c : '?';text[6+i]=0;}
    record(text,why);
  }
  place[0]=0;
  wasPending=pending;
  {
    Preferences limit;
    txAuto=true;
    if (limit.begin("diag",true)) txAuto=limit.getBool("txAuto",true),txMax=constrain(int(limit.getChar("txMax",txFull)),int(txFloor),int(txFull));
  }
  if ((onAir&0xffffff00u)==onAirMagic && (why==ESP_RST_TASK_WDT || why==ESP_RST_INT_WDT ||
      why==ESP_RST_WDT || why==ESP_RST_PANIC || why==ESP_RST_BROWNOUT))
    txHit(int8_t(onAir&0xff),"TX reset, max dBm");
  onAir=0;
  // Power loss resets the clock to 2024. Other nodes then drop our adverts as
  // replays until NTP answers. Continue from the last hour kept in flash.
  Preferences store;
  if (store.begin("roof",true) && store.isKey("clock")) {
    const uint32_t saved=store.getUInt("clock");
    if (saved>rtc_clock.getCurrentTime()) rtc_clock.setCurrentTime(saved+1);
  }
  store.end();
  resumeAfterUpdate();
}
// The file system did not mount. Formatting is safe only with a copy of the
// identity at hand, and never while a new image can still be rolled back.
bool roofRepair() {
  Preferences store;
  if (pending || !store.begin("vault",true) || !store.isKey("id") ||
      store.getBytesLength("id")<vaultIdentity) return false;
  delay(250);
  if (SPIFFS.begin(false)) return true;
  record("SPIFFS format",0);
  esp_task_wdt_delete(nullptr);
  const bool ok=SPIFFS.format();
  esp_task_wdt_add(nullptr);
  return ok && SPIFFS.begin(false);
}
void roofRestore() {
  Preferences store;
  if (!store.begin("vault",true)) return;
  const unsigned n=vaultRestore(SPIFFS,store);
  if (n) record("Files restored",n);
}
static void roofRestart(const char *reason,int code) {
  record(reason,code);
  delay(150);
  ESP.restart();
}
// Slow housekeeping on the mesh loop, between packets.
static void applyTx() {radio_driver.setTxPower(the_mesh.getNodePrefs()->tx_power_dbm);}
static void upkeep() {
  static uint32_t checked,saved;
  static unsigned low;
  if (millis()-checked<60000 || roofUploading()) return;
  checked=millis();
  // The start advert was held back while the new image was on trial.
  if (wasPending && !pending) {wasPending=false;the_mesh.sendSelfAdvertisement(2000,false);}
  // Nothing received for 6 h although this start did hear other stations.
  if (seenRx && millis()>=21600000u && int32_t(millis()-lastRxMs)>=21600000) roofRestart("RX silent h",6);
  low=ESP.getMaxAllocHeap()<9000 ? low+1 : 0;
  if (low>=10) roofRestart("Heap",ESP.getFreeHeap());
  if (!checkedRx || pending || (saved && millis()-saved<3600000) ||
      !radio_driver.isInRecvMode() || digitalRead(P_LORA_DIO_1) || digitalRead(P_LORA_BUSY)) return;
  saved=millis()|1u;
  Preferences store;
  if (store.begin("vault") && !vaultSave(SPIFFS,store)) record("Vault",0);
  store.end();
  const uint32_t now=rtc_clock.getCurrentTime();
  if (store.begin("roof") && (synced || now>store.getUInt("clock"))) store.putUInt("clock",now);
}
void roofReady(){ready=true;loadMeter();}
bool roofPending(){return pending;}
bool radioChecked(){return ready && checkedRx;}
bool meterBusy(){return polling.load();}
void roofFault(const char *reason) {
  record(reason,0);
  rollback();
  if (!roofUploading() && strcmp(reason,"PROFILE") && strcmp(reason,"INIT") && retry!=retryMagic && strcmp(reason,"SPIFFS") && strcmp(reason,"IDENTITY")) {
    retry=retryMagic;
    delay(150);
    ESP.restart();
  }
  ready=false;
}
static Stations stations;
static const char path1000[]="/spiffs/stations.v1";
void stationSeen(const uint8_t *key,const char *name,uint32_t stamp,int32_t lat,int32_t lon,uint8_t hops,uint8_t type){
  stations.offer(key,name,stamp,lat,lon,hops,type);
}
static void saveStations(){
  static uint32_t due;
  if(!stations.pending()){due=0;return;}
  if((due && int32_t(millis()-due)<0) || roofUploading() ||
     digitalRead(P_LORA_DIO_1)||digitalRead(P_LORA_BUSY)||!radio_driver.isInRecvMode())return;
  due=millis()+50;
  if(stations.loaded && SPIFFS.totalBytes()<SPIFFS.usedBytes()+98304){
    ++stations.errors;due=millis()+60000;return;
  }
  FILE *fp=fopen(path1000,"r+b");
  if(!fp&&errno==ENOENT)fp=fopen(path1000,"w+b");
  bool ok=fp&&stations.step(fp);
  if(fp&&fclose(fp))ok=false;
  if(!ok){++stations.errors;due=millis()+30000;}
}
void roofTick() {
  static uint32_t fed;
  if (millis()-fed>=500) {esp_task_wdt_reset();fed=millis();}
  if (millis()-hourAt>=3600000) {
    hourAt+=3600000;
    head=(head+1)%24;
    hours[head]={};per[head]={};
    if(++hour6==24){hour6=0;day6=(day6+1)%7;days6[day6]={};}
  }
  static bool meterStarted;
  if (!meterStarted && millis()>=5000) {
    if (!ready && !measurements) loadMeter();
    meterStarted=true;
  }
  if (meterStarted) {measure();checkpoint();}
  if (!ready) return;
  static uint32_t checked;
  static uint8_t rxChecks;
  static bool rxGood;
  // An image that came over Wi-Fi must also bring Wi-Fi back before it is kept.
  if (pending && millis()>(rxGood ? 600000u : 120000u)) {serviceFault("OTA");return;}
  if (!checkedRx && millis()-checked>=1000 && (!(pending || retry==retryMagic) || millis()>=60000)) {
    checked=millis();
    if (radio_driver.isInRecvMode() && !digitalRead(P_LORA_DIO_1) && !digitalRead(P_LORA_BUSY)) {
      if ((radio.getStatus() & 0x70)!=RADIOLIB_SX126X_STATUS_MODE_RX) rxChecks=0;
      else if (rxChecks<3) ++rxChecks;
      if (rxChecks>=3) rxGood=true;
      if (rxChecks>=3 && (!pending || wifiProven())) {
        if (pending && esp_ota_mark_app_valid_cancel_rollback()!=ESP_OK) return;
        checkedRx=true;
        finishResume();
        if (pending) record("OTA OK",0);
        pending=false;
        retry=0;
      }
    }
  }
  if (txChanged && radio_driver.isInRecvMode() && !digitalRead(P_LORA_DIO_1) && !digitalRead(P_LORA_BUSY)) {
    txChanged=false;applyTx();
  }
  flightTick();
  if(checkedRx&&!pending)saveStations();
  upkeep();
  hours[head].noise=radio_driver.getNoiseFloor();
  if (waiting && millis()-probeStart>30000) waiting=0;
}
void roofRx(float dbm,float snr) {
  seenRx=true;
  lastRxMs=millis();
  lastSignal=dbm;
  lastSnr=snr;
  auto &h=hours[head];
  h.rx++;
  h.dbm+=int(dbm);
  h.snr+=int(snr*4);
}
void roofSent(bool forwarded) {
  hours[head].tx++;
  if (forwarded) {relayed++; hours[head].forward++;}
}
void roofNeighbour(const uint8_t *key,const char *name,int dbm,float snr,int32_t lat,int32_t lon) {
  char id[10];
  mesh::Utils::toHex(id,key,4);
  Peer *slot=peers;
  const uint32_t now=millis();
  for (auto &p:peers) {
    if (!strcmp(id,p.key)) {slot=&p;break;}
    if (slot->count && (!p.count || now-p.seen>now-slot->seen)) slot=&p;
  }
  if (strcmp(slot->key,id)) slot->count=0;
  strcpy(slot->key,id);
  snprintf(slot->name,32,"%.31s",name);
  for (char &c:slot->name) if (c=='|' || c=='\n' || c=='\r') c=' ';
  slot->count++;
  slot->dbm=dbm;
  slot->snr4=int8_t(snr*4);
  slot->seen=now;
  const bool located=lat>=-90000000 && lat<=90000000 && lon>=-180000000 && lon<=180000000;
  slot->lat=located?lat:0;
  slot->lon=located?lon:0;
}
void MyMesh::probeHome(ClientInfo *client,const uint8_t *secret,char *reply) {
  if (waiting) {strcpy(reply,"Pending");return;}
  uint8_t data[20]={};
  uint32_t stamp=getRTCClock()->getCurrentTimeUnique();
  memcpy(data,&stamp,4);
  data[4]=TXT_TYPE_PLAIN<<2;
  strcpy((char*)data+5,"SQ6RT ping");
  auto pkt=createDatagram(PAYLOAD_TYPE_TXT_MSG,client->id,secret,data,15);
  if (!pkt) {strcpy(reply,"Queue full");return;}
  mesh::Utils::sha256(reinterpret_cast<uint8_t*>(&waiting),4,data,15,self_id.pub_key,PUB_KEY_SIZE);
  attempts++;
  probeStart=millis();
  sendZeroHop(pkt,1000);
  strcpy(reply,"Ping queued");
}
void MyMesh::onAckRecv(mesh::Packet*,uint32_t ack) {
  if (waiting && ack==waiting && millis()-probeStart<=30000) {
    rtt=millis()-probeStart;
    acks++;
    waiting=0;
  }
}
void restoreIfPending() {
  if (SPIFFS.exists("/roof.prev") && !SPIFFS.exists("/prefs.json"))
    SPIFFS.rename("/roof.prev","/prefs.json");
}
#include <Wire.h>

#include <mbedtls/sha256.h>

namespace {
bool reg16(uint8_t reg,uint16_t &out) {
  Wire.beginTransmission(0x40);
  Wire.write(reg);
  if (Wire.endTransmission(false)!=0 || Wire.requestFrom(0x40,2)!=2) return false;
  out=uint16_t(Wire.read())<<8; out|=Wire.read();
  return true;
}
// Only this worker owns Wire. A stuck or absent meter must not stall LoRa.
// States: 0 ok, 1 no answer, 2 configuring, 3..5 out of range, 6 battery at
// 0 V (all channels still valid), 7 stale, 8 both lines low (module without
// supply), 9 one line held low, 10 answers but conversions have stopped.
struct MeterLink {
  bool wire=false,configured=false;
  unsigned failures=0,frozen=0;
};
// The peripheral is closed first, so the lines show what the module does.
// A slave cut off in mid-byte holds SDA until it gets its missing clocks.
int freeBus() {
  const int sda=PIN_INA_SDA,scl=PIN_INA_SCL;
  Wire.end();
  pinMode(sda,INPUT_PULLUP);pinMode(scl,INPUT_PULLUP);
  delayMicroseconds(50);
  const bool data=digitalRead(sda),clock=digitalRead(scl);
  if (clock) {
    digitalWrite(scl,HIGH);pinMode(scl,OUTPUT_OPEN_DRAIN|PULLUP);
    for (int i=0;i<9;i++) {
      digitalWrite(scl,LOW);delayMicroseconds(10);
      digitalWrite(scl,HIGH);delayMicroseconds(10);
    }
    // STOP: SDA rises while SCL is high.
    digitalWrite(scl,LOW);delayMicroseconds(10);
    digitalWrite(sda,LOW);pinMode(sda,OUTPUT_OPEN_DRAIN|PULLUP);delayMicroseconds(10);
    digitalWrite(scl,HIGH);delayMicroseconds(10);
    digitalWrite(sda,HIGH);delayMicroseconds(10);
  }
  pinMode(sda,INPUT_PULLUP);pinMode(scl,INPUT_PULLUP);
  return !data && !clock ? 8 : !data || !clock ? 9 : 1;
}
bool config16(uint16_t value) {
  Wire.beginTransmission(0x40);
  Wire.write(0);Wire.write(uint8_t(value>>8));Wire.write(uint8_t(value));
  return !Wire.endTransmission();
}
Reading readMeter(MeterLink &link) {
  Reading r{};
  r.state=1;
  uint16_t id,conf,flags;
  if (!link.wire) {
    link.wire=Wire.begin(PIN_INA_SDA,PIN_INA_SCL,100000);
    if (link.wire) Wire.setTimeOut(12);
  }
  if (link.wire) {
    bool present=link.configured;
    if (!present) {
      Wire.beginTransmission(0x40);
      present=Wire.endTransmission(true)==0 && reg16(0xfe,id) && id==0x5449 &&
              reg16(0xff,id) && id==0x3220;
      // Full chip reset after every loss; 0x7727 follows on the next pass.
      if (present && config16(0x8000)) r.state=2;
    } else if (reg16(0,conf)) {
      if (conf!=0x7727) {
        if (config16(0x7727)) r.state=2;
        link.frozen=0;
      } else if (reg16(0x0f,flags)) {
        // CVRF: set by each finished conversion (0.42 s), cleared by this read.
        link.frozen=flags&1 ? 0 : link.frozen+1;
        r.state=link.frozen>=5 ? 10 : 0;
        for (int i=0;i<3 && !r.state;i++) {
          if (!reg16(1+i*2,r.shunt[i]) || !reg16(2+i*2,r.bus[i])) r.state=1;
          else if (!Rail::ok(r.bus[i],r.shunt[i])) r.state=3+i;
        }
        if (!r.state && r.bus[1]<500) r.state=6;
      }
    }
  }
  link.configured=r.state!=1 && r.state!=10;
  if (link.configured) link.failures=0;
  else {
    if (link.failures<7) ++link.failures;
    link.frozen=0;
    if (link.wire) {
      const int lines=freeBus();
      if (r.state==1) r.state=lines;
      link.wire=false;
    }
  }
  return r;
}
void pollMeter(void*) {
  const uint32_t now=millis();
  if (now<5000) vTaskDelay(pdMS_TO_TICKS(5000-now));
  MeterLink link;
  uint32_t sequence=0;
  for (;;) {
    polling=true;
    Reading r=readMeter(link);
    r.at=millis();
    r.sequence=++sequence;
    xQueueOverwrite(measurements,&r);
    polling=false;
    vTaskDelay(pdMS_TO_TICKS(link.configured ? 1000 : sensorRetry(link.failures)));
  }
}
// Journal a lost and a returned meter, at most one pair in ten minutes.
void noteMeter(int state) {
  flightIna(state);
  static uint32_t logged;
  static bool lost;
  const bool bad=state==1 || state>=8;
  if (bad && !lost && (!logged || millis()-logged>=600000u)) {
    lost=true;logged=millis()|1u;record("INA lost",state);
  } else if (lost && (!state || state==6)) {
    lost=false;record("INA back s",int((millis()-logged)/1000));
  }
}
void measure() {
  Reading r;
  if (!measurements || !xQueueReceive(measurements,&r,0)) {
    if (sample && millis()-lastMeasure>2500) {sample=false;sensorState=7;++gaps;}
    return;
  }
  static uint32_t prior;
  const uint32_t skipped=r.sequence-prior-1;
  prior=r.sequence;
  gaps+=skipped;
  const bool previous=sample && !skipped;
  sample=false;
  sensorState=r.state;
  noteMeter(r.state);
  // A missing battery must not hide the panel and the 5 V output.
  const bool absent=r.state==6;
  if (r.state && !absent) {if (r.state!=2) ++gaps;return;}
  if (millis()-r.at>2500) {sensorState=7;++gaps;return;}
  uint32_t dt=coveredMs(previous,r.at-lastMeasure);
  if (previous && !dt) ++gaps;
  measuredMs+=dt;
  lastMeasure=r.at;
  auto bus=r.bus;
  auto shunt=r.shunt;
  Hour &bucket=hours[head];
  bucket.pvWh+=rails[0].update(bus[0],shunt[0],dt,meter.shunt[0]);
  float delta=rails[1].update(bus[1],shunt[1],dt,meter.shunt[1]);
  bucket.loadWh+=rails[2].update(bus[2],shunt[2],dt,meter.shunt[2]);
  per[head].push(rails,dt);
  auto &pt=recent[cursor6];
  pt.at=lastMeasure;
  for(unsigned k=0;k<3;++k){pt.mv[k]=bus[k]&0xfff8;pt.ma10[k]=lroundf(rails[k].ma*10);}
  cursor6=(cursor6+1)%120;
  auto &day=days6[day6];
  day.ms+=dt;
  day.pv+=rails[0].watts()*dt/3600000.;
  day.load+=rails[2].watts()*dt/3600000.;
  if(delta>=0)day.in+=delta;else day.out-=delta;
  if(delta>=0) bucket.inWh+=delta; else bucket.outWh-=delta;
  bucket.energy+=delta;
  volts=rails[1].v; amps=rails[1].ma; maxA=rails[1].peak;
  mAh=rails[1].charge; wh=rails[1].input-rails[1].output;
  if (!absent && (!minV || volts<minV)) minV=volts;
  bucket.samples++;
  bucket.voltsSum+=volts;
  bucket.pvVolts+=rails[0].v; bucket.loadVolts+=rails[2].v;
  bucket.peak=max(bucket.peak,fabsf(amps));
  bucket.pvPeak=max(bucket.pvPeak,fabsf(rails[0].ma));
  bucket.loadPeak=max(bucket.loadPeak,fabsf(rails[2].ma));
  if (!lowBattery && volts*1000<meter.alarm) {
    lowBattery=true;
    record(absent?"No battery mV":"Low mV",int(volts*1000));
  }
  if (volts*1000>meter.alarm+100) lowBattery=false;
  sample=true;
  flightSample();
}
String summary() {
  char line[480];
  snprintf(line,sizeof(line),"%lu|%lu|%lu|%lu|%lu|%lu|%lu|%d|%d|%.2f|%d|%lu|%lu|%d|%.3f|%.2f|%.3f|%.3f|%.1f|%.2f|%.4f|%d|%d|%s",
    (unsigned long)(esp_timer_get_time()/1000000), (unsigned long)relayed,(unsigned long)attempts,(unsigned long)acks,(unsigned long)rtt,the_mesh.getTotalAirTime(),the_mesh.getReceiveAirTime(),
    the_mesh.getNodePrefs()->tx_power_dbm,lastSignal,lastSnr,radio_driver.getNoiseFloor(),
    (unsigned long)(synced?time(nullptr):0),ESP.getFreeHeap(),sample,volts,amps,volts*amps/1000,minV,maxA,mAh,wh,
    sample && lowBattery,pending,IPAddress(broker).toString().c_str());
  int index=the_mesh.getNodePrefs()->tx_power_dbm+9;
  char extra[128];
  snprintf(extra,sizeof(extra),"|%u|%d|%d|%d|%d|%d|%u|%u",unsigned(index>=0 && index<32 ? powerTable[index] : 0),
    meter.shunt[0],meter.alarm,seenRx?int((millis()-lastRxMs)/1000):-1,
    the_mesh.getNodePrefs()->advert_interval*2,online?WiFi.RSSI():0,
    radio_driver.getPacketsRecv(),radio_driver.getPacketsSent());
  String result;
  if (!result.reserve(800)) return String();
  result=line;result+=extra;
  snprintf(line,sizeof(line),"|%d|%lu|%.5f|%.5f",sensorState,(unsigned long)gaps,rails[1].input,rails[1].output);
  result+=line;
  for(auto &r:rails){
    snprintf(line,sizeof(line),"|%.3f|%.1f|%.3f|%.5f|%.1f",r.v,r.ma,r.watts(),r.input-r.output,r.peak);
    result+=line;
  }
  snprintf(line,sizeof(line),"|%d|%d|%d|%d|%s|%lu",meter.shunt[1],meter.shunt[2],
    meter.confirmed,saveStatus,radioInfo(),(unsigned long)(sample?millis()-lastMeasure:0));
  result+=line;
  snprintf(line,sizeof(line),"|%u|%u|%u|%u",unsigned(ESP.getMinFreeHeap()),
    unsigned(ESP.getMaxAllocHeap()),unsigned(uxTaskGetStackHighWaterMark(nullptr)),unsigned(esp_reset_reason()));
  result+=line;
  appendServiceCounters(line,sizeof(line));
  result+=line;
  // Elapsed operating time in this hour, also after loading a snapshot.
  snprintf(line,sizeof(line),"|%lu",(unsigned long)(millis()-hourAt));
  result+=line;
  // Battery temperature: C, state (batt::State), seconds since the last good reading.
  const uint32_t battSeen=battAt;
  snprintf(line,sizeof(line),"|%.2f|%d|%ld",battCenti/100.0,battState.load(),battSeen?long((millis()-battSeen)/1000):-1L);
  result+=line;
  return result;
}
void publish() {
  if (!broker || !WiFi.isConnected() || roofUploading()) return;
  if (!reports) {
    reports=xQueueCreate(1,sizeof(Report));
    if (!reports) return;
    if (xTaskCreate(publisher,"mqtt",4608,nullptr,1,nullptr)!=pdPASS) {
      vQueueDelete(reports);
      reports=nullptr;
      return;
    }
  }
  Report message{};
  message.ip=broker;
  char power[342]=",\"valid\":false";
  if(sample && millis()-lastMeasure<=2500) {
    int n=snprintf(power,sizeof(power),",\"valid\":true,\"V\":%.3f,\"mA\":%.1f,\"Wh\":%.4f,\"low\":%d,\"pvV\":%.3f,\"pvMA\":%.1f,\"pvWh\":%.4f,\"loadV\":%.3f,\"loadMA\":%.1f,\"loadWh\":%.4f,\"inWh\":%.4f,\"outWh\":%.4f",
    volts,amps,wh,lowBattery,rails[0].v,rails[0].ma,rails[0].input-rails[0].output,
    rails[2].v,rails[2].ma,rails[2].input-rails[2].output,rails[1].input,rails[1].output);
    if(n<0 || size_t(n)>=sizeof(power)) return;
  }
  if (battState==batt::OK) {
    const size_t used=strlen(power);
    const int extra=snprintf(power+used,sizeof(power)-used,",\"battC\":%.2f",battCenti/100.0);
    if (extra<0 || used+extra>=sizeof(power)) return;
  }
  int n=snprintf(message.payload,sizeof(message.payload),"{\"shunts_confirmed\":%d,\"rx\":%u,\"tx\":%u,\"forward\":%u,\"rssi\":%d,\"snr\":%.2f,\"fault\":%d,\"epoch\":%u,\"measured_ms\":%llu,\"uptime\":%lu%s}",
    meter.confirmed,radio_driver.getPacketsRecv(),radio_driver.getPacketsSent(),relayed,lastSignal,lastSnr,serviceFailed(),unsigned(meterEpoch),(unsigned long long)measuredMs,(unsigned long)(esp_timer_get_time()/1000000),power);
  if(n>0 && size_t(n)<sizeof(message.payload)) xQueueOverwrite(reports,&message);
}
void loadMeter(){
  meterEpoch=esp_random()|1u;
  Preferences config;
  if (config.begin("diag")) {
    broker=config.getUInt("broker");
    if (config.isKey("rf")) config.getBytes("rf",powerTable,sizeof(powerTable));
    int values[3];
    if (config.isKey("shunts") && config.getBytes("shunts",values,sizeof(values))==sizeof(values) &&
        validShunt(values[0]) && validShunt(values[1]) && validShunt(values[2])) {
      memcpy(meter.shunt,values,sizeof(values));meter.confirmed=true;
    }
    // The fitted INA3221 board carries R100 on every channel. Replace the old
    // R050 default of rc6 once, keep directions and any other chosen value.
    if (!config.isKey("r100")) {
      migrateR100(meter.shunt);
      meter.confirmed=config.putBytes("shunts",meter.shunt,sizeof(meter.shunt))==sizeof(meter.shunt);
      if (meter.confirmed) config.putUChar("r100",1);
    }
    meter.alarm=config.getUShort("batAlarm",3300);
  }
  if (ready) restoreHistory();
  static bool battStarted;
  if (!battStarted) {battStarted=true;battStart();}
  measurements=xQueueCreate(1,sizeof(Reading));
  if (!measurements || xTaskCreate(pollMeter,"ina3221",3072,nullptr,1,nullptr)!=pdPASS) {
    if (measurements) vQueueDelete(measurements);
    measurements=nullptr;sensorState=7;
  }
}
bool cryptPrefs(bool encrypt,uint8_t *bytes,size_t size,uint8_t *iv,uint8_t *tag){
  uint8_t key[32];
  Preferences store;
  if (!store.begin("roof")) return false;
  if (!store.isKey("backup")) {
    if (!encrypt) return false;
    esp_fill_random(key,sizeof(key));
    if (store.putBytes("backup",key,sizeof(key))!=sizeof(key)) return false;
  } else if (store.getBytes("backup",key,sizeof(key))!=sizeof(key)) return false;
  mbedtls_gcm_context gcm;
  mbedtls_gcm_init(&gcm);
  int rc=mbedtls_gcm_setkey(&gcm,MBEDTLS_CIPHER_ID_AES,key,256);
  if (!rc) {
    if (encrypt) rc=mbedtls_gcm_crypt_and_tag(&gcm,MBEDTLS_GCM_ENCRYPT,size,iv,12,the_mesh.self_id.pub_key,32,bytes,bytes,16,tag);
    else {
      auto output=new(std::nothrow) uint8_t[size];
      if (!output) rc=-1;
      else {
        rc=mbedtls_gcm_auth_decrypt(&gcm,size,iv,12,the_mesh.self_id.pub_key,32,tag,16,bytes,output);
        if (!rc) memcpy(bytes,output,size);
        delete[] output;
      }
    }
  }
  mbedtls_gcm_free(&gcm);
  return rc==0;
}
bool importPrefs(String data){
  if (data.length()<64 || data.length()>8192 || data.length()%2 ||
      strspn(data.c_str(),"0123456789abcdef")!=data.length()) return false;
  size_t len=data.length()/2;
  auto bytes=(uint8_t*)data.begin();
  for(size_t i=0;i<len;i++){
    char hex[]={data[2*i],data[2*i+1],0};
    bytes[i]=strtol(hex,nullptr,16);
  }
  if(!cryptPrefs(false,bytes+28,len-28,bytes,bytes+12)) return false;
  File tmp=SPIFFS.open("/roof.tmp","w");
  if(!tmp || tmp.write(bytes+28,len-28)!=len-28) return false;
  tmp.close();
  if(SPIFFS.exists("/roof.prev") && !SPIFFS.remove("/roof.prev")) return false;
  if(SPIFFS.exists("/prefs.json") && !SPIFFS.rename("/prefs.json","/roof.prev")) return false;
  if(SPIFFS.rename("/roof.tmp","/prefs.json")) return true;
  restoreIfPending();
  return false;
}
}
void roofOnline(bool up){
  static uint32_t last;
  if(up && !online) configTzTime("CET-1CEST,M3.5.0,M10.5.0/3","pool.ntp.org","time.cloudflare.com");
  if(up && (!online || millis()-last>=60000)) {
    publish();
    last=millis();
  }
  online=up;
}
void roofWeb(){

  auto &server=roofServer();
  server.on("/stations",HTTP_GET,[](){
    if(!roofAuth())return;
    auto &web=roofServer();
    int start=web.arg("from").toInt();
    if(start<0||start>=1000){web.send(400);return;}
    if(!stations.loaded||roofUploading()){web.send(503);return;}
    FILE *fp=fopen(path1000,"rb");
    if(!fp){web.send(503);return;}
    String body;
    char line[180];
    snprintf(line,sizeof line,"%u|%u|%u\n",stations.count,stations.errors,stations.drops);
    bool ok=body.reserve(3800)&&body.concat(line);
    for(int i=start;ok&&i<start+20&&i<1000;i++){
      Stations::Record r;
      if(!stations.page(fp,i,r))continue;
      char id[65];mesh::Utils::toHex(id,r.e.key,32);
      snprintf(line,sizeof line,"%s|%s|%lu|%u|%u|%ld|%ld\n",id,r.e.name,
         (unsigned long)r.e.stamp,r.e.hops,r.e.type,(long)r.e.lat,(long)r.e.lon);
      ok=body.concat(line);
    }
    fclose(fp);
    if(!ok){web.send(503);return;}
    web.send(200,"text/plain",body);
  });
  server.on("/log",HTTP_GET,[](){
    if(!roofAuth())return;
    auto &web=roofServer();
    const long from=web.arg("from").toInt();
    if(from<0 || roofUploading()){web.send(409);return;}
    String body;
    FILE *fp=fopen(web.arg("old")=="1"?flightOld:flightNew,"rb");
    if(fp){
      static char part[512];
      size_t n;
      // Past the end is an empty answer: the file may have been turned over.
      fseek(fp,0,SEEK_END);
      const bool more=from<ftell(fp);
      bool ok=body.reserve(6100) && (!more || !fseek(fp,from,SEEK_SET));
      while(ok && more && body.length()<6000 && (n=fread(part,1,min(sizeof(part),size_t(6000-body.length())),fp))) ok=body.concat(part,n);
      fclose(fp);
      if(!ok){web.send(503);return;}
    }
    web.send(200,"text/plain",body);
  });
  server.on("/live",HTTP_GET,[](){
    if (!roofAuth()) return;
    roofServer().send(200,"text/plain",summary());
  });
  server.on("/energy",HTTP_GET,[](){
    if(!roofAuth())return;
    auto &srv=roofServer();
    int k=srv.arg("ch").toInt();
    if(k<0 || k>2){srv.send(400);return;}
    String body;
    if(!body.reserve(7800)){srv.send(503);return;}
    char line[236];
    uint32_t now=millis();
    for(int i=0;i<120;++i){
      auto &p=recent[(cursor6+i)%120];
      if(!p.at || now-p.at>=120000)continue;
      snprintf(line,sizeof(line),"S|%lu|%u|%d\n",(unsigned long)(now-p.at),p.mv[k],int(p.ma10[k]));
      body+=line;
    }
    for(int i=23;i>=0;--i){
      auto &h=per[(head+24-i)%24];
      if(!h.count)continue;
      snprintf(line,sizeof(line),"H|%d|%lu|%lu|%.4f|%.5f|%.5f",i,(unsigned long)h.count,(unsigned long)h.ms,h.charge[k],h.pos[k],h.neg[k]);
      body+=line;
      for(auto &m:h.stats[k]){
        snprintf(line,sizeof(line),"|%.4f|%.4f|%.4f",m.lo,m.tot/h.count,m.hi);
        body+=line;
      }
      body+="\n";
    }
    for(int i=6;i>=0;--i){
      auto &d=days6[(day6+7-i)%7];
      if(!d.ms)continue;
      snprintf(line,sizeof(line),"D|%d|%lu|%.5f|%.5f|%.5f|%.5f\n",i,(unsigned long)d.ms,d.pv,d.load,d.in,d.out);
      body+=line;
    }
    srv.send(200,"text/plain",body);
  });
  server.on("/diag",HTTP_GET,[](){
    if(!roofAuth()) return;
    String body=summary();
    // Reserve room only for occupied slots. Never serve a partial snapshot.
    size_t capacity=4600;
    for (const auto &p:peers) if(p.count) capacity+=(p.lat || p.lon)?100:80;
    if (!body.length() || !body.reserve(capacity) || !body.concat('\n')) {roofServer().send(503);return;}
    char line[256];
    for(int age=23;age>=0;--age){
      const Hour &h=hours[(head+24-age)%24];
      snprintf(line,sizeof(line),"H|%d|%u|%u|%u|%.1f|%.2f|%d|%u|%.3f|%.1f|%.5f|%.5f|%.5f|%.3f|%.3f|%.1f|%.1f|%.5f|%.5f|%lu\n",age,h.rx,h.tx,h.forward,
         h.rx?float(h.dbm)/h.rx:0,h.rx?float(h.snr)/h.rx/4:0,h.noise,h.samples,h.samples?h.voltsSum/h.samples:0,h.peak,h.energy,h.pvWh,h.loadWh,h.samples?h.pvVolts/h.samples:0,h.samples?h.loadVolts/h.samples:0,h.pvPeak,h.loadPeak,h.inWh,h.outWh,(unsigned long)per[(head+24-age)%24].ms);
      if(!body.concat(line)){roofServer().send(503);return;}
    }
    for (auto &p:peers) if(p.count) {
      snprintf(line,sizeof(line),"P|%s|%s|%lu|%u|%d|%.2f\n",p.key,p.name,(millis()-p.seen)/1000,p.count,int(p.dbm),p.snr4*0.25);
      if (p.lat || p.lon) {
        size_t used=strlen(line)-1;
        snprintf(line+used,sizeof(line)-used,"|%ld|%ld\n",(long)p.lat,(long)p.lon);
      }
      if(!body.concat(line)){roofServer().send(503);return;}
    }
    for(unsigned i=0;i<12 && i<journal.next;i++){
      if(!body.concat("E|") || !body.concat(journal.rows[(journal.next-1-i)%12]) || !body.concat('\n')){roofServer().send(503);return;}
    }
    roofServer().send(200,"text/plain",body);
  });
  server.on("/backup",HTTP_GET,[](){
    if(!roofAuth()) return;
    auto &web=roofServer();
    StreamString data;
    if(!ready || !data.reserve(4068) || !the_mesh.getNodePrefs()->saveSerial(data) || data.length()>4068) {web.send(503);return;}
    uint8_t headBytes[28];
    esp_fill_random(headBytes,12);
    if(!cryptPrefs(true,(uint8_t*)data.begin(),data.length(),headBytes,headBytes+12)){web.send(500);return;}
    String hex;
    if (!hex.reserve((28+data.length())*2)){web.send(503);return;}
    for(size_t i=0;i<28+data.length();i++){
      uint8_t value=i<28?headBytes[i]:uint8_t(data[i-28]);
      hex+="0123456789abcdef"[value>>4];
      hex+="0123456789abcdef"[value&15];
    }
    web.sendHeader("Content-Disposition","attachment; filename=SQ6RT.prefs");
    web.send(200,"text/plain",hex);
  });
  server.on("/options",HTTP_POST,[](){
    if(!roofAuth()) return;
    auto &web=roofServer();
    if(roofUploading()){web.send(409);return;}
    String cmd=web.arg("plain");
    bool ok=false;
    bool reboot=false;
    if(cmd.startsWith("restore ") && ready && !pending) {
      ok=importPrefs(cmd.substring(8));
      reboot=ok;
    } else if(cmd.startsWith("tx ") && ready && radio_driver.isInRecvMode()) {
      int drive=cmd.substring(3).toInt();
      if (cmd.substring(3)==String(drive) && drive>=-9 && drive<=22 ) {
        if (!radio_driver.applyDrive(drive)) {web.send(503);return;}
        the_mesh.getNodePrefs()->tx_power_dbm=drive;
        the_mesh.savePrefs();
        record("TX dBm",drive);
        ok=true;
      }
    } else if(cmd.startsWith("rf ") && ready){
      int drive,mw;
      Preferences config;
      if(siscanf(cmd.c_str(),"rf %d %d",&drive,&mw)==2 && drive>=-9 && drive<=22 &&
          drive==the_mesh.getNodePrefs()->tx_power_dbm && mw>=0 && mw<=2000 && config.begin("diag")){
        uint16_t old=powerTable[drive+9];
        powerTable[drive+9]=mw;
        ok=config.putBytes("rf",powerTable,sizeof(powerTable))==sizeof(powerTable);
        if(!ok) powerTable[drive+9]=old;
      }
    } else if(cmd.startsWith("mqtt ")){
      IPAddress ip;
      Preferences config;
      if(ip.fromString(cmd.substring(5)) && (ip[0]==10 || (ip[0]==192 && ip[1]==168) ||
          (ip[0]==172 && ip[1]>=16 && ip[1]<=31) || uint32_t(ip)==0) && config.begin("diag")){
        ok=config.putUInt("broker",uint32_t(ip))==4;
        if(ok){broker=ip;publish();}
      }
    } else if(cmd.startsWith("shunts ") && !pending && ready) {
      int values[3];char extra;
      Preferences pref;
      if (siscanf(cmd.c_str(),"shunts %d %d %d%c",&values[0],&values[1],&values[2],&extra)==3 &&
          validShunt(values[0]) && validShunt(values[1]) && validShunt(values[2]) && pref.begin("diag")) {
        ok=pref.putBytes("shunts",values,sizeof(values))==sizeof(values);
        if (ok) {
          meter.confirmed=true;
          if (memcmp(values,meter.shunt,sizeof(values))) {
            memcpy(meter.shunt,values,sizeof(values));
            for(auto& rail:rails) rail=Rail{};
            for(auto& pt:recent) pt={};
            for(auto& h:hours) h={};
            for(auto& t:per) t={};
            for(auto& d:days6) d={};
            head=day6=hour6=cursor6=0; hourAt=millis(); minV=0;
            meterEpoch=esp_random()|1u;measuredMs=0;
            volts=amps=maxA=mAh=wh=0;
            sample=false;lowBattery=false;saveStatus=0;lastSave=millis()-1800000;
          }
        }
      }
    } else if(cmd.startsWith("alarm ") && !pending){
      int mv; char tail;
      if(siscanf(cmd.c_str(),"alarm %d%c",&mv,&tail)==1 && (mv==0 || (mv>=2500 && mv<=4200))){
        Preferences pref;
        ok=pref.begin("diag") && pref.putUShort("batAlarm",mv)==2;
        if(ok){meter.alarm=mv;lowBattery=sample && volts*1000<mv;}
      }
    }
    web.send(ok?200:400,"text/plain",ok?(reboot?"OK restart":"OK"):"Blad ustawien lub radio zajete");
    if(reboot){delay(500);ESP.restart();}
  });
}

void roofReport(char *reply) {
  snprintf(reply,150,"RX %u TX %u FWD %u ACK %u/%u %ums TXset %d dBm",
    radio_driver.getPacketsRecv(),radio_driver.getPacketsSent(),relayed,acks,attempts,rtt,the_mesh.getNodePrefs()->tx_power_dbm);
  if(sample) snprintf(reply+strlen(reply),150-strlen(reply)," %.3fV %.1fmA %.3fWh%s",volts,amps,wh,lowBattery?" LOW":"");
}
uint16_t roofBattery(){return sample ? uint16_t(volts*1000) : 0;}

void roofPower(char *reply){
  if(!sample){snprintf(reply,150,"INA3221 no sample code %d",sensorState);return;}
  snprintf(reply,150,"PV %.2fV %.0fmA %.2fWh BAT %.3fV %+.0fmA %+.2fWh%s OUT %.2fV %.0fmA %.2fWh%s",
    rails[0].v,rails[0].ma,rails[0].input-rails[0].output,volts,amps,wh,lowBattery?" LOW":"",
    rails[2].v,rails[2].ma,rails[2].input-rails[2].output,meter.confirmed?"":" CHECK SHUNTS");
  if (battState==batt::OK) snprintf(reply+strlen(reply),150-strlen(reply)," T %.1fC",battCenti/100.0);
}
