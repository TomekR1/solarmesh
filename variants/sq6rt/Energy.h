#pragma once
#include <stdint.h>
#include <math.h>
// Adafruit 6062, R050, signed 13-bit values left aligned in 16-bit registers.
struct Rail {
  float v=0,ma=0,peak=0;
  double input=0,output=0,charge=0;
  float watts() const { return v*ma*.001f; }
  static bool ok(uint16_t bus,uint16_t sh){
    return bus<=26000 && (sh&0xfff8)!=0x8000 && (sh&0xfff8)!=0x7ff8;
  }
  float update(uint16_t bus,uint16_t sh,uint32_t dt){
    v=(bus&0xfff8)*.001f;
    ma=(int16_t(sh)/8)*.8f;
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
