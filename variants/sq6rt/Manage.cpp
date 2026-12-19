#include "Manage.h"
#include <Arduino.h>
#include <WiFi.h>
#include <lwip/etharp.h>
#include <lwip/tcpip.h>
#include <atomic>
#include <NimBLEDevice.h>
#include <WebServer.h>
#include <Preferences.h>
#include <esp_ota_ops.h>
#include <esp_err.h>
#include <esp_wifi.h>
#include <mbedtls/sha256.h>
#include "../../examples/simple_repeater/MyMesh.h"
#include "Panel.h"
#include "SolarName.h"
#include "WebOut.h"
#include "LinkProbe.h"
#include <mbedtls/base64.h>

extern MyMesh the_mesh;
namespace {
constexpr uint32_t windowMs = 3600000;
constexpr uint32_t otaIdleMs = 300000;
// The login challenge outlives a watchdog reset. A new one after every start
// threw phones out of the panel, as they do not repeat the login by themselves.
RTC_NOINIT_ATTR struct LoginSeed {uint32_t magic;char nonce[33],opaque[33];uint32_t sum;} loginSeed;
static uint32_t loginSum() {
  uint32_t h=2166136261u;
  for (char c:loginSeed.nonce) h=(h^uint8_t(c))*16777619u;
  for (char c:loginSeed.opaque) h=(h^uint8_t(c))*16777619u;
  return h;
}
enum Mode { Off, Wifi, AP, Bluetooth, Both, Rescue };
uint8_t wifiPolicy=3;
constexpr uint8_t minutes[]={5,15,30,60,0};
uint32_t serviceWindow(Mode mode){
 if(mode==Bluetooth)return 900000;
 if(mode==Rescue)return windowMs;
 return minutes[wifiPolicy%5]*60000u;
}
Mode current = Off, requested = Off;
uint32_t started, rebootAt, modeAfterPost;
class SolarServer : public WebServer {
  WebOut<WiFiClient> out;
 protected:
  size_t queue(const char *b,size_t n,bool constant) {
    return out.add(_currentClient,(const uint8_t*)b,n,constant,millis()) ? n : 0;
  }
  size_t _currentClientWrite(const char *b,size_t n) override {return queue(b,n,false);}
  size_t _currentClientWrite_P(PGM_P b,size_t n) override {return queue(b,n,true);}
 public:
  SolarServer(): WebServer(80) {}
  // Speculative browser sockets otherwise hold the single HTTP worker for 5 s.
  void handleClient() {
    out.pump(millis());
    if (out.full()) return;
    if (_currentStatus==HC_WAIT_READ && millis()-_statusChange>=1500u &&
        !_currentClient.available()) {
      _currentClient.stop();
      _currentStatus=HC_NONE;
    }
    WebServer::handleClient();
    out.finish();
    out.pump(millis());
  }
  bool listening() { return bool(_server); }
  // WebServer keeps one nonce for everybody and replaces it on every 401. A
  // second tab or a reboot then logged out a running upload. Keep the nonce and
  // tell a client with an old one to repeat silently with the same password.
  void resumeLogin() {
    if (_snonce.length()) return;
    constexpr uint32_t magic=0x53513139;
    if (loginSeed.magic!=magic || loginSeed.sum!=loginSum() || loginSeed.nonce[32] || loginSeed.opaque[32] ||
        strlen(loginSeed.nonce)!=32 || strlen(loginSeed.opaque)!=32) {
      memset(&loginSeed,0,sizeof(loginSeed));
      strncpy(loginSeed.nonce,_getRandomHexString().c_str(),32);
      strncpy(loginSeed.opaque,_getRandomHexString().c_str(),32);
      loginSeed.sum=loginSum();
      loginSeed.magic=magic;
    }
    _srealm="SQ6RT";
    _snonce=loginSeed.nonce;
    _sopaque=loginSeed.opaque;
  }
  bool staleLogin() {
    String auth=header("Authorization");
    return auth.startsWith("Digest") && _extractParam(auth,"nonce=\"",'"')!=_snonce;
  }
  void challenge() {
    const bool stale=staleLogin();
    resumeLogin();
    sendHeader("WWW-Authenticate",String("Digest realm=\"")+_srealm+"\", qop=\"auth\", nonce=\""+_snonce+
      "\", opaque=\""+_sopaque+(stale?"\", stale=true":"\""));
    send(401,"text/plain","Zaloguj sie");
  }
  void shutdown() { out.drop(); _currentClient.stop(); stop(); }
};
SolarServer web;
LinkProbe probe;
SolarName solar;
const char *fault = nullptr;
uint32_t faultAt;
// Unattended operation.
uint32_t faultedAt, offAt, linkAt;
bool userOff;            // Wi-Fi switched off on purpose, survives until restart
bool bootWindow;         // short Wi-Fi session after every start
bool viaWifi;            // this image was installed over the home network
bool netChanged, netSpare;
uint8_t netSlot;         // 0 = chosen network, 1 = previous one
constexpr uint32_t bootWindowMs=600000, faultRestartMs=1800000, idleRejoinMs=3600000;
uint32_t sessionLimit(Mode mode) {
  return fault ? 0 : bootWindow ? bootWindowMs : serviceWindow(mode);
}
// Small C3 boards have a poorly matched antenna, worse with a wire on GPIO21
// beside it. Full power then breaks the link, so start at 8.5 dBm and try more
// only while the router does not answer. Unit: 0.25 dBm.
constexpr int8_t wifiLevels[]={34,52,72};
constexpr uint32_t wifiLevelMs=14000;
uint8_t wifiLevel=0,wifiBest=0,badLevels=0;
uint32_t levelAt;
// After each connection: 12 pings to the router at every power level, keep the
// one with the fewest losses. Later 3 pings a minute while nobody uses the panel.
int8_t score[3]={-1,-1,-1};
bool tuneDue,tuning,pinging,routerAnswers;
uint32_t probeAt;
unsigned silent;
void wifiPower() {
  int8_t now=0;
  if (esp_wifi_get_max_tx_power(&now)==ESP_OK && now!=wifiLevels[wifiLevel])
    esp_wifi_set_max_tx_power(wifiLevels[wifiLevel]);
}
// Bind the HTTP server only after the interface has acquired an address.
uint32_t webIP = 0;
bool webReady = false;
// A bound socket alone does not establish that the panel is reachable.
bool afterOta, retryWifi, cooling, panelSeen;
uint32_t lastHttp, recoveredAt;
unsigned recoveries;
uint32_t awakeSince;
bool awakeWindow, awakeSTA, stalledRetry, autoAP;
uint32_t announcedAt, fallbackAt;
bool announceDue;
// Run on the lwIP thread. Announce only our own current STA address,
// never a stale address from a previous DHCP lease or the AP interface.
void announceAddress(void *arg) {
  auto *n=netif_default;
  if (n && netif_is_up(n) && netif_is_link_up(n) &&
      ip4_addr_get_u32(netif_ip4_addr(n))==uintptr_t(arg))
    etharp_gratuitous(n);
}
void wakeSTA() {awakeSince=millis();awakeWindow=announceDue=true;}
void panelRequest() {
  panelSeen=true;
  lastHttp=millis();
  stalledRetry=false;
  afterOta=retryWifi=false;
  if (current==Wifi) {awakeSince=lastHttp;awakeWindow=true;}
  if (bootWindow) {bootWindow=false;started=millis();}
}
// The time limit must not cut off somebody who is working with the panel.
// A forgotten open tab gets at most one extra hour.
bool panelBusy() {
  return panelSeen && webIP && millis()-lastHttp<120000u &&
         millis()-started<sessionLimit(current)+3600000u;
}
bool staleWifi() {
  return current==Wifi && requested==Wifi && webIP && !cooling &&
         millis()-lastHttp>=30000u;
}
constexpr uint32_t wifiGraceMs = 45000;
// A network that already worked since this start is worth waiting for: the own
// access point takes the station out of the house network for two minutes.
constexpr uint32_t wifiKnownMs=300000, wifiLostMs=3600000;
bool goodNet[2],tunedOnce;
uint32_t lastOnline;
uint32_t wifiGrace() {return goodNet[netSlot] ? wifiKnownMs : wifiGraceMs;}
void stopWeb() {
  solar.stop();
  if (webIP) web.shutdown();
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
std::atomic<unsigned> bleDrops{0};
unsigned wifiLosses, bindRetries, bleFailures;
void serviceCounters(char *buf,size_t len) {
  snprintf(buf,len,"|%u|%u|%u|%u",wifiLosses,bindRetries,bleFailures,bleDrops.load());
}

bool credentials() {
  if (webKey.length()) return true;
  Preferences prefs;
  bool storage = prefs.begin("sq6rt");
  if (!storage) return false;
  String key = storage ? prefs.getString("keys", "") : String();
  if (key.length() != 48) {
    // Per-device bootstrap secret. Existing NVS credentials take precedence.
    char fresh[49];
    for (unsigned i=0;i<6;i++) snprintf(fresh+8*i,9,"%08x",esp_random());
    if (prefs.putString("keys",fresh)!=48) return false;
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
  Network old{}, spare{};
  bool saved = prefs.begin("sq6rt");
  // Keep the working network. Typing errors, also several in a row, must not
  // cut off the station: only a network that is connected now replaces the spare.
  const bool proven=station() && webIP && !netSlot;
  if (saved && prefs.getBytes("network",&old,sizeof(old))==sizeof(old) && old.ssid[0] &&
      memcmp(&old,&config,sizeof(old)) &&
      (proven || prefs.getBytes("network2",&spare,sizeof(spare))!=sizeof(spare)))
    saved = prefs.putBytes("network2",&old,sizeof(old))==sizeof(old);
  saved = saved && prefs.putBytes("network", &config, sizeof(config)) == sizeof(config);
  if (saved) netSlot=0;
  strcpy(reply, saved ? "OK: use svc wifi" : "Err NVS");
  return saved;
}

// Keep the service window across an OTA reboot only. The previous image
// can also consume this record on rollback if it supports this protocol.
constexpr uint32_t restartDelay=4000;
uint32_t bootNonce;
bool resumeSet;
bool saveResume() {
  Preferences store;
  return store.begin("sq6rt") && store.putUChar("otaMode",accessPoint()?2:1)==1;
}
void removeResume() {
  Preferences store;
  if (store.begin("sq6rt") && store.isKey("otaMode")) store.remove("otaMode");
}
bool allowed();
void bootStatus() {
  if (!allowed()) return;
  if (current==Wifi && !awakeSTA) wakeSTA();
  const auto* app=esp_ota_get_app_description();
  const auto* slot=esp_ota_get_running_partition();
  if (!app || !slot) {web.send(503);return;}
  char elf[65],line[224];
  for (int i=0;i<32;i++) snprintf(elf+2*i,3,"%02x",app->app_elf_sha256[i]);
  const char* phase=fault?"fault":roofPending()?"pending":radioChecked()?"ready":"checking";
  snprintf(line,sizeof(line),"6.6-rc23|%08x|%s|%s|%lu|%u|%s",
    bootNonce,elf,phase,millis()/1000,unsigned(slot->subtype),fault?fault:"");
  web.send(200,"text/plain",line);
}

struct FirmwareUpload {
  esp_ota_handle_t handle = 0;
  const esp_partition_t *slot = nullptr;
  mbedtls_sha256_context sha;
  String expected;
  size_t offset = 0, total = 0;
  uint32_t session=0;
  uint32_t last = 0;
  esp_err_t error = ESP_OK;
  bool active() const { return !expected.isEmpty(); }
  void clear() {
    if (handle) esp_ota_abort(handle);
    handle = 0;
    expected = "";
    offset = total = 0;
    session=0;
    slot=nullptr;
    mbedtls_sha256_free(&sha);
  }
  bool append(const String &data) {
    static uint8_t bytes[1536];
    size_t n=0;
    if (!active() || !total || offset>=total || data.isEmpty() || data.length()>2048 ||
        mbedtls_base64_decode(bytes,sizeof(bytes),&n,(const uint8_t*)data.c_str(),data.length()) ||
        n!=min(sizeof(bytes),total-offset)) return false;
    if (!offset) {
      // IDF application descriptor follows the first segment header. Bootloaders do not contain it here.
      if (!slot || n<288 || bytes[0]!=0xe9 || !bytes[1] || bytes[1]>16 ||
          (bytes[12] | (bytes[13]<<8))!=CONFIG_IDF_FIRMWARE_CHIP_ID ||
          memcmp(bytes+32,"\x32\x54\xcd\xab",4)) {
        error=ESP_ERR_INVALID_ARG; return false;
      }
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
    if (!handle || offset!=total) {error=ESP_ERR_INVALID_STATE;return false;}
    uint8_t hash[32];
    char actual[65];
    mbedtls_sha256_finish_ret(&sha,hash);
    for (int i=0; i<32; i++) snprintf(actual+2*i,3,"%02x",hash[i]);
    if (expected != actual) {error=ESP_ERR_INVALID_CRC;return false;}
    error = esp_ota_end(handle);
    handle = 0;
    if (error!=ESP_OK) return false;
    if (!saveResume()) {error=ESP_ERR_INVALID_STATE;return false;}
    error=esp_ota_set_boot_partition(slot);
    if (error!=ESP_OK) removeResume();
    return error==ESP_OK;
  }
} ota;

void status(char *reply) {
  IPAddress ip(0,0,0,0);
  if (accessPoint()) ip=WiFi.softAPIP();
  if (station() && WiFi.isConnected()) ip=WiFi.localIP();
  snprintf(reply, 150, "WiFi=%s BLE=%d left=%lus heap=%u",
    ip.toString().c_str(), result!=nullptr,
    current==Off ? 0UL : (unsigned long)((sessionLimit(current)-min(sessionLimit(current),uint32_t(millis()-started)))/1000),
    unsigned(ESP.getFreeHeap()));
  snprintf(reply+strlen(reply),150-strlen(reply)," mode=%s WWW=%s policy=%u rc23%s retry=%u ota=%ld httpIdle=%lus%s%s up=%lu rssi=%d wtx=%d",
    accessPoint()?"AP":station()?"STA":"off",webIP?"ready":"waiting",unsigned(wifiPolicy),netSlot?" net=2":"",recoveries,
    ota.active()?long(ota.offset):-1L,(unsigned long)((millis()-lastHttp)/1000u),fault?" LoRa FAULT ":"",fault?fault:"",
    (unsigned long)(millis()/1000u),station()&&webIP?int(WiFi.RSSI()):0,wifiLevels[wifiLevel]/4);
}

bool nextLevel(int from) {
  for (int i=from;i<3;i++) if (!(badLevels&(1u<<i))) {wifiLevel=i;probeAt=millis();return true;}
  return false;
}
void tuned() {
  int best=-1;
  // More power only for a clear gain of two answers.
  for (int i=0;i<3;i++) if (score[i]>=0 && (best<0 || score[i]>=score[best]+2)) best=i;
  routerAnswers=best>=0 && score[best]>0;
  // Router ignores pings: decide from its signal.
  if (!routerAnswers) best=WiFi.RSSI()<-75 ? 1 : 0;
  wifiLevel=wifiBest=best;
  tuning=false;silent=0;tunedOnce=true;
}
void linkCare(bool online) {
  if (pinging) {
    const int n=probe.result();
    if (n<0) return;
    pinging=false;
    if (tuning && online) {
      score[wifiLevel]=n;
      if (!nextLevel(wifiLevel+1)) tuned();
    } else if (!tuning && online) {
      if (n) {routerAnswers=true;silent=0;}
      else if (routerAnswers && ++silent>=3) {silent=0;retryWifi=true;tunedOnce=false;}
    }
    return;
  }
  if (!online) {
    // This level broke the link: do not try it again until the next start.
    if (tuning) {
      if (wifiLevel) badLevels|=1u<<wifiLevel;
      tuning=false;tuneDue=true;wifiLevel=wifiBest;
    }
    return;
  }
  if (ota.active()) {if (tuning) tuned();return;}
  if (tuneDue) {
    tuneDue=false;tuning=true;
    score[0]=score[1]=score[2]=-1;
    nextLevel(0);
  } else if (tuning) {
    if (millis()-probeAt<1000) return;
    if (probe.start(uint32_t(WiFi.gatewayIP()),12)) pinging=true;
    else tuned();
  } else if (millis()-probeAt>=60000 && millis()-lastHttp>=60000) {
    probeAt=millis();
    pinging=probe.start(uint32_t(WiFi.gatewayIP()),3);
  }
}
void linkReport(char *reply) {
  char part[3][8];
  for (int i=0;i<3;i++) {if (score[i]<0) strcpy(part[i],"-");else snprintf(part[i],8,"%d/12",score[i]);}
  snprintf(reply,150,"RSSI %d dBm | kanal %d | AP %s | 8 dBm %s | 13 dBm %s | 18 dBm %s | TX %d dBm%s",
    station()&&webIP?int(WiFi.RSSI()):0,int(WiFi.channel()),WiFi.BSSIDstr().c_str(),part[0],part[1],part[2],wifiLevels[wifiLevel]/4,tuning?" (pomiar)":"");
}

class Incoming : public NimBLECharacteristicCallbacks {
  void onWrite(NimBLECharacteristic *c, ble_gap_conn_desc *connection) override {
    if (!connection || !connection->sec_state.authenticated || !connection->sec_state.encrypted) return;
    auto value = c->getValue();
    if (value.size()==0 || value.size()>=sizeof(Request)) return;
    Request message{};
    memcpy(message.text,value.data(),value.size());
    if (xQueueSend(inbox,&message,0)!=pdTRUE) ++bleDrops;
  }
} incoming;

void stopBLE() {
  result=nullptr;
  if (NimBLEDevice::getInitialized()) NimBLEDevice::deinit(true);
  if (inbox) xQueueReset(inbox);
}

bool beginBLE() {
  // Avoid starting the controller twice if an earlier stop did not complete.
  if (!inbox || NimBLEDevice::getInitialized()) return false;
  xQueueReset(inbox);
  NimBLEDevice::init("SQ6RT Solar");
  NimBLEDevice::setSecurityAuth(true,true,true);
  NimBLEDevice::setSecurityIOCap(BLE_HS_IO_DISPLAY_ONLY);
  NimBLEDevice::setSecurityPasskey(pin);
  auto server = NimBLEDevice::createServer();
  if (!server) return false;
  server->advertiseOnDisconnect(true);
  auto uart = server->createService("6e400001-b5a3-f393-e0a9-e50e24dcca9e");
  if (!uart) return false;
  auto input = uart->createCharacteristic("6e400002-b5a3-f393-e0a9-e50e24dcca9e",
      NIMBLE_PROPERTY::WRITE | NIMBLE_PROPERTY::WRITE_AUTHEN,127);
  if (!input) return false;
  input->setCallbacks(&incoming);
  result = uart->createCharacteristic("6e400003-b5a3-f393-e0a9-e50e24dcca9e",
      NIMBLE_PROPERTY::READ | NIMBLE_PROPERTY::READ_AUTHEN,255);
  if (!result) return false;
  result->setValue("SQ6RT ready");
  if (!uart->start()) return false;
  auto advertising = NimBLEDevice::getAdvertising();
  if (!advertising) return false;
  // Intervals are in units of 625 us. Give the shared Wi-Fi/BLE radio
  // longer idle gaps when both services have been requested.
  advertising->setMinInterval(current==Both?320:160);
  advertising->setMaxInterval(current==Both?480:240);
  advertising->addServiceUUID(uart->getUUID());
  advertising->setScanResponse(true);
  return advertising->start();
}

void localCommand(const char *cmd, char *reply) {
  if(!strncmp(cmd,"window ",7) && cmd[7]>='0' && cmd[7]<='9' && !cmd[8]){
    Preferences prefs;
    uint8_t value=cmd[7]-'0';
    if(ota.active() || !prefs.begin("sq6rt") || prefs.putUChar("window",value)!=1){strcpy(reply,"Blad zapisu");return;}
    wifiPolicy=value;started=millis();strcpy(reply,"Zapisano");return;
  }
  if (!strcmp(cmd,"svc off") || !strcmp(cmd,"svc extend") || !strcmp(cmd,"svc status")) {
    serviceAdmin(cmd,reply); return;
  }
  if (fault) {
    if (!strcmp(cmd,"restart") && !ota.active()) {
      rebootAt=(millis()+1500)|1u;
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
  else strcpy(reply,"Err command");
  if (*line) the_mesh.handleCommand(0,line,reply);
}

// Full MeshCore command line for the signed-in owner. Same rights as a remote
// administrator: a non-zero timestamp keeps the private key and "erase" local.
void consoleCommand(char *cmd, char *reply) {
  if (!strcmp(cmd,"reboot")) strcpy(cmd,"svc restart");
  for (const char *no : {"region load","start ota","clkreboot","svc keys","svc setup","svc pair"})
    if (!strncmp(cmd,no,strlen(no))) {strcpy(reply,"Err: tylko przez LoRa lub USB");return;}
  if (serviceAdmin(cmd,reply)) return;
  if (fault) {strcpy(reply,"Radio fault");return;}
  the_mesh.handleCommand(max(uint32_t(1),uint32_t(rtc_clock.getCurrentTime())),cmd,reply);
}

bool allowed() {
  web.resumeLogin();
  if (!webKey.length() || !web.authenticate("admin",webKey.c_str())) {
    // Only navigation may open a browser prompt. Polls must not cancel it.
    // After a refusal the panel repeats the request once with X-Login: a browser
    // that sends its login only when asked, as phones do, then answers silently.
    if(web.uri()=="/" || web.uri()=="/index.html" || web.uri()=="/backup" || web.staleLogin() || web.header("X-Login")=="1")
      web.challenge();
    else web.send(403,"text/plain","Zaloguj się ponownie");
    return false;
  }
  if (web.method()==HTTP_POST && web.header("X-SQ6RT")!="1") {
    web.send(403); return false;
  }
  panelRequest();
  roofMark(web.uri().c_str());
  web.sendHeader("Cache-Control","no-store");
  return true;
}

static bool scanning;
static uint32_t scanAt;
static void finishScan(){
  WiFi.scanDelete();
  scanning=false;
  if(accessPoint()) WiFi.enableSTA(false);
}
static void wifiList(){
  if(!allowed())return;
  if((!accessPoint() && current!=Wifi) || ota.active() || requested!=current){web.send(409);return;}
  if(web.arg("plain")=="start" && !scanning){
    scanAt=millis();
    scanning=true;
    if(WiFi.scanNetworks(true,false,false,240)!=WIFI_SCAN_RUNNING){
      finishScan();web.send(503);return;
    }
  }
  if(!scanning){web.send(409);return;}
  int n=WiFi.scanComplete();
  if(n==WIFI_SCAN_RUNNING){web.send(200,"text/plain","wait");return;}
  String rows;
  if(n<0 || !rows.reserve(1500)){finishScan();web.send(503);return;}
  for(int i=0;i<n && rows.length()<1400;i++){
    String name=WiFi.SSID(i);
    if(!name.length() || name.indexOf('\n')>=0 || name.indexOf('\r')>=0 || name.indexOf('|')>=0)continue;
    int auth=WiFi.encryptionType(i);
    if(auth!=WIFI_AUTH_WPA_PSK && auth!=WIFI_AUTH_WPA2_PSK && auth!=WIFI_AUTH_WPA_WPA2_PSK &&
       auth!=WIFI_AUTH_WPA3_PSK && auth!=WIFI_AUTH_WPA2_WPA3_PSK)continue;
    rows+=String(WiFi.RSSI(i));rows+='|';rows+=name;rows+='\n';
  }
  finishScan();
  web.send(200,"text/plain; charset=utf-8",rows);
}

void setupRoutes() {
  web.on("/wifi-list",HTTP_POST,wifiList);
  const char *headers[] = {"X-SQ6RT","X-Login"};
  web.collectHeaders(headers,2);
  auto home=[](){
    if (!allowed()) return;
    if (current==Wifi) wakeSTA();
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
  web.on("/boot",HTTP_GET,bootStatus);
  web.on("/data",HTTP_GET,[](){
    if (!allowed()) return;
    String body;
    if (!body.reserve(3200)) {web.send(503);return;}
    char buf[256]{};
    // Supply the panel with the image target even on the LoRa fault path.
    const auto* next=esp_ota_get_next_update_partition(nullptr);
    snprintf(buf,sizeof(buf),"%u,%u",unsigned(CONFIG_IDF_FIRMWARE_CHIP_ID),next?unsigned(next->size):0u);
    web.sendHeader("X-Solar-Target",buf);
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
    // Radio values are already cached in /diag. Do not query the SX1262
    // over SPI in response to every browser refresh (it may be transmitting).
    body += "{}";
    body += "\n";
    // Reading the page must never inject a command into an active CLI session.
    const auto* prefs=the_mesh.getNodePrefs();
    snprintf(buf,sizeof(buf),"> %.6f,%.3f,%u,%u",prefs->freq,prefs->bw,unsigned(prefs->sf),unsigned(prefs->cr));
    body += buf;
    body += "\n\n";
    for (unsigned i=0;i<eventCount;i++) {
      body += history[(nextEvent+31-i)%32];
      body += "\n";
    }
    web.send(200,"text/plain",body);
  });
  web.on("/roles",HTTP_ANY,[](){
    if(web.method()!=HTTP_GET && web.method()!=HTTP_POST){web.send(405);return;}
    if(!allowed())return;
    if(ota.active() || rebootAt || roofPending() || fault){web.send(409);return;}
    String rows;
    int result=the_mesh.webRoles(web.method()==HTTP_GET?String("list"):web.arg("plain"),rows);
    web.send(result,"text/plain",rows);
  });
  web.on("/cmd",HTTP_POST,[](){
    if (!allowed()) return;
    char reply[256]{};
    localCommand(web.arg("plain").c_str(),reply);
    web.send(200,"text/plain",reply);
  });
  web.on("/cli",HTTP_POST,[](){
    if (!allowed()) return;
    if (ota.active() || rebootAt) {web.send(409,"text/plain","Trwa aktualizacja lub restart");return;}
    char line[128],reply[256]{};
    String text=web.arg("plain");
    text.trim();
    if (!text.length() || text.length()>=sizeof(line)) {web.send(400,"text/plain","Polecenie 1-127 znakow");return;}
    strcpy(line,text.c_str());
    consoleCommand(line,reply);
    web.send(200,"text/plain; charset=utf-8",reply[0]?reply:"OK");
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
    if ((!accessPoint() && current!=Wifi) || ota.active() || scanning) {
      web.send(409,"text/plain","Stacja zajeta"); return;
    }
    char reply[128]{};
    bool ok=network(web.arg("plain").c_str(),reply);
    if (ok) {strcpy(reply,"Zapisano. Łączenie z Wi-Fi");netChanged=current==Wifi;requested=Wifi;modeAfterPost=started=millis();}
    web.send(ok?200:400,"text/plain",reply);
  });
  web.on("/ota/start",HTTP_POST,[](){
    if (!allowed()) return;
    if (rebootAt || roofPending() || scanning) {
      web.send(409,"text/plain","Poczekaj na koniec rozruchu lub skanowania");return;
    }
    const String hash=web.arg("plain");
    if (hash.length()!=64 || strspn(hash.c_str(),"0123456789abcdef")!=64) {
      web.send(400,"text/plain","Błędna suma SHA-256");return;
    }
    if (ota.active() && ota.expected!=hash) {
      web.send(409,"text/plain","Inny obraz OTA w toku. Odczekaj 5 min.");return;
    }
    const long length=web.arg("len").toInt();
    auto slot=esp_ota_get_next_update_partition(nullptr);
    if (!slot || slot==esp_ota_get_running_partition() || length<288 ||
        size_t(length)>slot->size || (ota.total && size_t(length)!=ota.total)) {
      web.send(400,"text/plain","Błędny rozmiar lub partycja");return;
    }
    if (!ota.active()) {
      ota.clear();
      ota.expected=hash;
      if (!ota.active()){web.send(503);return;}
      ota.session=esp_random()|1u;
    }
    ota.total=length;ota.slot=slot;
    started=ota.last=millis();
    web.send(200,"text/plain",String(ota.session)+"|"+String(ota.offset));
  });
  web.on("/ota",HTTP_POST,[](){
    if (!allowed()) return;
    if (!ota.active() || rebootAt) {web.send(409,"text/plain","Sesja OTA wygasła");return;}
    if (!ota.total || web.arg("sid")!=String(ota.session)) {
      web.send(409,"text/plain","Sesja wygasła");return;
    }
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
      ota.clear();
      web.send(200,"text/plain","OK|"+String(restartDelay));
      rebootAt=(millis()+restartDelay)|1u;
      return;
    }
    web.send(200,"text/plain",String(ota.offset));
  });
}
}

void appendServiceCounters(char* buf,size_t len) { serviceCounters(buf,len); }

void resumeAfterUpdate() {
  bootNonce=esp_random()|1u;
  Preferences store;
  uint8_t mode=0;
  if(store.begin("sq6rt")){
    if(store.isKey("otaMode"))mode=store.getUChar("otaMode",0);
    wifiPolicy=store.getUChar("window",3);
    if(wifiPolicy>9)wifiPolicy=3;
  }
  store.end();
  resumeSet=mode==1 || mode==2;
  afterOta=mode==1 || (!mode && roofPending());
  viaWifi=mode==1;
  if (afterOta) wakeSTA();
  // Every start opens a short session, so cutting the power always gives a way
  // in. Skip it when a weak battery caused the restart.
  bootWindow=!resumeSet && !roofPending() && wifiPolicy<5;
  if (bootWindow && esp_reset_reason()==ESP_RST_BROWNOUT) {bootWindow=false;return;}
  // Do not touch WiFi hardware until serviceLoop, after MeshCore setup.
  requested=mode==2?AP:Wifi;
  started=faultAt=millis();
  // Keep the marker until verification only when rollback is possible.
  if (!roofPending()) finishResume();
}
// The confirmed image must be reachable the way it was installed.
bool wifiProven() {return !viaWifi || (webIP && current==Wifi);}
void finishResume() {
  if (resumeSet && !rebootAt) {removeResume();resumeSet=false;}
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
    if(ota.active()){strcpy(reply,"OTA busy");return true;}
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
    autoAP=userOff=bootWindow=false;
    requested=setup ? (fault ? Rescue : AP) : Bluetooth;
    faultAt=started=millis();
  }
  if (pair) snprintf(reply,150,"SQ6RT Solar BLE PIN %06u / 15 min",pin);
  else if (setup) snprintf(reply,150,"SQ6RT-Solar %s / http://192.168.4.1 / admin %s",apKey.c_str(),changedWeb?"[custom]":webKey.c_str());
  else snprintf(reply,150,"admin %s | AP %s | PIN %06u",changedWeb?"[custom]":webKey.c_str(),apKey.c_str(),pin);
  return true;
}

bool serviceAdmin(const char *cmd,char *reply) {
  if (strncmp(cmd,"svc ",4)) return false;
  cmd += 4;
  if (!strcmp(cmd,"rf")) {snprintf(reply,150,"6.6-rc23 %s",radioInfo());return true;}
  if (!strncmp(cmd,"txmax",5) && (!cmd[5] || cmd[5]==' ')) {roofTxMax(cmd[5]?cmd+6:"",reply);return true;}
  if (!strncmp(cmd,"txauto",6) && (!cmd[6] || cmd[6]==' ')) {roofTxAuto(cmd[6]?cmd+7:"",reply);return true;}
  if (!strcmp(cmd,"link")) {linkReport(reply);return true;}
  if (!strcmp(cmd,"power")) {roofPower(reply);return true;}
  if (!strcmp(cmd,"report")) {roofReport(reply);return true;}
  if (!strcmp(cmd,"status")) {
    status(reply);
    return true;
  }
  if (!strncmp(cmd,"ota ",4) && strlen(cmd+4)==64 && roofPending()) {
    strcpy(reply,"OTA pending verification");return true;
  }
  if (!rebootAt && webIP && !strncmp(cmd,"ota ",4) && strlen(cmd+4)==64 &&
      strspn(cmd+4,"0123456789abcdef")==64 && (station() || accessPoint())) {
    if (ota.active() && ota.expected==cmd+4) {ota.last=millis();strcpy(reply,"OK OTA armed");return true;}
    if (ota.active()) {strcpy(reply,"OTA busy");return true;}
    ota.clear();
    ota.expected = cmd+4;
    ota.session=esp_random()|1u;
    started = ota.last = millis();
    strcpy(reply,"OK OTA armed");
    return true;
  }
  if (rebootAt) {strcpy(reply,"Restart pending");return true;}
  // Same restricted Wi-Fi command also works during a stalled upload.
  // Never switch modes or discard the flash handle during a live transfer.
  if (!strcmp(cmd,"wifi") && ota.active() && current==Wifi) {
    wakeSTA();
    if (millis()-ota.last>=45000u && millis()-lastHttp>=45000u && !cooling)
      stalledRetry=false;
    strcpy(reply,"OK OTA WiFi");return true;
  }
  if (!strcmp(cmd,"ota abort")) {ota.clear();strcpy(reply,"OK OTA aborted");return true;}
  if (ota.active()) {strcpy(reply,"OTA busy");return true;}
  if (!strcmp(cmd,"restart")) {
    rebootAt=(millis()+1500)|1u;
    strcpy(reply,"Restart");
    return true;
  }
  if (!strcmp(cmd,"rollback")) {
    const auto *slot=esp_ota_get_next_update_partition(nullptr);
    // esp_ota_set_boot_partition verifies the whole image first.
    if (roofPending() || !slot || slot==esp_ota_get_running_partition() ||
        esp_ota_set_boot_partition(slot)!=ESP_OK) strcpy(reply,"Err: no valid previous image");
    else {saveResume();rebootAt=(millis()+1500)|1u;strcpy(reply,"OK previous image, restart");}
    return true;
  }
  userOff=!strcmp(cmd,"off");
  bootWindow=false;
  if (!strcmp(cmd,"wifi")) {
    wakeSTA();
    // A command may arrive just after the panel lost contact. Arm the
    // delayed recovery now. A valid HTTP request cancels it immediately.
    if (staleWifi() || (panelSeen && current==Wifi && webIP && !cooling)) retryWifi=true;
    requested=Wifi;
  }
  else if (!strcmp(cmd,"ap")) {autoAP=false;requested=AP;}
  else if (!strcmp(cmd,"ble")) requested=Bluetooth;
  else if (!strcmp(cmd,"both")) requested=Both;
  else if (!strcmp(cmd,"off")) requested=Off;
  else if (strcmp(cmd,"extend") || current==Off) {
    strcpy(reply,"Err: wifi/ap/ble/both/off/status/extend");
    return true;
  }
  faultAt=started=millis();
  if(requested==Wifi && retryWifi && staleWifi())strcpy(reply,"OK reconnect");
  else if(requested==Off)strcpy(reply,"OK off");
  else if(serviceWindow(requested))snprintf(reply,150,"OK %u min",unsigned(serviceWindow(requested)/60000));
  else strcpy(reply,"OK always");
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
  faultAt=faultedAt=started=millis();
  if (requested!=AP && requested!=Rescue) requested=Wifi;
  finishResume();
}

bool serviceFailed() { return fault!=nullptr; }

void serviceLoop() {
  static uint32_t modeChanged, checkedIP, bindFailed;
  static unsigned wifiFailures;
  static bool wasOnline;
  if (fault && !rebootAt) {
    // LoRa is down, Wi-Fi is the only way in: never close it. Repeat the whole
    // start every 30 min unless somebody is working with the panel.
    if (requested==Off) requested=Wifi;
    if (!ota.active() && millis()-faultedAt>=faultRestartMs &&
        (!panelSeen || millis()-lastHttp>=300000u)) rebootAt=(millis()+1500)|1u;
  }
  // "Always on" also means after a driver failure.
  if (wifiPolicy==9 && !userOff && !fault && requested==Off && current==Off) {
    if (!offAt) offAt=millis()|1u;
    else if (millis()-offAt>=600000u) {offAt=0;started=millis();requested=Wifi;}
  } else offAt=0;
  if (!serviceActive()) return;
  if (rebootAt) {
    if (int32_t(millis()-rebootAt)>=0) ESP.restart();
    return;
  }
  if (ota.active() && millis()-ota.last>otaIdleMs) {Serial.println("OTA idle timeout");ota.clear();}
  if (!ota.active() && sessionLimit(current) && millis()-started>=sessionLimit(current) && !panelBusy()) requested=Off;
  if (ota.active() && current!=requested) requested=current;
  if (cooling && millis()-recoveredAt>=60000u) cooling=false;
  // Only an automatic fallback after loss of a configured router is temporary.
  // Do not interrupt setup, a recent authenticated client or an upload.
  if (autoAP && requested!=AP) autoAP=false;
  if (autoAP && current==AP && !ota.active() && !scanning &&
      millis()-fallbackAt>=120000u && millis()-lastHttp>=120000u) {
    requested=Wifi;autoAP=false;wakeSTA();
  }
  // If both OTA and all panel requests have gone silent, try re-association
  // again after 60s if the first request was accepted without a new IP.
  // A positive WiFi.reconnect() only means the driver started the attempt.
  // Keep the flash handle, hash, session and offset intact.
  if (!ota.active()) stalledRetry=false;
  if (ota.active() && !cooling && current==Wifi &&
      requested==Wifi && !scanning && millis()-ota.last>=45000u &&
      millis()-lastHttp>=45000u && (!stalledRetry || (!webIP && !WiFi.isConnected()))) {
    stalledRetry=cooling=true;
    recoveredAt=millis();
    ++recoveries;
    stopWeb();
    wakeSTA();
    if (!WiFi.reconnect()) stalledRetry=false;
    return;
  }
  // An association can look healthy while the router no longer forwards it.
  if (current==Wifi && webIP && millis()-linkAt>=idleRejoinMs && millis()-lastHttp>=idleRejoinMs && staleWifi()) {
    linkAt=millis();
    retryWifi=true;
  }
  if (requested!=Wifi || ota.active()) afterOta=retryWifi=netChanged=false;
  const bool recover=!scanning && ((netChanged && current==Wifi) || ((afterOta || retryWifi) && staleWifi()));
  bool changed=current!=requested || recover;
  if(scanning && (changed || millis()-scanAt>12000) && WiFi.scanComplete()!=WIFI_SCAN_RUNNING)finishScan();
  if (changed) {
    if (millis()-modeChanged<750u || (modeAfterPost && millis()-modeAfterPost<1000u)) {delay(1);return;}
    // Stop only Wi-Fi. Leave requested=Wifi so the normal startup runs
    // on a later pass, including NVS reload, DHCP, HTTP and mDNS setup.
    Mode next=recover ? Off : requested;
    if (netChanged && !netSlot) goodNet[0]=false;   // new data typed in: fail fast
    if (!recover && next==Off) tunedOnce=false;
    if (current==Off && !cooling) lastOnline=millis();   // Wi-Fi was off on purpose
    const bool wantSTA=next==Wifi || next==Both;
    const bool wantAP=next==AP || next==Rescue;
    const bool wantBLE=next==Bluetooth || next==Both;
    Network config{};
    if (next!=Off && !credentials()) {requested=Off;return;}
    if (wantSTA) {
      Preferences prefs;
      const bool open=prefs.begin("sq6rt",true);
      Network spare{};
      netSpare=open && prefs.getBytes("network2",&spare,sizeof(spare))==sizeof(spare) && spare.ssid[0];
      if (!netSpare) netSlot=0;
      if (netSlot) config=spare;
      else if (!open ||
          prefs.getBytes("network",&config,sizeof(config))!=sizeof(config) || !config.ssid[0]) {
        Serial.println("Configure network first");
        requested=fault ? Rescue : AP;
        return;
      }
      config.ssid[32]=0;config.password[63]=0;
    }
    stopWeb();
    roofOnline(false);
    wasOnline=false;
    bindFailed=0;
    if (!wantBLE && NimBLEDevice::getInitialized()) stopBLE();
    WiFi.persistent(false);
    bool ok=true;
    if (wantSTA) {
      // Switch interfaces directly, never deinitialise and reinitialise WiFi together.
      ok=WiFi.mode(WIFI_STA);
      if(ok) {
        WiFi.setSleep(true);
        WiFi.setAutoReconnect(true);
        // The default stops at the first transmitter with this name. With a
        // second router or repeater in the house that was often the far one.
        WiFi.setScanMethod(WIFI_ALL_CHANNEL_SCAN);
        WiFi.setSortMethod(WIFI_CONNECT_AP_BY_SIGNAL);
        wifiLevel=wifiBest;levelAt=millis();wifiPower();
        if(!station() || !WiFi.isConnected()) WiFi.begin(config.ssid,config.password);
      }
    } else if (wantAP) {
      ok=WiFi.mode(WIFI_AP);
      if(ok) {WiFi.setSleep(false);wifiLevel=wifiBest;ok=WiFi.softAP("SQ6RT-Solar",apKey.c_str());wifiPower();}
    } else if (WiFi.getMode()!=WIFI_OFF) {
      ok=WiFi.mode(WIFI_OFF);
    }
    faultAt=modeChanged=millis();
    if (recover && ok) {
      afterOta=retryWifi=netChanged=false;
      recoveredAt=millis();
      cooling=true;
      ++recoveries;
    }
    if (!ok) {
      Serial.println("WiFi mode failed; keeping MeshCore running");
      if (++wifiFailures>=3) {
        requested=Off;
        if (next==Off) {current=Off; Serial.println("Check WiFi shutdown");}
        else if (current==Off && WiFi.getMode()!=WIFI_OFF) {
          // A failed softAP() can leave an active interface despite Off state.
          WiFi.mode(WIFI_OFF);
        }
      } else if (wantSTA) requested=fault ? Rescue : AP;
      return;
    }
    wifiFailures=0;
    current=next;
    awakeSTA=false;
    if (wantBLE && !result) {
      if(!inbox) inbox=xQueueCreate(3,sizeof(Request));
      if (!beginBLE()) {
        ++bleFailures;
        stopBLE();
        Serial.println("BLE unavailable");
        // Preserve the STA session if BLE registration/advertising failed.
        current=requested=wantSTA?Wifi:Off;
        if (wantSTA) WiFi.setSleep(true);
      }
    }
  }
  if (awakeWindow && millis()-awakeSince>=90000u) awakeWindow=false;
  if (current==Wifi) {
    const bool awake=awakeWindow || ota.active();
    if (awake!=awakeSTA) {
      WiFi.setSleep(!awake);
      awakeSTA=awake;
    }
  }
  // The TCP server and message queue still run every pass. Query the
  // network driver at most four times a second outside mode transitions.
  if (changed || millis()-checkedIP>=250) {
    checkedIP=millis();
    uint32_t ip=0;
    if (station() && WiFi.isConnected()) ip=uint32_t(WiFi.localIP());
    const bool online=ip!=0;
    if (wasOnline && !online) ++wifiLosses;
    wasOnline=online;
    if (current!=Off && current!=Bluetooth) {
      if (online) levelAt=millis();
      else if (station() && millis()-levelAt>=wifiLevelMs) {
        levelAt=millis();wifiLevel=(wifiLevel+1)%3;
        // The core does not reconnect after some causes (34 lost ACKs, 202
        // refused login on a weak link). Uploads have their own retry below.
        if (!ota.active() && !scanning) WiFi.reconnect();
      }
      if (current==Wifi) linkCare(online);
      wifiPower();
    }
    if (online || userOff || !(station() || autoAP) || (panelSeen && millis()-lastHttp<300000u)) lastOnline=millis();
    else if (wifiPolicy==9 && goodNet[0] && !fault && !ota.active() && millis()-lastOnline>=wifiLostMs) {
      // Once per start only: after it goodNet is clear until Wi-Fi works again.
      roofNote("WIFI RESTART nothing for 60 min");
      rebootAt=(millis()+4000)|1u;
    }
    if (online) faultAt=millis();
    else if (current==Wifi && !ota.active() && !netSlot && netSpare && millis()-faultAt>=wifiGrace()) {
      // Chosen network is absent or refuses the password: try the previous one.
      netSlot=1;netChanged=true;faultAt=millis();
    }
    else if (station() && !ota.active() && millis()-faultAt>=wifiGrace()) {
      netSlot=0;roofNote("WIFI AP own access point for 2 min");
      autoAP=!fault && current==Wifi;
      fallbackAt=millis();
      requested=fault ? Rescue : AP;
    }
    if (accessPoint()) ip=uint32_t(WiFi.softAPIP());
    roofOnline(online);
    if (ip!=webIP && (!bindFailed || millis()-bindFailed>=2000)) {
      stopWeb();
      if (ip) {
        if (!webReady) {setupRoutes();roofWeb();webReady=true;}
        web.begin();
        if (!web.listening()) {
          web.shutdown();
          ++bindRetries;
          bindFailed=millis();
          Serial.println("HTTP bind failed; retry in 2s");
        } else {
          bindFailed=0;
          webIP=ip;
          linkAt=millis();
          tuneDue=current==Wifi && !tunedOnce;tuning=false;
          if (station()) goodNet[netSlot]=true;
          announceDue=true;
          panelSeen=false;
          lastHttp=millis();
          Serial.printf("WWW ready: http://%s/\n",IPAddress(ip).toString().c_str());
        }
      }
    }
  }
  if (webIP) {
    if (current==Wifi && (announceDue || millis()-announcedAt>=(awakeSTA?15000u:120000u))) {
      announceDue=false;
      announcedAt=millis();
      tcpip_try_callback(announceAddress,reinterpret_cast<void*>(uintptr_t(webIP)));
    }
    roofMark("http");
    web.handleClient();
    roofMark("wifi");
    solar.poll(webIP);  // Keep solar.local resolvable throughout OTA.
  }
  Request message;
  if (result && xQueueReceive(inbox,&message,0)) {
    char reply[256]{};
    char *cmd=message.text;
    size_t n=strlen(cmd);
    while (n && (cmd[n-1]=='\r' || cmd[n-1]=='\n')) cmd[--n]=0;
    if (!strncmp(cmd,"net ",4)) {
      if (ota.active()) strcpy(reply,"OTA busy");
      else network(cmd+4,reply);
    } else {
      while (*cmd==' ' || *cmd=='\t') ++cmd;
      n=strlen(cmd);
      while (n && (cmd[n-1]==' ' || cmd[n-1]=='\t')) cmd[--n]=0;
      if (!serviceAdmin(cmd,reply)) localCommand(cmd,reply);
    }
    result->setValue(reply);
  }
  delay(1);
}

WebServer &roofServer(){return web;}
bool roofAuth(){return allowed();}

bool roofUploading(){return ota.active() || rebootAt;}
