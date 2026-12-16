#pragma once
#include <stdint.h>
#include <stddef.h>
#include <math.h>
// INA3221: signed 13-bit shunt register, 40 uV per step. Negative
// resistance in settings denotes an inverted channel, never a zero divisor.
inline bool validShunt(int r) { return (r>=5 && r<=500)||(r<=-5 && r>=-500); }
inline void migrateR100(int *r) {
  for (int i=0;i<3;i++) if (r[i]==50 || r[i]==-50) r[i]*=2;
}
inline uint32_t coveredMs(bool previous,uint32_t elapsed) {
  return previous && elapsed<=2500 ? elapsed : 0;
}
inline uint32_t sensorRetry(unsigned failures) {
  return failures>=4 ? 10000u : (2000u << (failures ? failures-1 : 0));
}
inline uint32_t historyCRC(const void* ptr,size_t n) {
  auto p=static_cast<const uint8_t*>(ptr);
  uint32_t c=~0u;
  while(n--) {
    c^=*p++;
    for(int j=0;j<8;j++) c=(c>>1)^((c&1)?0xedb88320u:0);
  }
  return ~c;
}
struct Rail {
  float v=0,ma=0,peak=0;
  double input=0,output=0,charge=0;
  float watts() const { return v*ma*.001f; }
  static bool ok(uint16_t bus,uint16_t sh){
    return bus<=26000 && (sh&0xfff8)!=0x8000 && (sh&0xfff8)!=0x7ff8;
  }
  float update(uint16_t bus,uint16_t sh,uint32_t dt,int r){
    v=(bus&0xfff8)*.001f;
    ma=(int16_t(sh & 0xfff8)/8)*40.0f/r;
    if(fabsf(ma)>peak)peak=fabsf(ma);
    charge+=double(ma)*dt/3600000.;
    float delta=watts()*dt/3600000.f;
    if(delta>=0)input+=delta;else output-=delta;
    return delta;
  }
};

struct Span6 {
  float lo,hi,tot;
  void add(float x,bool first){
    if(first || x<lo)lo=x;
    if(first || x>hi)hi=x;
    tot+=x;
  }
};
struct Period6 {
  Span6 stats[3][3];
  uint32_t count,ms;
  float charge[3],pos[3],neg[3];
  void push(const Rail *r,uint32_t dt){
    for(int k=0;k<3;++k){
      stats[k][0].add(r[k].v,!count);
      stats[k][1].add(r[k].ma,!count);
      stats[k][2].add(r[k].watts(),!count);
      float e=r[k].watts()*dt/3600000.f;
      if(e>=0)pos[k]+=e;else neg[k]-=e;
      charge[k]+=r[k].ma*dt/3600000.f;
    }
    ++count;ms+=dt;
  }
};
