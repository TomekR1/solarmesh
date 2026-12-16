#pragma once
#include <atomic>
#include <ping/ping_sock.h>
// One background series of ICMP echoes to the router.
class LinkProbe {
  std::atomic<int> got{-1};
  static void ended(esp_ping_handle_t session,void *self) {
    uint32_t replies=0;
    esp_ping_get_profile(session,ESP_PING_PROF_REPLY,&replies,sizeof(replies));
    esp_ping_delete_session(session);
    static_cast<LinkProbe*>(self)->got=int(replies);
  }
 public:
  bool start(uint32_t address,unsigned count) {
    if (!address) return false;
    esp_ping_config_t config=ESP_PING_DEFAULT_CONFIG();
    ip_addr_t target{};
    target.type=IPADDR_TYPE_V4;
    target.u_addr.ip4.addr=address;
    config.target_addr=target;
    config.count=count;
    config.interval_ms=200;
    config.timeout_ms=800;
    esp_ping_callbacks_t calls{};
    calls.cb_args=this;
    calls.on_ping_end=ended;
    esp_ping_handle_t session=nullptr;
    got=-1;
    if (esp_ping_new_session(&config,&calls,&session)!=ESP_OK) return false;
    if (esp_ping_start(session)==ESP_OK) return true;
    esp_ping_delete_session(session);
    return false;
  }
  int result() const {return got;}   // -1 while running
};
