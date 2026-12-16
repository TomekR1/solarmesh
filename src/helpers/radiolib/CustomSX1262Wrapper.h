#pragma once

#include "CustomSX1262.h"
#include "RadioLibWrappers.h"
#include "SX126xReset.h"

#ifndef USE_SX1262
#define USE_SX1262
#endif

#ifdef SQ6RT_SERVICE
int8_t roofTxLimit(int8_t dbm);   // every path to the transmitter goes through the limit
#endif

class CustomSX1262Wrapper : public RadioLibWrapper {
public:
  CustomSX1262Wrapper(CustomSX1262& radio, mesh::MainBoard& board) : RadioLibWrapper(radio, board) { }

#ifdef SQ6RT_SERVICE
  bool applyDrive(int8_t dbm) {
    if (!isInRecvMode() || isReceivingPacket() || digitalRead(P_LORA_DIO_1)) return false;
    idle();
    return static_cast<CustomSX1262*>(_radio)->setOutputPower(roofTxLimit(dbm))==RADIOLIB_ERR_NONE;
  }
#endif
  // Report the first failed setting instead of confirming RX on a partial profile.
  int16_t configureProfile(float freq, float bw, uint8_t sf, uint8_t cr) {
    auto* chip=static_cast<CustomSX1262*>(_radio);
    int16_t rc=chip->setFrequency(freq);
    if (!rc) rc=chip->setSpreadingFactor(sf);
    if (!rc) rc=chip->setBandwidth(bw);
    if (!rc) rc=chip->setCodingRate(cr);
    if (!rc) rc=chip->setPreambleLength(preambleLengthForSF(sf));
    if (rc) return rc;
    _preamble_sf=sf;
    PacketMillis pm=calcMaxPacketMillis(sf,bw,cr,preambleLengthForSF(sf));
    chip->setPreambleMillis(pm.preambleMillis);
    chip->setMaxPayloadMillis(pm.payloadMillis);
    return 0;
  }
  void setParams(float freq, float bw, uint8_t sf, uint8_t cr) override {
    configureProfile(freq,bw,sf,cr);
  }
#ifdef SQ6RT_SERVICE
  int16_t configureBoot(float freq,float bw,uint8_t sf,uint8_t cr,int8_t power,bool boosted) {
    auto* chip=static_cast<CustomSX1262*>(_radio);
    int16_t rc=configureProfile(freq,bw,sf,cr);
    if (!rc) rc=chip->setOutputPower(roofTxLimit(power));
    if (!rc) rc=chip->setRxBoostedGainMode(boosted);
    return rc;
  }
#endif

  bool lastRxHadCRC() override {
    bool crc = true;
    static_cast<CustomSX1262*>(_radio)->getLoRaRxHeaderInfo(NULL, &crc);
    return crc;
  }
  bool isReceivingPacket() override { 
    return static_cast<CustomSX1262*>(_radio)->isReceiving();
  }
  float getCurrentRSSI() override {
    return static_cast<CustomSX1262*>(_radio)->getRSSI(false);
  }
  float getLastRSSI() const override { return static_cast<CustomSX1262*>(_radio)->getRSSI(); }
  float getLastSNR() const override { return static_cast<CustomSX1262*>(_radio)->getSNR(); }

  float packetScore(float snr, int packet_len) override {
    int sf = static_cast<CustomSX1262*>(_radio)->spreadingFactor;
    return packetScoreInt(snr, sf, packet_len);
  }
  uint8_t getSpreadingFactor() const override { return static_cast<CustomSX1262*>(_radio)->spreadingFactor; }
  virtual void powerOff() override {
    static_cast<CustomSX1262*>(_radio)->sleep(false);
  }

  bool supportsRxBoostedGain() const override { return true; }
  bool setRxBoostedGainMode(bool en) override {
    return static_cast<CustomSX1262*>(_radio)->setRxBoostedGainMode(en) == RADIOLIB_ERR_NONE;
  }
  bool getRxBoostedGainMode() const override {
    return static_cast<CustomSX1262*>(_radio)->getRxBoostedGainMode();
  }

  void doResetAGC() override { sx126xResetAGC(static_cast<SX126x*>(_radio), getRxBoostedGainMode()); }
};
