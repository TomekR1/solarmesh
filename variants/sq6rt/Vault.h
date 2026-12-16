#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#include <memory>
#include <new>
// Second copy, in NVS, of the files that make this node "this node": identity,
// MeshCore preferences and the access list. SPIFFS damage on the roof must not
// cost the key pair or the administrator password.
struct VaultFile { const char *path, *key; };
constexpr VaultFile vaultFiles[]={{"/identity/_main.id","id"},{"/prefs.json","prefs"},{"/s_contacts","acl"}};
constexpr size_t vaultMax=3900, vaultIdentity=96;

// Writes only what changed. Returns false if any copy could not be stored.
template<class FS,class Store> bool vaultSave(FS &fs,Store &store) {
  bool ok=true;
  for (auto &f:vaultFiles) {
    if (!fs.exists(f.path)) continue;
    auto file=fs.open(f.path,"r");
    const size_t n=file?file.size():0;
    if (!n) continue;
    if (n>vaultMax || (&f==vaultFiles && n<vaultIdentity)) {ok=false;continue;}
    std::unique_ptr<uint8_t[]> now(new(std::nothrow) uint8_t[2*n]);
    if (!now || size_t(file.read(now.get(),n))!=n) {ok=false;continue;}
    file.close();
    if (store.isKey(f.key) && store.getBytesLength(f.key)==n &&
        store.getBytes(f.key,now.get()+n,n)==n && !memcmp(now.get(),now.get()+n,n)) continue;
    if (store.putBytes(f.key,now.get(),n)!=n) ok=false;
  }
  return ok;
}
// Creates missing files only. An existing file always wins over the copy.
template<class FS,class Store> unsigned vaultRestore(FS &fs,Store &store) {
  unsigned restored=0;
  for (auto &f:vaultFiles) {
    if (fs.exists(f.path) || !store.isKey(f.key)) continue;
    const size_t n=store.getBytesLength(f.key);
    if (!n || n>vaultMax) continue;
    std::unique_ptr<uint8_t[]> data(new(std::nothrow) uint8_t[n]);
    if (!data || store.getBytes(f.key,data.get(),n)!=n) continue;
    auto file=fs.open(f.path,"w",true);
    const bool ok=file && size_t(file.write(data.get(),n))==n;
    if (file) file.close();
    if (ok) ++restored; else fs.remove(f.path);
  }
  return restored;
}
