#include "Manage.h"
#include "Energy.h"
#include "../../examples/simple_repeater/MyMesh.h"
#include <Preferences.h>
#include <esp_task_wdt.h>
#include <esp_ota_ops.h>
#include <WebServer.h>
#include <PubSubClient.h>
#include <mbedtls/gcm.h>
#include <StreamString.h>
extern MyMesh the_mesh;
extern RADIO_CLASS radio;
extern WebServer &roofServer();
extern bool roofAuth();
extern "C" bool verifyRollbackLater() {return true;}

namespace {
struct Meter {
  int sda,scl,shunt,alarm;
} meter{20,21,50,3300};
Rail rails[3];
uint32_t gaps;
bool configured;
int sensorState;
float volts,amps,minV,maxA,mAh,wh;
uint16_t powerTable[32]{};
uint32_t lastRxMs;
bool seenRx;
bool lowBattery;
bool sample;
uint32_t lastMeasure;
uint32_t broker;
QueueHandle_t reports;
struct Report {uint32_t ip; char payload[480];};
void publisher(void*) {
  Report message;
  for (;;) {
    if (!xQueueReceive(reports,&message,portMAX_DELAY)) continue;
    WiFiClient socket;
    PubSubClient client(socket);
    client.setServer(IPAddress(message.ip),1883);
    client.setSocketTimeout(2);
    if (client.setBufferSize(128,560) && client.connect("SQ6RT-Solar")) {
      client.publish("sq6rt/solar/state",message.payload,true);
      client.disconnect();
    }
  }
}

void measure();
void loadMeter();
RTC_NOINIT_ATTR uint32_t retry;
constexpr uint32_t retryMagic=0x5a6e1101;
bool ready,pending,online;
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
struct Point6 {uint32_t at; uint16_t mv[3]; int16_t ma10[3];};
Point6 recent[120];
unsigned cursor6;
struct Day6 {uint32_t ms;double pv,load,in,out;};
Day6 days6[7];
unsigned day6,hour6;

unsigned head;
uint32_t hourAt;
struct Peer {
  char key[9],name[32];
  int dbm;
  float snr;
  uint32_t count,seen;
};
Peer peers[50];
struct Journal {unsigned next; char rows[12][48];} journal;
void record(const char *event,int code) {
  Preferences store;
  if (!store.begin("roof")) return;
  if (!journal.next && store.getBytesLength("events")==sizeof(journal))
    store.getBytes("events",&journal,sizeof(journal));
  snprintf(journal.rows[journal.next++%12],48,"%lu / %lus  %s %d", (unsigned long)time(nullptr),millis()/1000,event,code);
  store.putBytes("events",&journal,sizeof(journal));
}
void rollback() {
  if (pending) {
    record("OTA rollback",0);
    esp_ota_mark_app_invalid_rollback_and_reboot();
  }
}
}
void roofBoot() {
  esp_task_wdt_init(60,true);
  esp_task_wdt_add(nullptr);
  esp_ota_img_states_t state;
  pending=esp_ota_get_state_partition(esp_ota_get_running_partition(),&state)==ESP_OK && state==ESP_OTA_IMG_PENDING_VERIFY;
  if (esp_reset_reason()==ESP_RST_POWERON) retry=0;
  record("boot",esp_reset_reason());
  loadMeter();
}
void roofReady(){ready=true;}
void roofFault(const char *reason) {
  record(reason,0);
  rollback();
  if (retry!=retryMagic && strcmp(reason,"SPIFFS") && strcmp(reason,"IDENTITY")) {
    retry=retryMagic;
    delay(150);
    ESP.restart();
  }
  ready=false;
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
  measure();
  if (!ready) return;
  if (pending && millis()>120000) {rollback();serviceFault("OTA");return;}
  if (millis()>60000 && (pending || retry==retryMagic) && radio_driver.isInRecvMode() &&
      !digitalRead(P_LORA_BUSY) && (radio.getStatus() & 0x70)==RADIOLIB_SX126X_STATUS_MODE_RX) {
    if (pending && esp_ota_mark_app_valid_cancel_rollback()!=ESP_OK) return;
    if (pending) record("OTA OK",0);
    pending=false;
    retry=0;
  }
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
void roofNeighbour(const uint8_t *key,const char *name,int dbm,float snr) {
  char id[10];
  mesh::Utils::toHex(id,key,4);
  Peer *slot=peers;
  for (auto &p:peers) {
    if (!strcmp(id,p.key)) {slot=&p;break;}
    if (!p.count || millis()-p.seen>millis()-slot->seen) slot=&p;
  }
  if (strcmp(slot->key,id)) slot->count=0;
  strcpy(slot->key,id);
  snprintf(slot->name,32,"%.31s",name);
  for (char &c:slot->name) if (c=='|' || c=='\n' || c=='\r') c=' ';
  slot->count++;
  slot->dbm=dbm;
  slot->snr=snr;
  slot->seen=millis();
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
  mesh::Utils::sha256((uint8_t*)&waiting,4,data,15,self_id.pub_key,PUB_KEY_SIZE);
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
void measure() {
  if (!meter.shunt || millis()-lastMeasure<(configured ? 1000u : 10000u)) return;
  uint32_t elapsed=millis()-lastMeasure;
  lastMeasure=millis();
  const bool previous=sample;
  sample=false;
  uint16_t bus[3],shunt[3],id,conf;
  sensorState=1;
  if (!configured) {
    Wire.beginTransmission(0x40);
    if (Wire.endTransmission(true)!=0) { ++gaps; return; }
  }
  if (!reg16(0xfe,id) || id!=0x5449 || !reg16(0xff,id) || id!=0x3220 || !reg16(0,conf)) {
    configured=false; ++gaps; return;
  }
  // 64 averages x 6 conversions at 1.1 ms, continuous.
  if (!configured || conf!=0x7727) {
    Wire.beginTransmission(0x40); Wire.write(0); Wire.write(0x77); Wire.write(0x27);
    configured=Wire.endTransmission()==0;
    sensorState=configured?2:1;
    return;
  }
  for(int i=0;i<3;i++) {
    if(!reg16(1+i*2,shunt[i]) || !reg16(2+i*2,bus[i])) {++gaps; return;}
    if(!Rail::ok(bus[i],shunt[i])) {sensorState=3+i; ++gaps; return;}
  }
  if(bus[1]<500) {sensorState=6; ++gaps; return;}
  sensorState=0;
  uint32_t dt=previous && elapsed<4000 ? elapsed : 0;
  if(previous && !dt) ++gaps;
  Hour &bucket=hours[head];
  bucket.pvWh+=rails[0].update(bus[0],shunt[0],dt);
  float delta=rails[1].update(bus[1],shunt[1],dt);
  bucket.loadWh+=rails[2].update(bus[2],shunt[2],dt);
  per[head].push(rails,dt);
  auto &pt=recent[cursor6];
  pt.at=lastMeasure;
  for(unsigned k=0;k<3;++k){pt.mv[k]=bus[k]&0xfff8;pt.ma10[k]=int16_t(shunt[k])/8*8;}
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
  if (!minV || volts<minV) minV=volts;
  bucket.samples++;
  bucket.voltsSum+=volts;
  bucket.pvVolts+=rails[0].v; bucket.loadVolts+=rails[2].v;
  bucket.peak=max(bucket.peak,fabsf(amps));
  bucket.pvPeak=max(bucket.pvPeak,fabsf(rails[0].ma));
  bucket.loadPeak=max(bucket.loadPeak,fabsf(rails[2].ma));
  if (!lowBattery && volts*1000<meter.alarm) {
    lowBattery=true;
    record("Low mV",int(volts*1000));
  }
  if (volts*1000>meter.alarm+100) lowBattery=false;
  sample=true;
}
String summary() {
  char line[480];
  snprintf(line,sizeof(line),"%lu|%lu|%lu|%lu|%lu|%lu|%lu|%d|%d|%.2f|%d|%lu|%lu|%d|%.3f|%.2f|%.3f|%.3f|%.1f|%.2f|%.4f|%d|%d|%s",
    millis()/1000,relayed,attempts,acks,rtt,the_mesh.getTotalAirTime(),the_mesh.getReceiveAirTime(),
    the_mesh.getNodePrefs()->tx_power_dbm,lastSignal,lastSnr,radio_driver.getNoiseFloor(),
    (unsigned long)time(nullptr),ESP.getFreeHeap(),sample,volts,amps,volts*amps/1000,minV,maxA,mAh,wh,
    sample && lowBattery,pending,IPAddress(broker).toString().c_str());
  int index=the_mesh.getNodePrefs()->tx_power_dbm+9;
  char extra[128];
  snprintf(extra,sizeof(extra),"|%u|%d|%d|%d|%d|%d|%u|%u",index>=0 && index<32 ? powerTable[index] : 0,
    meter.shunt,meter.alarm,seenRx?int((millis()-lastRxMs)/1000):-1,
    the_mesh.getNodePrefs()->advert_interval*2,online?WiFi.RSSI():0,
    radio_driver.getPacketsRecv(),radio_driver.getPacketsSent());
  String result=String(line)+extra;
  snprintf(line,sizeof(line),"|%d|%lu|%.5f|%.5f",sensorState,(unsigned long)gaps,rails[1].input,rails[1].output);
  result+=line;
  for(auto &r:rails){
    snprintf(line,sizeof(line),"|%.3f|%.1f|%.3f|%.5f|%.1f",r.v,r.ma,r.watts(),r.input-r.output,r.peak);
    result+=line;
  }
  return result;
}
void publish() {
  if (!broker || !WiFi.isConnected()) return;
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
  char power[302]=",\"valid\":false";
  if(sample) snprintf(power,sizeof(power),",\"valid\":true,\"V\":%.3f,\"mA\":%.1f,\"Wh\":%.4f,\"low\":%d,\"pvV\":%.3f,\"pvMA\":%.1f,\"pvWh\":%.4f,\"loadV\":%.3f,\"loadMA\":%.1f,\"loadWh\":%.4f,\"inWh\":%.4f,\"outWh\":%.4f",
    volts,amps,wh,lowBattery,rails[0].v,rails[0].ma,rails[0].input-rails[0].output,
    rails[2].v,rails[2].ma,rails[2].input-rails[2].output,rails[1].input,rails[1].output);
  snprintf(message.payload,sizeof(message.payload),"{\"rx\":%u,\"tx\":%u,\"forward\":%u,\"rssi\":%d,\"snr\":%.2f,\"fault\":%d,\"uptime\":%lu%s}",
    radio_driver.getPacketsRecv(),radio_driver.getPacketsSent(),relayed,lastSignal,lastSnr,serviceFailed(),millis()/1000,power);
  xQueueOverwrite(reports,&message);
}
void loadMeter(){
  Preferences config;
  if (config.begin("diag",true)) {
    broker=config.getUInt("broker");
    config.getBytes("rf",powerTable,sizeof(powerTable));
    meter.alarm=config.getUShort("batAlarm",3300);
  }
  if(!Wire.begin(20,21,100000)){meter.shunt=0;sensorState=1;} else Wire.setTimeOut(12);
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
  if(up && !online) configTime(0,0,"pool.ntp.org","time.cloudflare.com");
  if(up && (!online || millis()-last>=60000)) {
    publish();
    last=millis();
  }
  online=up;
}
void roofWeb(){

  auto &server=roofServer();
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
    String body=summary()+"\n";
    body.reserve(7200);
    char line[256];
    for(int age=23;age>=0;--age){
      const Hour &h=hours[(head+24-age)%24];
      snprintf(line,sizeof(line),"H|%d|%u|%u|%u|%.1f|%.2f|%d|%u|%.3f|%.1f|%.5f|%.5f|%.5f|%.3f|%.3f|%.1f|%.1f|%.5f|%.5f\n",age,h.rx,h.tx,h.forward,
         h.rx?float(h.dbm)/h.rx:0,h.rx?float(h.snr)/h.rx/4:0,h.noise,h.samples,h.samples?h.voltsSum/h.samples:0,h.peak,h.energy,h.pvWh,h.loadWh,h.samples?h.pvVolts/h.samples:0,h.samples?h.loadVolts/h.samples:0,h.pvPeak,h.loadPeak,h.inWh,h.outWh);
      body+=line;
    }
    for (auto &p:peers) if(p.count) {
      snprintf(line,sizeof(line),"P|%s|%s|%lu|%u|%d|%.2f\n",p.key,p.name,(millis()-p.seen)/1000,p.count,p.dbm,p.snr);
      body+=line;
    }
    for(unsigned i=0;i<12 && i<journal.next;i++){
      body+="E|"; body+=journal.rows[(journal.next-1-i)%12]; body+="\n";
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
      if(sscanf(cmd.c_str(),"rf %d %d",&drive,&mw)==2 && drive>=-9 && drive<=22 &&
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
    } else if(cmd.startsWith("alarm ") && !pending){
      int mv; char tail;
      if(sscanf(cmd.c_str(),"alarm %d%c",&mv,&tail)==1 && (mv==0 || (mv>=2500 && mv<=4200))){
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
  snprintf(reply,150,"PV %.2fV %.0fmA %.2fWh BAT %.3fV %+.0fmA %+.2fWh%s OUT %.2fV %.0fmA %.2fWh",
    rails[0].v,rails[0].ma,rails[0].input-rails[0].output,volts,amps,wh,lowBattery?" LOW":"",
    rails[2].v,rails[2].ma,rails[2].input-rails[2].output);
}
