#pragma once
void serviceLoop();
bool serviceActive();
bool serviceUSB(const char *cmd, char *reply);
bool serviceAdmin(const char *cmd, char *reply);
void serviceEvent(const char *kind, int bytes, float rssi, float snr);
bool serviceAccess(const char *cmd, char *reply);
void serviceFault(const char *reason);
bool serviceFailed();
void checkRadioHealth();
#include <stdint.h>
void roofBoot();
void roofTick();
void roofReady();
void roofNeighbour(const uint8_t*,const char*,int,float);
void roofSent(bool);
void restoreIfPending();
void roofFault(const char*);
void roofRx(float,float);
void roofWeb();
void roofOnline(bool);
void roofReport(char *reply);
uint16_t roofBattery();
bool roofUploading();

void roofPower(char *reply);
