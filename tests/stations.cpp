#include "Stations.h"
#include <cassert>
#include <unistd.h>
static void boot(Stations &s,FILE *f){
  for(int i=0;!s.loaded&&i<130;i++)assert(s.step(f));
  assert(s.loaded);
}
static void put(Stations &s,unsigned i,uint32_t t){
  uint8_t key[32]={};
  key[0]=i;key[1]=i>>8;key[31]=i%255;
  s.offer(key,"A|B\nC",t,52000000,17000000,i%4,2);
}
int main(){
 FILE *f=tmpfile();assert(f);
 Stations s;boot(s,f);
 for(unsigned i=0;i<1000;i++){put(s,i,1700000000);assert(s.step(f));}
 assert(s.count==1000);assert(!fseek(f,0,SEEK_END)&&ftell(f)==176000);
 Stations b;boot(b,f);assert(b.count==1000);
 Stations::Record r;
 for(unsigned i=0;i<1000;i++){
   assert(b.page(f,i,r)&&r.e.key[0]==(i&255)&&r.e.key[1]==(i>>8));
   assert(!strcmp(r.e.name,"A B C")&&r.e.hops==i%4);
 }
 put(b,0,1700000001);assert(b.step(f)&&b.page(f,0,r)&&r.generation==1);
 put(b,0,1700001800);assert(b.step(f)&&b.page(f,0,r)&&r.generation==1001);
 put(b,47,1700002000);assert(b.step(f));
 assert(!fseek(f,88,SEEK_SET));fputc(123,f);fflush(f);
 Stations c;boot(c,f);assert(c.count==1000&&c.page(f,0,r)&&r.generation==1);
 put(c,1000,1700003000);assert(c.step(f)&&c.count==1000&&c.page(f,0,r)&&r.e.key[1]==3);
 for(unsigned i=0;i<13;i++)put(c,i,1700010000);
 assert(c.drops==1);
 for(unsigned i=0;i<12;i++)assert(c.step(f));
 assert(!c.pending());
 assert(ftruncate(fileno(f),176000-120)==0);rewind(f);
 Stations d;boot(d,f);assert(d.count==999);
 put(d,2000,1700020000);assert(d.step(f)&&d.count==1000);
 fclose(f);
 printf("PASS 1000 unique nodes, shared tags, reboot, CRC fallback, rate limit, rollover, overflow, interrupted tail. RAM %zu bytes\n",sizeof(s));
}
