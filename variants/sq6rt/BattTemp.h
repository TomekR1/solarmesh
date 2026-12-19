#pragma once
#include <stdint.h>
// Battery temperature: one DS18B20 on a 1-Wire line, also parasite powered
// (sensor GND and VDD both to GND, 4.7 kOhm from DQ to 3.3 V). There is only
// one sensor on the line, so Skip ROM. The bus offers reset() -> presence,
// write(byte,power) and read(). write(0x44,1) leaves the line driven high:
// the strong pull-up a parasite powered sensor needs for its 750 ms
// conversion. A sensor on its own 3.3 V supply does not mind it.
namespace batt {
enum State {OK=0,OFF=1,ABSENT=2,BADCRC=3,NOCONV=4,WAIT=5};
inline uint8_t crc8(const uint8_t *p,int n) {
  uint8_t c=0;
  while (n--) {
    uint8_t b=*p++;
    for (int i=0;i<8;i++) {const bool mix=(c^b)&1;c>>=1;if (mix) c^=0x8c;b>>=1;}
  }
  return c;
}
// Starts a conversion. False: nothing answered the reset.
template<class Bus> bool start(Bus &bus) {
  if (!bus.reset()) return false;
  bus.write(0xcc,0);bus.write(0x44,1);
  return true;
}
// Reads the result at least 750 ms after start(). Hundredths of a degree.
template<class Bus> int finish(Bus &bus,int &centi) {
  if (!bus.reset()) return ABSENT;
  bus.write(0xcc,0);bus.write(0xbe,0);
  uint8_t s[9];
  bool ones=true,zeros=true;
  for (int i=0;i<9;i++) {s[i]=bus.read();ones=ones && s[i]==0xff;zeros=zeros && !s[i];}
  // A line held low reads as zeros, and nine zeros pass the CRC.
  if (ones || zeros || crc8(s,8)!=s[8]) return BADCRC;
  const int raw=int16_t(uint16_t(s[1])<<8|s[0]);
  // 85.0 C is the power-on value: the conversion did not run, usually a
  // parasite powered sensor that got no strong pull-up.
  if (raw==0x0550) return NOCONV;
  centi=(raw*100+(raw<0?-8:8))/16;
  return OK;
}
}
