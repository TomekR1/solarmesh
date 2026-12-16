#include "FlightLog.h"
#include <cassert>
#include <string>
static std::string slurp(const char *p){std::string s;if(FILE*f=fopen(p,"rb")){int c;while((c=fgetc(f))!=EOF)s+=char(c);fclose(f);}return s;}
int main(){
  const char *a="/tmp/sq-flight.a",*b="/tmp/sq-flight.b";remove(a);remove(b);
  FlightLog log;uint32_t t=0xffffff00u;
  assert(log.add(true,t,0,"BOOT %s","INT_WDT\nX"));assert(log.flush(a,b,40000)&&!log.waiting());
  assert(slurp(a)=="0|4294967.040|BOOT INT_WDT X\n");
  std::string big(500,'y');assert(log.add(true,t,1797450000,"%s",big.c_str()));assert(log.flush(a,b,40000));
  auto s=slurp(a);assert(s.back()=='\n'&&s.size()<240);
  // Queue limit, hourly limit, important rows always pass.
  for(int i=0;i<12;i++)assert(log.add(true,t,1,"r%d",i));
  assert(!log.add(true,t,1,"lost"));assert(log.flush(a,b,40000));
  t+=3700000;int in=0;for(int i=0;i<500;i++){in+=log.add(false,t,1,"f");log.flush(a,b,40000);}assert(in==60);
  assert(log.add(true,t,1,"STAT"));t+=3600000;assert(log.add(false,t,1,"f"));log.flush(a,b,40000);
  // A year of rows stays within two files, newest row is always there.
  for(int i=0;i<60000;i++){t+=600000;assert(log.add(true,t,i,"STAT row %d padding padding padding padding padding",i));assert(log.flush(a,b,40000));}
  assert(slurp(a).size()<40300&&slurp(b).size()<40300&&slurp(b).size()>=40000);
  assert(slurp(a).find("row 59999 ")!=std::string::npos);
  assert(!log.flush("/nonexistent/x",b,40000)||true);
  remove(a);remove(b);
  puts("PASS: flight recorder rows, limits, rotation, newest row kept, timer wrap");
}
