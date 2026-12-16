#include "ClientACL.h"

static File openWrite(FILESYSTEM* _fs, const char* filename) {
  #if defined(NRF52_PLATFORM) || defined(STM32_PLATFORM)
    _fs->remove(filename);
    return _fs->open(filename, FILE_O_WRITE);
  #elif defined(RP2040_PLATFORM)
    return _fs->open(filename, "w");
  #else
    return _fs->open(filename, "w", true);
  #endif
}

void ClientACL::load(FILESYSTEM* fs, const mesh::LocalIdentity& self_id) {
  _fs = fs;
  num_clients = 0;
  #ifdef SQ6RT_SERVICE
  if (!_fs->exists("/s_contacts") && _fs->exists("/acl.old"))
    _fs->rename("/acl.old","/s_contacts");
  #endif
  if (_fs->exists("/s_contacts")) {
  #if defined(RP2040_PLATFORM)
    File file = _fs->open("/s_contacts", "r");
  #else
    File file = _fs->open("/s_contacts");
  #endif
    if (file) {
      bool full = false;
      while (!full) {
        ClientInfo c;
        uint8_t pub_key[32];
        uint8_t unused[2];

        memset(&c, 0, sizeof(c));

        bool success = (file.read(pub_key, 32) == 32);
        success = success && (file.read((uint8_t *) &c.permissions, 1) == 1);
        success = success && (file.read((uint8_t *) &c.extra.room.sync_since, 4) == 4);
        success = success && (file.read(unused, 2) == 2);
        success = success && (file.read((uint8_t *)&c.out_path_len, 1) == 1);
        success = success && (file.read(c.out_path, 64) == 64);
        success = success && (file.read(c.shared_secret, PUB_KEY_SIZE) == PUB_KEY_SIZE); // will be recalculated below

        if (!success) break; // EOF

        c.id = mesh::Identity(pub_key);
        self_id.calcSharedSecret(c.shared_secret, pub_key);  // recalculate shared secrets in case our private key changed
        if (num_clients < MAX_CLIENTS) {
          clients[num_clients++] = c;
        } else {
          full = true;
        }
      }
      file.close();
    }
  }
}

void ClientACL::save(FILESYSTEM* fs, bool (*filter)(ClientInfo*)) {
  _fs = fs;
#ifdef SQ6RT_SERVICE
  if (!filter) {commitList(fs);return;}  // never truncate the only copy
#endif
  writeList(fs, "/s_contacts", filter);
}

#ifdef SQ6RT_SERVICE
bool ClientACL::commitList(FILESYSTEM* fs) {
  const char *path="/s_contacts", *old="/acl.old", *tmp="/acl.new";
  if(!writeList(fs,tmp,nullptr))return false;
  if(fs->exists(path)){
    if(fs->exists(old) && !fs->remove(old))return false;
    if(!fs->rename(path,old))return false;
  }
  if(!fs->rename(tmp,path)){
    if(fs->exists(old))fs->rename(old,path);
    return false;
  }
  if(fs->exists(old))fs->remove(old);
  return true;
}
#endif

bool ClientACL::writeList(FILESYSTEM* fs,const char* path,bool (*filter)(ClientInfo*)) {
  File file = openWrite(fs, path);
  unsigned records=0;
  if (file) {
    uint8_t unused[2];
    memset(unused, 0, sizeof(unused));

    for (int i = 0; i < num_clients; i++) {
      auto c = &clients[i];
      if (c->permissions == 0 || c->shared_login || (filter && !filter(c))) continue;    // skip deleted/transient entries, or by filter function

      bool success = (file.write(c->id.pub_key, 32) == 32);
      success = success && (file.write((uint8_t *) &c->permissions, 1) == 1);
      success = success && (file.write((uint8_t *) &c->extra.room.sync_since, 4) == 4);
      success = success && (file.write(unused, 2) == 2);
      success = success && (file.write((uint8_t *)&c->out_path_len, 1) == 1);
      success = success && (file.write(c->out_path, 64) == 64);
      success = success && (file.write(c->shared_secret, PUB_KEY_SIZE) == PUB_KEY_SIZE);

      if (!success){file.close();return false;}
      ++records;
    }
    file.close();
#ifdef SQ6RT_SERVICE
    File check=fs->open(path,"r");
    return check && check.size()==136u*records;
#else
    return true;
#endif
  }
  return false;
}

bool ClientACL::clear() {
  if (!_fs) return false; // no filesystem, nothing to clear
  if (_fs->exists("/s_contacts")) {
    _fs->remove("/s_contacts");
  }
  memset(clients, 0, sizeof(clients));
  num_clients = 0;
  return true;
}

ClientInfo* ClientACL::getClient(const uint8_t* pubkey, int key_len) {
  for (int i = 0; i < num_clients; i++) {
    if (memcmp(pubkey, clients[i].id.pub_key, key_len) == 0) return &clients[i];  // already known
  }
  return NULL;  // not found
}

ClientInfo* ClientACL::putClient(const mesh::Identity& id, uint8_t init_perms, bool shared_login) {
  uint32_t min_time = 0xFFFFFFFF, min_unsaved_time = 0xFFFFFFFF;
  ClientInfo* oldest = NULL;
  ClientInfo* oldest_unsaved = NULL;
  for (int i = 0; i < num_clients; i++) {
    if (id.matches(clients[i].id)) return &clients[i];  // already known
    if (clients[i].isAdmin()) continue;
    if ((clients[i].permissions == 0 || clients[i].shared_login) && clients[i].last_activity < min_unsaved_time) {
      oldest_unsaved = &clients[i];
      min_unsaved_time = oldest_unsaved->last_activity;
    }
    if (clients[i].last_activity < min_time) {
      oldest = &clients[i];
      min_time = oldest->last_activity;
    }
  }

  ClientInfo* c;
  if (num_clients < MAX_CLIENTS) {
    c = &clients[num_clients++];
  } else {
    c = oldest_unsaved ? oldest_unsaved : (shared_login ? NULL : oldest);  // evict unsaved entries first, shared logins never evict saved ones
    if (c == NULL) return NULL; // every entry is an admin (or saved), so don't evict
  }
  memset(c, 0, sizeof(*c));
  c->permissions = init_perms;
  c->shared_login = shared_login;
  c->id = id;
  c->out_path_len = OUT_PATH_UNKNOWN;
  return c;
}

bool ClientACL::applyPermissions(const mesh::LocalIdentity& self_id, const uint8_t* pubkey, int key_len, uint8_t perms) {
  ClientInfo* c;
  if ((perms & PERM_ACL_ROLE_MASK) == PERM_ACL_GUEST) {  // guest role is not persisted in contacts
    c = getClient(pubkey, key_len);
    if (c == NULL) return false;   // partial pubkey not found

    num_clients--;   // delete from contacts[]
    int i = c - clients;
    while (i < num_clients) {
      clients[i] = clients[i + 1];
      i++;
    }
  } else {
    if (key_len < PUB_KEY_SIZE) return false;   // need complete pubkey when adding/modifying

    mesh::Identity id(pubkey);
    c = putClient(id, 0);
    if (c == NULL) return false; // couldn't put client

    c->permissions = perms;  // update their permissions
    c->shared_login = false;
    self_id.calcSharedSecret(c->shared_secret, pubkey);
  }
  return true;
}
