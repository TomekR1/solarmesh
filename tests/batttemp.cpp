#include "BattTemp.h"
#include <cassert>
#include <cstdio>
#include <vector>
// DS18B20 seen from the bus. A parasite powered one converts only while the
// line is driven high after Convert T; before its first conversion it holds 85 C.
struct Sensor {
  bool present=true,parasite=true,converted=false,noisy=false,stuckLow=false,dropPower=false,mute=false;
  int raw=0x0191;
  std::vector<uint8_t> out,log;
  bool reset() {out.clear();log.push_back(0);return present || stuckLow;}
  void write(uint8_t v,uint8_t power) {
    if (dropPower) power=0;
    log.push_back(v);if (v==0x44) log.push_back(power?1:2);
    if (!present) return;
    if (v==0x44 && (power || !parasite)) converted=true;
    if (v==0xbe && !mute) {
      const int t=converted ? raw : 0x0550;
      uint8_t s[9]={uint8_t(t),uint8_t(t>>8),0x4b,0x46,0x7f,0xff,0x0c,0x10,0};
      s[8]=batt::crc8(s,8);
      if (noisy) s[3]^=4;
      out.assign(s,s+9);
    }
  }
  uint8_t read() {
    if (stuckLow) return 0;
    if (!present || out.empty()) return 0xff;
    const uint8_t b=out.front();out.erase(out.begin());return b;
  }
};
static int measure(Sensor &s,int &centi) {return batt::start(s) ? batt::finish(s,centi) : batt::ABSENT;}
int main() {
  // CRC of the example ROM code in the Maxim application note 27.
  const uint8_t rom[7]={0x02,0x1c,0xb8,0x01,0x00,0x00,0x00};
  assert(batt::crc8(rom,7)==0xa2);
  int c=-1;
  Sensor a;assert(measure(a,c)==batt::OK && c==2506);
  // Exact command order: reset, Skip ROM, Convert T with the line held high, reset, Skip ROM, Read Scratchpad.
  const std::vector<uint8_t> want={0,0xcc,0x44,1,0,0xcc,0xbe};
  assert(a.log==want);
  for (const auto &p:std::vector<std::pair<int,int>>{{0xff5e,-1013},{0x07d0,12500},{0xfc90,-5500},{0x0008,50},{0xfff8,-50},{0,0}}) {
    Sensor s;s.raw=p.first;assert(measure(s,c)==batt::OK && c==p.second);
  }
  Sensor gone;gone.present=false;c=7;assert(measure(gone,c)==batt::ABSENT && c==7);
  assert(batt::finish(gone,c)==batt::ABSENT);
  Sensor weak;weak.dropPower=true;assert(measure(weak,c)==batt::NOCONV);
  Sensor powered;powered.parasite=false;powered.dropPower=true;assert(measure(powered,c)==batt::OK && c==2506);
  Sensor noise;noise.noisy=true;assert(measure(noise,c)==batt::BADCRC);
  Sensor low;low.present=false;low.stuckLow=true;assert(measure(low,c)==batt::BADCRC);
  Sensor dead;dead.mute=true;assert(measure(dead,c)==batt::BADCRC);
  puts("PASS: DS18B20 command order, strong pull-up, temperatures -55..125 C, missing sensor, 85 C power-on value, CRC, line stuck low, silent sensor");
}
