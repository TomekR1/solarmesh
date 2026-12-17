"""Exercise SolarName on a simulated UDP endpoint without a network."""
import subprocess,tempfile
from pathlib import Path
src=Path('variants/sq6rt/SolarName.h').read_text().replace('#pragma once','').replace('#include <lwip/sockets.h>','')
code=r'''
#include <arpa/inet.h>
#include <cassert>
#include <cstring>
#include <cstdio>
unsigned t=100;
unsigned millis(){return t;}
int sent=0,mode=0;
uint32_t ip=inet_addr("192.168.0.111");
int queued=0;
int receive(int,void *buf,size_t,int,sockaddr *addr,socklen_t*){
 if(!mode||!queued)return -1;
 if(queued-->1&&mode==3){memset(buf,0,40);return 40;}
 auto p=(sockaddr_in*)addr;
 p->sin_port=htons(5353);p->sin_addr.s_addr=inet_addr("192.168.0.20");
 unsigned char a[29]={0,0,0,0,0,1,0,0,0,0,0,0,5,'S','o','L','a','r',5,'l','o','c','a','l',0,0,1,0,1};
 if(mode>=2)a[27]=128;if(mode==3)a[26]=28;
 memcpy(buf,a,29);return 29;
}
int transmit(int,const void *buf,size_t n,int,sockaddr *addr,socklen_t){
 assert(n==56&&!memcmp((char*)buf+35,&ip,4));
 assert(((sockaddr_in*)addr)->sin_addr.s_addr==inet_addr(mode>=2?"192.168.0.20":"224.0.0.251"));
 ++sent;return n;
}
#define socket(...) 4
#define bind(...) 0
#define setsockopt(...) 0
#define close(...) 0
#define recvfrom receive
#define sendto transmit
'''+src+r'''
int main(){
 SolarName s;s.poll(ip);assert(sent==1);
 t+=500;s.poll(ip);assert(sent==1);
 mode=1;queued=1;t+=100;s.poll(ip);mode=2;queued=1;t+=100;s.poll(ip);assert(sent==3);
 mode=0;t+=25000;s.poll(ip);assert(sent==4);
 mode=3;queued=8;t+=100;s.poll(ip);assert(sent==5);mode=0;
 ip=inet_addr("192.168.0.112");t+=100;s.poll(ip);assert(sent==6);
 puts("PASS: mDNS announcement, multicast, unicast, AAAA question behind 7 foreign ones and IP change");
}
'''
with tempfile.TemporaryDirectory() as td:
 exe=Path(td)/'test'
 subprocess.run(['g++','-std=c++11','-x','c++','-','-o',exe],input=code,text=True,check=True)
 subprocess.run([exe],check=True)
