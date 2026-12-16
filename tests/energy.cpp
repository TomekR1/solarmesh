#include "Energy.h"
#include <cassert>
#include <cstdio>
#include <cstring>
int main() {
  assert(historyCRC("123456789",9)==0xcbf43926);
  assert(!validShunt(0)&&!validShunt(-501)&&validShunt(-5)&&validShunt(500));
  assert(sensorRetry(1)==2000&&sensorRetry(5)==32000&&sensorRetry(6)==60000&&sensorRetry(999)==60000);
  assert(!coveredMs(false,1000)&&!coveredMs(true,2501)&&coveredMs(true,1000)==1000);
  assert(coveredMs(true,uint32_t(400u-uint32_t(-600)))==1000);
  assert(!Rail::ok(26400,0)&&!Rail::ok(5000,0x7ff8)&&!Rail::ok(5000,0x8000));
  Rail r[3];Period6 h{};
  for(int i=0;i<3600;i++){
    r[0].update(10000,10000,1000,50); // 10V, 1A
    r[1].update(4000,i<1800?10000:-10000,1000,100);
    r[2].update(5000,-1000,1000,-50);
    h.push(r,1000);
  }
  assert(fabs(r[0].input-10)<.00001 && fabs(r[0].charge-1000)<.001);
  assert(fabs(r[1].input-1)<.00001&&fabs(r[1].output-1)<.00001&&fabs(r[1].charge)<.0001);
  assert(fabs(r[2].input-.5)<.00001&&h.count==3600&&h.ms==3600000);
  assert(h.stats[1][1].lo==-500&&h.stats[1][1].hi==500&&fabs(h.pos[0]-10)<.001);
  r[0].update(10000,10000,0,50);
  assert(fabs(r[0].input-10)<.00001);
  puts("PASS: shunts, directions, Wh/mAh, dropout, saturation, retry, rollover, CRC");
}
