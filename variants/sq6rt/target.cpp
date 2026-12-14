#include <Arduino.h>
#include "target.h"
SolarC3 board;
static SPIClass spi(FSPI);
RADIO_CLASS radio = new Module(P_LORA_NSS, P_LORA_DIO_1, P_LORA_RESET, P_LORA_BUSY, spi, SPISettings(2000000, MSBFIRST, SPI_MODE0));
WRAPPER_CLASS radio_driver(radio, board);
ESP32RTCClock rtc_clock;
SensorManager sensors;
bool radio_init() {
  rtc_clock.begin();
  pinMode(E22P_EN,OUTPUT);
  digitalWrite(E22P_EN, LOW);
  bool ok = radio.std_init(&spi);
  if (ok) ok = radio.setDio2AsRfSwitch(true) == RADIOLIB_ERR_NONE;
  // EN gates the entire RF front end. DIO2 switches RX/TX by the 8-7 bridge.
  if (ok) {
    digitalWrite(E22P_EN, HIGH);
    Serial.println("E22P OK | DIO2 -> T/R | TCXO 1.8V");
  } else {
    Serial.println("E22P INIT FAILED | RF disabled");
  }
  return ok;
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
