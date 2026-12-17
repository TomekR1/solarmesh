// Background sending of HTTP answers: production queue, simulated socket.
#include <algorithm>
#include <cassert>
#include <cstdio>
#include <map>
#include <memory>
#include <string>
#define MSG_DONTWAIT 64
struct Sock{std::string got;size_t window=0;bool dead=false;};
static std::map<int,Sock> net;static int calls;
static int send(int fd,const void *p,size_t n,int flag){
  ++calls;assert(flag==MSG_DONTWAIT&&net.count(fd));Sock &s=net[fd];
  if(s.dead){errno=104;return -1;}
  n=std::min(n,s.window);if(!n){errno=EAGAIN;return -1;}
  s.window-=n;s.got.append((const char*)p,n);return int(n);
}
struct Client{std::shared_ptr<int> h;int fd()const{return h?*h:-1;}void stop(){h.reset();}};
#include "WebOut.h"
static Client dial(int fd){Client c;net[fd]=Sock();c.h=std::shared_ptr<int>(new int(fd),[](int*p){net[*p].window=0;delete p;});return c;}
static const uint8_t *u(const std::string &s){return (const uint8_t*)s.data();}
int main(){
  WebOut<Client> out;uint32_t t=0xfffff000u;
  std::string head="HTTP/1.1 200 OK\r\n\r\n",page(35000,'x');for(size_t i=0;i<page.size();i++)page[i]=char(i*31);
  {Client c=dial(1);assert(out.add(c,u(head),head.size(),false,t)&&out.add(c,u(page),page.size(),true,t));out.finish();}
  // 700 bytes a second: 50 s for the page, each pass returns at once.
  int passes=0;while(out.busy()){net[1].window=700;calls=0;out.pump(t);assert(calls<=1);t+=1000;assert(++passes<60);}
  assert(net[1].got==head+page&&passes>=50);
  // Others are served while one client hangs; it is dropped after 30 s.
  {Client c=dial(2);out.add(c,u(page),page.size(),true,t);out.finish();}
  {Client c=dial(3);std::string a="data";out.add(c,u(a),4,false,t);out.add(c,u(a),4,false,t);out.finish();}
  net[3].window=100;out.pump(t);out.pump(t);assert(net[3].got=="datadata"&&out.busy()==1);
  t+=29999;out.pump(t);assert(out.busy()==1);t+=1;out.pump(t);assert(!out.busy());
  // Lost connection, all slots taken, memory limit.
  for(int i=4;i<8;i++){Client c=dial(i);assert(out.add(c,u(page),page.size(),true,t));out.finish();}
  assert(out.full());{Client c=dial(8);assert(!out.add(c,u(page),9,true,t));out.finish();}
  net[4].window=net[6].window=net[7].window=9;out.pump(t);t+=7999;net[4].window=net[6].window=net[7].window=9;out.pump(t);assert(out.full());t+=1;out.pump(t);assert(!out.full()&&out.busy()==3);
  {Client c=dial(5);assert(out.add(c,u(page),page.size(),true,t));out.finish();}
  net[5].dead=true;out.pump(t);assert(!out.full()&&out.busy()==3);out.drop();assert(!out.busy());
  {Client c=dial(9);assert(out.add(c,u(page),23000,false,t));assert(!out.add(c,u(page),2000,false,t));out.finish();}out.drop();
  puts("PASS: slow client does not block the loop, order of bytes, hanging and lost clients, full queue, timer wrap");
}
