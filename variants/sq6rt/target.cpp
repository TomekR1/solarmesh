#include <Arduino.h>
#include "target.h"
SolarC3 board;
static SPIClass spi(FSPI);
RADIO_CLASS radio = new Module(P_LORA_NSS, P_LORA_DIO_1, P_LORA_RESET, P_LORA_BUSY, spi, SPISettings(2000000, MSBFIRST, SPI_MODE0));
WRAPPER_CLASS radio_driver(radio, board);
ESP32RTCClock rtc_clock;
SensorManager sensors;
uint32_t sq6rtTcxoUs = 5000;
uint16_t sq6rtErrors;
static bool tracing;
static uint8_t prevCmd, failPrev, failCmd, failStatus;
static char initInfo[100] = "not started";
const char* radioInfo() { return initInfo; }

// Status returned during opcode N can describe opcode N-1. Retain both.
void sq6rtTrace(uint8_t cmd,uint8_t status,int16_t error) {
  if (!tracing) return;
  if (error) { failPrev=prevCmd; failCmd=cmd; failStatus=status; }
  prevCmd=cmd;
}

bool sq6rtBegin(CustomSX1262& rf,float tcxo,uint8_t cr,bool ldo) {
  const uint32_t waits[]={5000,15000,30000,0};
  for (unsigned i=0;i<4;i++) {
    if (i) delay(100*i);
    sq6rtTcxoUs=waits[i];
    prevCmd=failPrev=failCmd=failStatus=0;
    sq6rtErrors=0;
    tracing=true;
    const char* stage="begin";
    int16_t rc=rf.begin(LORA_FREQ,LORA_BW,LORA_SF,cr,RADIOLIB_SX126X_SYNC_WORD_PRIVATE,
                        LORA_TX_POWER,16,waits[i]?tcxo:0.0f,ldo);
    if (!rc) {stage="CRC"; rc=rf.setCRC(1);}
    if (!rc) {stage="current"; rc=rf.setCurrentLimit(SX126X_CURRENT_LIMIT);}
    if (!rc) {stage="DIO2"; rc=rf.setDio2AsRfSwitch(true);}
    if (!rc) {stage="gain"; rc=rf.setRxBoostedGainMode(SX126X_RX_BOOSTED_GAIN);}
    tracing=false;
    snprintf(initInfo,sizeof(initInfo),"#%u %s %d clk=%s/%ums SPI=%02X>%02X st=%02X err=%04X BUSY=%d",
      i+1,rc?stage:"OK",rc,waits[i]?"1.8V":"XTAL",unsigned(waits[i]/1000),
      failPrev,failCmd,failStatus,sq6rtErrors,digitalRead(P_LORA_BUSY));
    Serial.printf("RF %s\n",initInfo);
    if (!rc) return true;
    // Keep MeshCore's original XTAL fallback only after full TCXO retries.
    if (i==2 && (strcmp(stage,"begin") || (rc!=RADIOLIB_ERR_SPI_CMD_FAILED && rc!=RADIOLIB_ERR_SPI_CMD_INVALID))) break;
  }
  return false;
}

bool radio_init() {
  rtc_clock.begin();
  pinMode(E22P_EN,OUTPUT);
  digitalWrite(E22P_EN, LOW);
  pinMode(P_LORA_NSS,OUTPUT);
  digitalWrite(P_LORA_NSS,HIGH);
  Serial.println("SolarMesh 6.6-rc23 | " SQ6RT_BOARD_TAG);
  if (!radio.std_init(&spi)) {
    Serial.println("E22P INIT FAILED | RF disabled");
    return false;
  }
  digitalWrite(E22P_EN,HIGH);
  Serial.println(sq6rtTcxoUs ? "E22P OK | DIO2 -> T/R | TCXO 1.8V" : "E22P OK | DIO2 -> T/R | XTAL fallback");
  return true;
}
mesh::LocalIdentity radio_new_identity() {
  RadioNoiseListener rng(radio);
  return mesh::LocalIdentity(&rng);
}

#include "Manage.h"
void checkRadioHealth() {
  static uint32_t last;
  static unsigned bad, busy;
  if (millis()-last<2000) return;
  last=millis();
  if (digitalRead(P_LORA_BUSY)) {
    if (++busy>=3) serviceFault("BUSY");
    return;
  }
  busy=0;
  if (!radio_driver.isInRecvMode() || digitalRead(P_LORA_DIO_1)) {
    bad=0;
    return;
  }
  if ((radio.getStatus() & 0x70)==RADIOLIB_SX126X_STATUS_MODE_RX) bad=0;
  else if (++bad>=3) serviceFault("RX/SPI");
}
