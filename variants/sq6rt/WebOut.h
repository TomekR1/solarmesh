#pragma once
#include <errno.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
// WiFiClient::write() waits up to 10 s for every piece of a page. On a weak
// link the 35 kB panel then stopped the whole loop, LoRa included, until the
// 60 s watchdog restarted the node. Answers are queued here instead and sent
// in the background, only as much as the TCP window takes at the moment.
template <class Client,unsigned Slots=4> class WebOut {
  struct Box {
    Client client;
    uint8_t *ram=nullptr;
    size_t size=0,sent=0;
    const uint8_t *flash=nullptr;
    size_t left=0;
    uint32_t moved=0;
    bool used=false;
    void clear() {
      free(ram);ram=nullptr;flash=nullptr;size=sent=left=0;used=false;
      client.stop();
    }
  } box[Slots];
  int open=-1;
  // Bytes taken now, 0 = window full, -1 = connection lost.
  static int push(int fd,const uint8_t *data,size_t n) {
    const int r=::send(fd,data,n>4096?4096:n,MSG_DONTWAIT);
    if (r>=0) return r;
    return errno==EAGAIN || errno==EWOULDBLOCK || errno==ENOMEM || errno==ENOBUFS ? 0 : -1;
  }
 public:
  static constexpr uint32_t giveUpMs=30000,fullGiveUpMs=8000;
  static constexpr size_t queueLimit=24000;
  bool full() const {
    for (auto &b:box) if (!b.used) return false;
    return true;
  }
  unsigned busy() const {unsigned n=0;for (auto &b:box) n+=b.used;return n;}
  bool add(Client &client,const uint8_t *data,size_t n,bool constant,uint32_t now) {
    if (open<0) {
      for (unsigned i=0;i<Slots && open<0;i++) if (!box[i].used) open=i;
      if (open<0) return false;
      box[open].used=true;box[open].client=client;box[open].moved=now;
    }
    Box &b=box[open];
    if (b.flash) return false;            // constant data is always the last part
    if (constant) {b.flash=data;b.left=n;return true;}
    size_t waiting=0;
    for (auto &x:box) waiting+=x.size-x.sent;
    if (waiting+n>queueLimit) return false;
    auto more=static_cast<uint8_t*>(realloc(b.ram,b.size+n));
    if (!more) return false;
    memcpy(more+b.size,data,n);b.ram=more;b.size+=n;
    return true;
  }
  void finish() {open=-1;}
  void pump(uint32_t now) {
    // With every place taken nobody else gets the panel: give up sooner.
    const uint32_t limit=full() ? fullGiveUpMs : giveUpMs;
    for (auto &b:box) {
      if (!b.used) continue;
      int r=0;
      if (b.sent<b.size) {
        r=push(b.client.fd(),b.ram+b.sent,b.size-b.sent);
        if (r>0) b.sent+=r;
      } else if (b.left) {
        r=push(b.client.fd(),b.flash,b.left);
        if (r>0) {b.flash+=r;b.left-=r;}
      }
      if (r>0) b.moved=now;
      if (r<0 || (b.sent==b.size && !b.left) || now-b.moved>=limit) b.clear();
    }
  }
  void drop() {for (auto &b:box) if (b.used) b.clear();open=-1;}
};
