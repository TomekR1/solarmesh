#pragma once
#include <stdint.h>
void serviceLoop();
bool serviceActive();
bool serviceUSB(const char *cmd, char *reply);
bool serviceAdmin(const char *cmd, char *reply);
void roofMark(const char *place);
void roofNote(const char *text);   // one line in the flight log
bool roofQuiet();
int8_t roofTxLimit(int8_t dbm);
void roofTx(bool on);
void roofTxAuto(const char *value,char *reply);
void roofTxMax(const char *value,char *reply);
void serviceEvent(const char *kind, int bytes, float rssi, float snr);
bool serviceAccess(const char *cmd, char *reply);
void serviceFault(const char *reason);
bool serviceFailed();
void checkRadioHealth();
const char* radioInfo();
#include <stdint.h>
#include <stddef.h>
void roofBoot();
void roofTick();
void roofReady();
void roofNeighbour(const uint8_t*,const char*,int,float,int32_t,int32_t);
void roofSent(bool);
void restoreIfPending();
bool roofRepair();
void roofRestore();
bool wifiProven();
void roofFault(const char*);
void roofRx(float,float);
void roofWeb();
void roofOnline(bool);
void roofReport(char *reply);
uint16_t roofBattery();
bool roofUploading();

void roofPower(char *reply);

bool roofPending();
bool meterBusy();
void resumeAfterUpdate();
void finishResume();
bool radioChecked();
void appendServiceCounters(char* buf,size_t len);

void stationSeen(const uint8_t*,const char*,uint32_t,int32_t,int32_t,uint8_t,uint8_t);
