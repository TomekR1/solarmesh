"""Run MeshCore dispatcher, real packet pool and radio wrapper with a fake PHY."""
from pathlib import Path
import tempfile,subprocess
root=Path(__file__).resolve().parents[1]
radio=r'''
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <vector>
#include <cassert>
using std::max;
using std::min;
extern uint32_t nowMs;
inline long random(long lo,long){return lo;}
inline uint32_t millis(){return nowMs;}
#define RADIOLIB_ERR_NONE 0
#define RADIOLIB_CHANNEL_FREE 0
#define RADIOLIB_ERR_LORA_HEADER_DAMAGED -1
struct PhysicalLayer {
 void (*irq)()=nullptr;
 int rxResult=0,txResult=0,readResult=0,receiveCalls=0,txCalls=0;
 uint32_t us=280000;
 std::vector<uint8_t> incoming,outgoing;
 void setPacketReceivedAction(void(*cb)()){irq=cb;}
 void setPreambleLength(int){}
 void setOutputPower(int){}
 uint32_t random(uint32_t n){return n/2;}
 uint8_t randomByte(){return 1;}
 void standby(){} void sleep(){}
 int startReceive(){++receiveCalls;return rxResult;}
 int getPacketLength(){return incoming.size();}
 int readData(uint8_t *b,int n){memcpy(b,incoming.data(),n);return readResult;}
 int startTransmit(uint8_t *b,int n){++txCalls;outgoing.assign(b,b+n);return txResult;}
 void finishTransmit(){}
 int scanChannel(){return 0;}
 uint32_t getTimeOnAir(int){return us;}
 float getRSSI(){return -91;} float getSNR(){return 4;}
};
'''
test=r'''
#include <helpers/radiolib/RadioLibWrappers.h>
#include <helpers/StaticPoolPacketManager.h>
#include <Manage.h>
uint32_t nowMs=10;
unsigned faults;
void serviceFault(const char* x){assert(!strcmp(x,"RX start"));++faults;}
struct Board:mesh::MainBoard{
 int balance=0;
 void onBeforeTransmit()override{balance++;}
 void onAfterTransmit()override{balance--;}
 uint16_t getBattMilliVolts()override{return 3900;}
 const char* getManufacturerName() const override{return "test";}
 void reboot()override{}
 uint8_t getStartupReason()const override{return 0;}
} board;
struct Clock:mesh::MillisecondClock{
 unsigned long getMillis()override{return nowMs;}
} timer;
PhysicalLayer chip;
struct Radio:RadioLibWrapper{
 bool busy=false,crc=true;
 Radio(): RadioLibWrapper(chip,board){}
 bool lastRxHadCRC()override{return crc;}
 bool isReceivingPacket()override{return busy;}
 float getCurrentRSSI()override{return -111;}
 void setParams(float,float,uint8_t,uint8_t)override{}
} rf;
int8_t roofTxLimit(int8_t x){return x;}
struct Node:mesh::Dispatcher{
 bool quiet=false;bool holdTransmit()const override{return quiet;}
 int rx=0,tx=0,fail=0,forward=0;
 Node(mesh::PacketManager &p):Dispatcher(rf,timer,p){}
 int calcRxDelay(float,uint32_t)const override{return 0;}
 mesh::DispatcherAction onRecvPacket(mesh::Packet *p)override{
   ++rx;assert(!p->relayed);return p->isRouteFlood()?ACTION_RETRANSMIT(2):ACTION_RELEASE;
 }
 void logTx(mesh::Packet *p,int n)override{assert(n==int(chip.outgoing.size()));++tx;if(p->relayed)++forward;}
 void logTxFail(mesh::Packet*,int)override{++fail;}
};
int main(){
 StaticPoolPacketManager pool(8);
 Node node(pool);
 node.begin();++nowMs;node.loop();
 assert(rf.isInRecvMode());
 chip.incoming={ROUTE_TYPE_DIRECT,0,45,46};
 chip.irq();node.loop();assert(node.rx==1&&node.tx==0);
 rf.crc=false;chip.irq();node.loop();rf.crc=true;
 chip.readResult=-7;chip.irq();node.loop();chip.readResult=0;
 assert(rf.getPacketsRecvErrors()==2&&node.rx==1);
 chip.incoming={ROUTE_TYPE_FLOOD,0,45,46};
 for(int i=1;i<=20000;i++){
   nowMs+=1000;chip.irq();node.loop();
   assert(board.balance==1&&chip.outgoing==chip.incoming);
   nowMs+=280;chip.irq();node.loop();
   assert(node.forward==i&&board.balance==0&&pool.getFreeCount()==8&&rf.isInRecvMode());
 }
 auto send=[&](){auto p=node.obtainNewPacket();assert(p&&!p->relayed);
   p->header=ROUTE_TYPE_TRANSPORT_DIRECT;p->payload[0]=1;p->payload_len=1;
   node.sendPacket(p,255);nowMs+=1000;node.loop();};
 send();nowMs+=500;node.loop();assert(node.fail==1&&board.balance==0);
 chip.txResult=-707;send();assert(node.fail==2&&board.balance==0);chip.txResult=0;
 rf.busy=true;send();assert(!board.balance&&pool.getOutboundTotal()==1);
 rf.busy=false;nowMs+=1000;node.loop();assert(board.balance==1);
 nowMs+=280;chip.irq();node.loop();assert(board.balance==0&&node.tx==20001);
 // Silent radio: reception goes on, nothing is sent, the pool stays free.
 {const int tx=chip.txCalls,rx=node.rx;node.quiet=true;
  chip.incoming={ROUTE_TYPE_FLOOD,0,45,46};
  for(int i=0;i<500;i++){nowMs+=1000;chip.irq();node.loop();}
  assert(chip.txCalls==tx&&node.rx==rx+500&&pool.getFreeCount()>=7&&!board.balance);
  node.quiet=false;nowMs+=60000;chip.irq();node.loop();assert(chip.txCalls==tx+1);
  // The clock steps back 24 s on air.
  const auto air=node.getTotalAirTime();nowMs-=24000;chip.irq();node.loop();assert(node.getTotalAirTime()==air&&!board.balance);
  nowMs+=30000;node.loop();assert(pool.getFreeCount()==8);}
 mesh::Packet* held[8];
 for(auto& p:held){p=node.obtainNewPacket();assert(p);}
 assert(!node.obtainNewPacket());
 for(auto p:held)node.releasePacket(p);
 assert(pool.getFreeCount()==8);
 mesh::Packet pkt; PacketQueue q(2);
 assert(q.add(&pkt,255,100));assert(!q.get(0xfffffff0));assert(q.get(100)==&pkt);
 chip.us=0;assert(rf.calcMaxPacketMillis(8,62.5,8,32).payloadMillis==4000);
 assert(rf.calcMaxPacketMillis(8,0,8,32).payloadMillis==4000);
 chip.rxResult=-707;chip.irq();uint8_t raw[255];rf.recvRaw(raw,255);
 int calls=chip.receiveCalls;
 for(int i=0;i<39;i++){++nowMs;rf.recvRaw(raw,255);}
 assert(chip.receiveCalls==calls);
 for(int i=0;i<4;i++){nowMs+=41;rf.recvRaw(raw,255);}
 assert(faults==1);chip.rxResult=0;nowMs+=41;rf.recvRaw(raw,255);assert(rf.isInRecvMode());
 while(auto p=pool.allocNew())delete p;
 puts("PASS: MeshCore 20000 RX -> forward -> TX cycles, direct, CRC, failed read, missing TX IRQ, TX failure, CAD, RX retries, queue recovery, tick wrap, airtime");
}
'''
with tempfile.TemporaryDirectory() as tmp:
    t=Path(tmp)
    (t/'Stream.h').write_text('#pragma once\nclass Stream {};')
    (t/'RadioLib.h').write_text(radio)
    (t/'main.cpp').write_text(test)
    files=['src/Dispatcher.cpp','src/Packet.cpp','src/helpers/StaticPoolPacketManager.cpp','src/helpers/radiolib/RadioLibWrappers.cpp']
    subprocess.run(['g++','-std=c++11','-O1','-DSQ6RT_SERVICE','-DLORA_SF=8','-I'+tmp,'-Ivariants/sq6rt','-Isrc','-Ilib/Crypto','-ffunction-sections','-Wl,--gc-sections',t/'main.cpp',*files,'-o',t/'mesh'],cwd=root,check=True)
    subprocess.run([t/'mesh'],check=True)
