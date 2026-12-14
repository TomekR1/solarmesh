#include "Manage.h"
#include <Arduino.h>
#include <WiFi.h>
#include <NimBLEDevice.h>
#include <WebServer.h>
#include <Preferences.h>
#include <esp_ota_ops.h>
#include <esp_err.h>
#include <mbedtls/sha256.h>
#include "../../examples/simple_repeater/MyMesh.h"
#include "Panel.h"
#include "SolarName.h"
#include "Access.h"

extern MyMesh the_mesh;
namespace {
constexpr uint32_t windowMs = 900000;
constexpr uint32_t otaIdleMs = 300000;
enum Mode { Off, Wifi, AP, Bluetooth, Both, Rescue };
Mode current = Off, requested = Off;
uint32_t started, rebootAt;
WebServer web(80);
SolarName solar;
const char *fault = nullptr;
uint32_t faultAt;
// SQ6RT WIFI FIX 6.2
uint32_t webIP = 0;
bool webReady = false;
constexpr uint32_t wifiGraceMs = 45000;
void stopWeb() {
  solar.stop();
  if (webIP) web.stop();
  webIP=0;
}

bool accessPoint() { return current==AP || current==Rescue; }
bool station() { return current==Wifi || current==Both; }
String webKey, apKey;
bool changedWeb;
uint32_t pin;
char history[32][64];
unsigned nextEvent, eventCount;
struct Network { char ssid[33]; char password[64]; };
struct Request { char text[128]; };
QueueHandle_t inbox;
NimBLECharacteristic *result;

bool credentials() {
  if (webKey.length()) return true;
  Preferences prefs;
  bool storage = prefs.begin("sq6rt");
  String key = storage ? prefs.getString("keys", "") : String();
  if (key.length() != 48) {
    // Per-device bootstrap secret. Existing NVS credentials take precedence.
    const char *fresh = initialKey;
    if (storage) prefs.putString("keys", fresh);
    key = fresh;
  }
  pin = 100000 + strtoul(key.substring(40).c_str(), nullptr, 16) % 900000;
  apKey = key.substring(24,40);
  webKey = key.substring(0,24);
  if(storage){
    String custom=prefs.getString("webPass","");
    if(custom.length()>=8 && custom.length()<=48){
      webKey=custom;
      changedWeb=true;
    }
  }
  return true;
}

bool network(const char *data, char *reply) {
  const char *separator = strchr(data, '|');
  if (!separator || separator == data || separator-data > 32 ||
      strlen(separator+1) < 8 || strlen(separator+1) > 63) {
    strcpy(reply, "Err: net SSID|password (8-63)");
    return false;
  }
  Network config{};
  memcpy(config.ssid, data, separator-data);
  strcpy(config.password, separator+1);
  Preferences prefs;
  bool saved = prefs.begin("sq6rt") &&
    prefs.putBytes("network", &config, sizeof(config)) == sizeof(config);
  strcpy(reply, saved ? "OK: use svc wifi" : "Err NVS");
  return saved;
}

struct FirmwareUpload {
  esp_ota_handle_t handle = 0;
  const esp_partition_t *slot = nullptr;
  mbedtls_sha256_context sha;
  String expected;
  size_t offset = 0;
  uint32_t last = 0;
  esp_err_t error = ESP_OK;
  bool active() const { return !expected.isEmpty(); }
  void clear() {
    if (handle) esp_ota_abort(handle);
    handle = 0;
    expected = "";
    offset = 0;
    mbedtls_sha256_free(&sha);
  }
  bool append(const String &data) {
    uint8_t bytes[1024];
    if (!expected.length() || data.isEmpty() || data.length()>2048 || data.length()%2 ||
        strspn(data.c_str(),"0123456789abcdef") != data.length()) return false;
    size_t n = data.length()/2;
    for (size_t i=0; i<n; i++) {
      char pair[] = {data[2*i],data[2*i+1],0};
      bytes[i] = strtol(pair,nullptr,16);
    }
    if (!offset) {
      slot = esp_ota_get_next_update_partition(nullptr);
      if (!slot || n < 24 || bytes[0]!=0xe9 || bytes[12]!=5 || bytes[13]!=0) { error=ESP_ERR_INVALID_ARG; return false; }
      error=esp_ota_begin(slot, OTA_WITH_SEQUENTIAL_WRITES, &handle);
      if (error!=ESP_OK) return false;
      mbedtls_sha256_init(&sha);
      mbedtls_sha256_starts_ret(&sha,0);
    }
    if (offset+n > slot->size) { error=ESP_ERR_INVALID_SIZE; return false; }
    error=esp_ota_write(handle,bytes,n);
    if (error!=ESP_OK) return false;
    mbedtls_sha256_update_ret(&sha,bytes,n);
    offset += n;
    last = millis();
    return true;
  }
  bool finish() {
    if (!handle) {error=ESP_ERR_INVALID_STATE;return false;}
    uint8_t hash[32];
    char actual[65];
    mbedtls_sha256_finish_ret(&sha,hash);
    for (int i=0; i<32; i++) snprintf(actual+2*i,3,"%02x",hash[i]);
    if (expected != actual) {error=ESP_ERR_INVALID_CRC;return false;}
    error = esp_ota_end(handle);
    handle = 0;
    if (error==ESP_OK) error=esp_ota_set_boot_partition(slot);
    return error==ESP_OK;
  }
} ota;

void status(char *reply) {
  IPAddress ip(0,0,0,0);
  if (accessPoint()) ip=WiFi.softAPIP();
  if (station()) ip=WiFi.localIP();
  snprintf(reply, 150, "WiFi=%s BLE=%d left=%lus heap=%u",
    ip.toString().c_str(), result!=nullptr,
    current==Off ? 0UL : (unsigned long)((windowMs-min(windowMs,uint32_t(millis()-started)))/1000),
    ESP.getFreeHeap());
  if (fault) snprintf(reply,150,"WiFi=%s BLE=%d LoRa FAULT %s WWW=%s",ip.toString().c_str(),result!=nullptr,fault,webIP?"ready":"waiting");
}

class Incoming : public NimBLECharacteristicCallbacks {
  void onWrite(NimBLECharacteristic *c, ble_gap_conn_desc *connection) override {
    if (!connection->sec_state.authenticated || !connection->sec_state.encrypted) return;
    auto value = c->getValue();
    if (value.size()==0 || value.size()>=sizeof(Request)) return;
    Request message{};
    memcpy(message.text,value.data(),value.size());
    xQueueSend(inbox,&message,0);
  }
} incoming;

void beginBLE() {
  NimBLEDevice::init("SQ6RT Solar");
  NimBLEDevice::setSecurityAuth(true,true,true);
  NimBLEDevice::setSecurityIOCap(BLE_HS_IO_DISPLAY_ONLY);
  NimBLEDevice::setSecurityPasskey(pin);
  auto server = NimBLEDevice::createServer();
  server->advertiseOnDisconnect(true);
  auto uart = server->createService("6e400001-b5a3-f393-e0a9-e50e24dcca9e");
  auto input = uart->createCharacteristic("6e400002-b5a3-f393-e0a9-e50e24dcca9e",
      NIMBLE_PROPERTY::WRITE | NIMBLE_PROPERTY::WRITE_AUTHEN,127);
  input->setCallbacks(&incoming);
  result = uart->createCharacteristic("6e400003-b5a3-f393-e0a9-e50e24dcca9e",
      NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::READ_AUTHEN);
  result->setValue("SQ6RT ready");
  uart->start();
  auto advertising = NimBLEDevice::getAdvertising();
  advertising->addServiceUUID(uart->getUUID());
  advertising->setScanResponse(true);
  advertising->start();
}

void localCommand(const char *cmd, char *reply) {
  if (fault) {
    if (!strcmp(cmd,"restart") && !ota.active()) {
      rebootAt=millis()+1500;
      strcpy(reply,"Restart");
    } else strcpy(reply,"Radio fault");
    return;
  }
  char line[64]{};
  if (!strcmp(cmd,"stats")) the_mesh.formatPacketStatsReply(reply);
  else if (!strcmp(cmd,"radio")) the_mesh.formatRadioStatsReply(reply);
  else if (!strcmp(cmd,"neighbors")) the_mesh.formatNeighborsReply(reply);
  else if (!strcmp(cmd,"advert")) strcpy(line,"advert.zerohop");
  else if (!strncmp(cmd,"interval ",9) && strlen(cmd)<14 && cmd[9] &&
           strspn(cmd+9,"0123456789")==strlen(cmd+9) && atoi(cmd+9)%2==0)
    snprintf(line,sizeof(line),"set advert.interval %s",cmd+9);
  else if (!strcmp(cmd,"svc off") || !strcmp(cmd,"svc status") || !strcmp(cmd,"svc extend"))
    serviceAdmin(cmd,reply);
  else strcpy(reply,"Err command");
  if (*line) the_mesh.handleCommand(0,line,reply);
}

bool allowed() {
  if (!webKey.length() || !web.authenticate("admin",webKey.c_str())) {
    web.requestAuthentication(DIGEST_AUTH,"SQ6RT");
    return false;
  }
  if (web.method()==HTTP_POST && web.header("X-SQ6RT")!="1") {
    web.send(403); return false;
  }
  web.sendHeader("Cache-Control","no-store");
  return true;
}

void setupRoutes() {
  const char *headers[] = {"X-SQ6RT"};
  web.collectHeaders(headers,1);
  auto home=[](){
    if (!allowed()) return;
    web.sendHeader("Content-Encoding","gzip");
    web.send_P(200,"text/html; charset=utf-8",(const char*)panel,sizeof(panel));
  };
  web.on("/",HTTP_GET,home);
  web.on("/index.html",HTTP_GET,home);
  web.on("/",HTTP_HEAD,[](){if(allowed()) web.send(200,"text/html","");});
  web.on("/favicon.ico",HTTP_GET,[](){web.send(204);});
  web.onNotFound([](){
    Serial.printf("HTTP 404: %s\n",web.uri().c_str());
    web.send(404,"text/plain","SQ6RT: Not found");
  });
  web.on("/data",HTTP_GET,[](){
    if (!allowed()) return;
    String body;
    body.reserve(3200);
    char buf[256]{};
    status(buf);
    body += buf;
    body += "\n";
    if (fault) {
      web.send(200,"text/plain",body+"FAULT");
      return;
    }
    the_mesh.formatPacketStatsReply(buf);
    body += buf;
    body += "\n";
    the_mesh.formatRadioStatsReply(buf);
    body += buf;
    body += "\n";
    char line[64]="get radio";
    the_mesh.handleCommand(0,line,buf);
    body += buf;
    body += "\n";
    the_mesh.formatNeighborsReply(buf);
    for (char *p=buf; *p; ++p) if (*p==10) *p=59;
    body += buf;
    body += "\n";
    for (unsigned i=0;i<eventCount;i++) {
      body += history[(nextEvent+31-i)%32];
      body += "\n";
    }
    web.send(200,"text/plain",body);
  });
  web.on("/cmd",HTTP_POST,[](){
    if (!allowed()) return;
    char reply[256]{};
    localCommand(web.arg("plain").c_str(),reply);
    web.send(200,"text/plain",reply);
  });
  web.on("/password",HTTP_POST,[](){
    if(!allowed())return;
    if(ota.active() || rebootAt){web.send(409,"text/plain","Trwa aktualizacja");return;}
    String next=web.arg("plain");
    bool valid=next.length()>=8 && next.length()<=48 && next!=webKey;
    for(size_t i=0;i<next.length();++i) if(next[i]<33 || next[i]>126)valid=false;
    if(!valid){web.send(400,"text/plain","Wybierz inne hasło, 8–48 znaków ASCII bez spacji.");return;}
    Preferences prefs;
    if(!prefs.begin("sq6rt") || prefs.putString("webPass",next)!=next.length() ||
       prefs.getString("webPass","")!=next){
      web.send(500,"text/plain","Błąd zapisu NVS");return;
    }
    webKey=next;changedWeb=true;
    web.send(200,"text/plain","OK");
  });
  web.on("/network",HTTP_POST,[](){
    if (!allowed()) return;
    if (!accessPoint() || ota.active()) {
      web.send(409,"text/plain","Uzyj svc setup przed konfiguracja sieci"); return;
    }
    char reply[128]{};
    bool ok=network(web.arg("plain").c_str(),reply);
    if (ok && fault) strcpy(reply,"Zapisano. Uruchom ponownie ESP.");
    web.send(ok?200:400,"text/plain",reply);
  });
  web.on("/ota",HTTP_GET,[](){
    if (!allowed()) return;
    if (!ota.active()) {web.send(409,"text/plain","OTA not armed");return;}
    web.send(200,"text/plain",String(ota.offset));
  });
  web.on("/ota",HTTP_POST,[](){
    if (!allowed()) return;
    if (!ota.active() || rebootAt) {web.send(409,"text/plain","OTA not armed");return;}
    if (web.arg("pos")!=String(ota.offset)) {
      web.send(409,"text/plain",String(ota.offset));return;
    }
    started=ota.last=millis();
    ota.error=ESP_ERR_INVALID_ARG;
    bool done = web.hasArg("finish");
    bool ok = done ? ota.finish() : ota.append(web.arg("plain"));
    if (!ok) {
      String message=String("OTA ")+String(ota.offset)+": "+esp_err_to_name(ota.error);
      Serial.println(message);
      ota.clear();web.send(400,"text/plain",message);return;
    }
    if (done) {
      ota.clear();rebootAt=millis()+1500;
      web.send(200,"text/plain","OK");return;
    }
    web.send(200,"text/plain",String(ota.offset));
  });
}
}

void serviceEvent(const char *kind,int bytes,float rssi,float snr) {
  if (!strcmp(kind,"RX")) roofRx(rssi,snr);
  static unsigned txFailures;
  if (!strcmp(kind,"TX")) txFailures=0;
  if (!strcmp(kind,"FAIL") && ++txFailures>=3) serviceFault("TX");
  char *row = history[nextEvent];
  int used = snprintf(row,64,"%lus  %s  %d B",(unsigned long)(millis()/1000),kind,bytes);
  if (!strcmp(kind,"RX")) snprintf(row+used,64-used,"  %.0f dBm  %+.2f dB",rssi,snr);
  nextEvent = (nextEvent+1)%32;
  if (eventCount<32) eventCount++;
}

bool serviceUSB(const char *cmd,char *reply) {
  if (!strncmp(cmd,"net ",4)) {
    network(cmd+4,reply);
    return true;
  }
  return serviceAccess(cmd,reply) || serviceAdmin(cmd,reply);
}

// Called only for authenticated MeshCore administrators and the local USB console.
// Keep credential replies out of HTTP and BLE command dispatch.
bool serviceAccess(const char *cmd, char *reply) {
  if (strncmp(cmd,"svc ",4)) return false;
  const char *action=cmd+4;
  bool setup=!strcmp(action,"setup");
  bool pair=!strcmp(action,"pair");
  if(!strcmp(action,"webreset")){
    Preferences prefs;
    if(!prefs.begin("sq6rt") || (prefs.isKey("webPass") && !prefs.remove("webPass"))){
      strcpy(reply,"Err NVS");return true;
    }
    webKey="";changedWeb=false;credentials();
    strcpy(reply,"WWW reset OK. svc keys");return true;
  }
  if (!setup && !pair && strcmp(action,"keys")) return false;
  if (!credentials()) {
    strcpy(reply,"Err NVS");
    return true;
  }
  if (ota.active() && (setup || pair)) {strcpy(reply,"OTA busy");return true;}
  if (setup || pair) {
    requested=setup ? (fault ? Rescue : AP) : Bluetooth;
    faultAt=started=millis();
  }
  if (pair) snprintf(reply,150,"SQ6RT Solar BLE PIN %06u / 15 min",pin);
  else if (setup) snprintf(reply,150,"SQ6RT-Solar %s / http://192.168.4.1 / admin %s / 15 min",apKey.c_str(),changedWeb?"[custom]":webKey.c_str());
  else snprintf(reply,150,"admin %s | AP %s | PIN %06u",changedWeb?"[custom]":webKey.c_str(),apKey.c_str(),pin);
  return true;
}

bool serviceAdmin(const char *cmd,char *reply) {
  if (strncmp(cmd,"svc ",4)) return false;
  cmd += 4;
  if (!strcmp(cmd,"power")) {roofPower(reply);return true;}
  if (!strcmp(cmd,"report")) {roofReport(reply);return true;}
  if (!strcmp(cmd,"status")) {
    status(reply);
    return true;
  }
  if (!strncmp(cmd,"ota ",4) && strlen(cmd+4)==64 &&
      strspn(cmd+4,"0123456789abcdef")==64 && (station() || accessPoint())) {
    if (ota.active() && ota.expected==cmd+4) {ota.last=millis();strcpy(reply,"OK OTA armed");return true;}
    if (ota.active()) {strcpy(reply,"OTA busy");return true;}
    ota.clear();
    ota.expected = cmd+4;
    started = ota.last = millis();
    strcpy(reply,"OK OTA armed");
    return true;
  }
  if (!strcmp(cmd,"ota abort")) {ota.clear();strcpy(reply,"OK OTA aborted");return true;}
  if (ota.active()) {strcpy(reply,"OTA busy");return true;}
  if (!strcmp(cmd,"restart")) {
    rebootAt=millis()+1500;
    strcpy(reply,"Restart");
    return true;
  }
  if (!strcmp(cmd,"wifi")) requested=Wifi;
  else if (!strcmp(cmd,"ap")) requested=AP;
  else if (!strcmp(cmd,"ble")) requested=Bluetooth;
  else if (!strcmp(cmd,"both")) requested=Both;
  else if (!strcmp(cmd,"off")) requested=Off;
  else if (strcmp(cmd,"extend") || current==Off) {
    strcpy(reply,"Err: wifi/ap/ble/both/off/status/extend");
    return true;
  }
  faultAt=started=millis();
  strcpy(reply,requested==Off ? "OK off" : "OK 15 min");
  return true;
}

bool serviceActive() {
  return requested!=Off || current!=Off || rebootAt;
}

void serviceFault(const char *reason) {
  if (fault) return;

  digitalWrite(E22P_EN, LOW);
  roofFault(reason);
  fault=reason;
  faultAt=started=millis();
  requested=Wifi;
}

bool serviceFailed() { return fault!=nullptr; }

void serviceLoop() {
  // Do not let an old failure deadline cancel a new connection attempt.
  if (fault && current==requested && !ota.active()) {
    if (current==Off && millis()-faultAt>=30000) requested=Rescue;
    if (station()) {
      if (WiFi.isConnected() && uint32_t(WiFi.localIP())) faultAt=millis();
      else if (millis()-faultAt>=wifiGraceMs) requested=Rescue;
    }
  }
  if (!serviceActive()) return;
  if (rebootAt) {
    if (int32_t(millis()-rebootAt)>=0) ESP.restart();
    return;
  }
  if (ota.active() && millis()-ota.last>otaIdleMs) {Serial.println("OTA idle timeout");ota.clear();}
  if (!fault && !ota.active() && millis()-started>=windowMs) requested=Off;
  if (ota.active() && current!=requested) requested=current;
  if (current!=requested) {
    Mode next=requested;
    const bool wantSTA=next==Wifi || next==Both;
    const bool wantAP=next==AP || next==Rescue;
    const bool wantBLE=next==Bluetooth || next==Both;
    Network config{};
    if (next!=Off && !credentials()) {requested=Off;return;}
    if (wantSTA) {
      Preferences prefs;
      if (!prefs.begin("sq6rt",true) ||
          prefs.getBytes("network",&config,sizeof(config))!=sizeof(config) || !config.ssid[0]) {
        Serial.println("Configure network first");
        requested=fault ? Rescue : AP;
        return;
      }
      config.ssid[32]=0;config.password[63]=0;
    }
    stopWeb();
    if (result && !wantBLE) {
      NimBLEDevice::deinit(true);
      result=nullptr;
      if(inbox) xQueueReset(inbox);
    }
    WiFi.persistent(false);
    bool ok=true;
    if (wantSTA) {
      // Switch interfaces directly, never deinitialise and reinitialise WiFi together.
      ok=WiFi.mode(WIFI_STA);
      if(ok) {
        WiFi.setSleep(false);
        WiFi.setAutoReconnect(true);
        if(!station() || !WiFi.isConnected()) WiFi.begin(config.ssid,config.password);
      }
    } else if (wantAP) {
      ok=WiFi.mode(WIFI_AP);
      if(ok) {WiFi.setSleep(false);ok=WiFi.softAP("SQ6RT-Solar",apKey.c_str());}
    } else if (station() || accessPoint()) {
      ok=WiFi.mode(WIFI_OFF);
    }
    faultAt=millis();
    if (!ok) {
      Serial.println("WiFi mode change failed; restart pending");
      rebootAt=millis()+1500;
      return;
    }
    current=next;
    if (wantBLE && !result) {
      if(!inbox) inbox=xQueueCreate(3,sizeof(Request));
      if(inbox) beginBLE();
    }
  }
  const bool online=station() && WiFi.isConnected() && uint32_t(WiFi.localIP());
  roofOnline(online);
  uint32_t ip=accessPoint()?uint32_t(WiFi.softAPIP()):(online?uint32_t(WiFi.localIP()):0);
  // Wait for DHCP / AP address before listening. Rebind when the address changes.
  if (ip!=webIP && !ota.active()) {
    stopWeb();
    if (ip) {
      if (!webReady) {setupRoutes();roofWeb();webReady=true;}
      web.begin();
      webIP=ip;
      Serial.printf("WWW ready: http://%s/\n",IPAddress(ip).toString().c_str());
    }
  }
  if (webIP) {
    web.handleClient();
    if (!ota.active() && ip) solar.poll(ip);
  }
  Request message;
  if (result && xQueueReceive(inbox,&message,0)) {
    char reply[256]{};
    String cmd(message.text);
    cmd.trim();
    if (!strncmp(message.text,"net ",4)) network(message.text+4,reply);
    else if (!serviceAdmin(cmd.c_str(),reply)) localCommand(cmd.c_str(),reply);
    result->setValue(reply);
  }
  delay(1);
}

WebServer &roofServer(){return web;}
bool roofAuth(){return allowed();}

bool roofUploading(){return ota.active() || rebootAt;}
