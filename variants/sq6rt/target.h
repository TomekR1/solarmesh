#pragma once
#include <RadioLib.h>
#include "Manage.h"
#include <helpers/ESP32Board.h>
#include <helpers/radiolib/CustomSX1262Wrapper.h>
#include <helpers/SensorManager.h>
#ifndef SQ6RT_BOARD_NAME
#define SQ6RT_BOARD_NAME "C3 SuperMini E22P"
#endif
#ifndef SQ6RT_BOARD_TAG
#define SQ6RT_BOARD_TAG "SQ6RT-C3-E22P"
#endif
class SolarC3 : public ESP32Board {
public:
  uint16_t getBattMilliVolts() override {return roofBattery();}
  void onBeforeTransmit() override {roofTx(true);}
  void onAfterTransmit() override {roofTx(false);}
  const char* getManufacturerName() const override { return SQ6RT_BOARD_NAME; }
};
extern SolarC3 board;
extern WRAPPER_CLASS radio_driver;
extern ESP32RTCClock rtc_clock;
extern SensorManager sensors;
bool radio_init();
mesh::LocalIdentity radio_new_identity();
