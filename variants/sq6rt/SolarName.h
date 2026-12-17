#pragma once
#include <lwip/sockets.h>

// IPv4 mDNS responder for the single, fixed solar.local A record.
class SolarName {
  int fd = -1;
  uint32_t bound = 0, announced = 0;
  uint32_t checked = 0, lastFailure = 0;
  static constexpr uint16_t port = 5353;
  static sockaddr_in endpoint(uint32_t address) {
    sockaddr_in dest{};
    dest.sin_family = AF_INET;
    dest.sin_port = htons(port);
    dest.sin_addr.s_addr = address;
    return dest;
  }
  bool join(uint32_t ip) {
    fd = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
    if (fd < 0) return false;
    auto local = endpoint(INADDR_ANY);
    ip_mreq membership{};
    membership.imr_multiaddr.s_addr = htonl(0xe00000fb);
    membership.imr_interface.s_addr = ip;
    uint8_t ttl = 255;
    int hops=255;
    setsockopt(fd,IPPROTO_IP,IP_TTL,&hops,sizeof(hops));
    if (bind(fd,(sockaddr*)&local,sizeof(local)) ||
        setsockopt(fd,IPPROTO_IP,IP_ADD_MEMBERSHIP,&membership,sizeof(membership)) ||
        setsockopt(fd,IPPROTO_IP,IP_MULTICAST_TTL,&ttl,sizeof(ttl))) {
      stop();
      return false;
    }
    bound = ip;
    announced=millis()-25000;
    return true;
  }
public:
  void stop() {
    if (fd >= 0) close(fd);
    fd = -1;
    bound = 0;
  }

  static bool question(const uint8_t *q, size_t length, bool &unicast) {
    if (length<29 || q[2]&0xf8) return false;
    size_t pos=12;
    bool matched=false;
    for (unsigned left=q[4]*256u+q[5];left;--left) {
      size_t start=pos;
      while (pos<length && q[pos] && q[pos]<=63) pos+=1+q[pos];
      if (pos>=length) break;
      if ((q[pos]&192)==192 && pos+1<length) {
        size_t target=(q[pos]&63)*256u+q[pos+1];
        if (pos==start && target<start) start=target;
        pos+=2;
      } else if (q[pos]==0) pos++;
      else break;
      if (pos+4>length) break;
      if (start+13<=length && !strncasecmp((const char*)q+start,"\005solar\005local",12) &&
          !q[start+12] && !q[pos] && (q[pos+1]==1 || q[pos+1]==28 || q[pos+1]==255) &&
          !(q[pos+2]&127) && q[pos+3]==1) {
        matched=true;
        unicast=q[pos+2]&128;
      }
      pos+=4;
    }
    return matched;
  }

  void poll(uint32_t ip) {
    if (millis()-checked < 50) return;
    checked=millis();
    if (fd>=0 && bound!=ip) stop();
    if (!ip) return;
    if (fd<0) {
      if (lastFailure && millis()-lastFailure<5000) return;
      if (!join(ip)) {lastFailure=millis();return;}
      lastFailure=0;
    }
    // Phones and computers in the house send bursts of other questions. Read up
    // to 8 at once, or ours is lost in the short receive queue.
    for (unsigned i=0;i<8;i++) {
      sockaddr_in peer{};
      socklen_t len=sizeof(peer);
      uint8_t q[512];
      const int n=recvfrom(fd,q,sizeof(q),MSG_DONTWAIT,(sockaddr*)&peer,&len);
      if (n<=0) break;
      bool unicast=false;
      if (question(q,n,unicast)) reply(peer,q,unicast,ip);
    }
    if (millis()-announced<25000) return;
    announced=millis();
    reply(endpoint(htonl(0xe00000fb)),nullptr,false,ip);
  }
 private:
  void reply(sockaddr_in peer,const uint8_t *q,bool unicast,uint32_t ip) {
    // A record, then NSEC "only an A record exists": without it iPhones wait
    // for an IPv6 address before they open the page. Both live for 120 s.
    uint8_t response[56]={0,0,132,0,0,0,0,1,0,0,0,1,
      5,'s','o','l','a','r',5,'l','o','c','a','l',0,0,1,128,1,0,0,0,120,0,4,0,0,0,0,
      192,12,0,47,128,1,0,0,0,120,0,5,192,12,0,1,64};
    memcpy(response+35,&ip,4);
    if (peer.sin_port!=htons(port)) {
      response[0]=q[0];
      response[1]=q[1];
      response[27]=response[43]=0;
    } else if (!unicast) peer=endpoint(htonl(0xe00000fb));
    sendto(fd,response,sizeof(response),0,(sockaddr*)&peer,sizeof(peer));
  }
};
