#pragma once
#include "Energy.h"
#include <stdio.h>
#include <string.h>
#include <errno.h>
// Main-loop only. No filesystem calls in the receive callback.
class Stations {
public:
  struct Entry {
    uint8_t key[32];
    char name[32];
    uint32_t stamp;
    int32_t lat,lon;
    uint8_t hops,type;
    uint16_t cursor; // Next insertion slot, independent of updates
  };
  struct Record {
    Entry e;
    uint32_t generation,crc;
    bool valid() const {
      return generation && !e.name[31] && crc==historyCRC(this,offsetof(Record,crc));
    }
  };
  static_assert(sizeof(Record)==88,"v1 format");
  enum {limit=1000, depth=12};
  unsigned count=0,drops=0,errors=0;
  bool loaded=false;
private:
  uint16_t tags[limit]={};
  Entry queue[depth]={};
  unsigned end=0,head=0,n=0,scan=0,next=0;
  uint32_t latest=0;
  static uint16_t tag(const Entry &e){return ((e.key[0]<<8)|e.key[1])|1;}
  static bool newer(uint32_t a,uint32_t b){return int32_t(a-b)>0;}
  // Two generations at each offset. Never overwrite the newest valid one.
  static int readPair(FILE *fp,unsigned i,Record &out){
    Record pair[2]={};
    if(fseek(fp,long(i*sizeof(pair)),SEEK_SET))return -2;
    size_t bytes=fread(pair,1,sizeof(pair),fp);
    if(ferror(fp))return -2;
    bool a=bytes>=sizeof(Record)&&pair[0].valid(),b=bytes==sizeof(pair)&&pair[1].valid();
    if(!a&&!b)return -1;
    int j=b&&(!a||newer(pair[1].generation,pair[0].generation));
    out=pair[j];return j;
  }
public:
  bool pending()const{return !loaded||n;}
  void offer(const uint8_t *key,const char *name,uint32_t stamp,int32_t lat,int32_t lon,uint8_t hops,uint8_t type){
    unsigned k=0;
    for(;k<n;k++)if(!memcmp(queue[(head+k)%depth].key,key,32))break;
    if(k==depth){++drops;return;}
    Entry &e=queue[(head+k)%depth];
    if(k<n && stamp<=e.stamp)return;
    if(k==n)++n;
    memcpy(e.key,key,32);
    snprintf(e.name,sizeof e.name,"%.31s",name?name:"");
    for(char &c:e.name)if(c=='|'||c=='\n'||c=='\r')c=' ';
    e.stamp=stamp;e.lat=lat;e.lon=lon;e.hops=hops;e.type=type;
  }
  bool page(FILE *fp,unsigned i,Record &r)const{
    return loaded&&i<limit&&tags[i]&&readPair(fp,i,r)>=0;
  }
  bool step(FILE *fp){
    if(!loaded){
      if(!scan){
        if(fseek(fp,0,SEEK_END))return false;
        long len=ftell(fp);
        if(len<0||len>long(limit*2*sizeof(Record)))return false;
        end=(len+2*sizeof(Record)-1)/(2*sizeof(Record));
      }
      Record r;
      for(unsigned j=0;j<8&&scan<end;j++,scan++){
        int which=readPair(fp,scan,r);
        if(which==-2)return false;
        if(which<0){if(feof(fp)){scan=limit;break;}continue;}
        tags[scan]=tag(r.e);++count;
        if(!latest||newer(r.generation,latest)){latest=r.generation;next=r.e.cursor%limit;}
      }
      loaded=scan>=end;
      return true;
    }
    if(!n)return true;
    const Entry &e=queue[head];
    const unsigned id=tag(e);
    Record old={};
    unsigned slot=next;
    bool match=false;
    for(unsigned i=0;i<limit;i++){
      if(tags[i]!=id)continue;
      if(readPair(fp,i,old)<0)return false;
      if(!memcmp(old.e.key,e.key,32)){slot=i;match=true;break;}
    }
    if(!match&&count<limit)while(tags[slot])slot=(slot+1)%limit;
    int side=slot>=end?-1:readPair(fp,slot,old);
    if(side==-2||(tags[slot]&&side<0))return false;
    // Keep frequent periodic adverts in the live view only, unless metadata changes.
    if(!match || (e.stamp>old.e.stamp && (e.stamp-old.e.stamp>=1800 ||
       strcmp(e.name,old.e.name)||e.type!=old.e.type||e.lat!=old.e.lat||e.lon!=old.e.lon))){
      Record r={e,latest+1,0};
      if(!r.generation)r.generation=1;
      r.e.cursor=match?next:(slot+1)%limit;
      r.crc=historyCRC(&r,offsetof(Record,crc));
      unsigned pos=slot*2+(side==0);
      if(fseek(fp,pos*sizeof(r),SEEK_SET)||fwrite(&r,1,sizeof r,fp)!=sizeof r)return false;
      if(side<0){
        Record pad={};
        if(fwrite(&pad,1,sizeof pad,fp)!=sizeof pad)return false;
      }
      if(fflush(fp))return false;
      if(slot>=end)end=slot+1;
      if(!tags[slot])++count;
      tags[slot]=id;latest=r.generation;next=r.e.cursor;
    }
    head=(head+1)%depth;--n;
    return true;
  }
};
