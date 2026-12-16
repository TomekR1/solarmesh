// Settings file written atomically, NVS copy, self-repair and R050 -> R100.
#include <cassert>
#include <cstdio>
#include <map>
#include <string>
#include <Vault.h>
#include <Energy.h>
using Map=std::map<std::string,std::string>;
struct File {
  Map *m=nullptr; std::string path; bool wr=false; size_t pos=0; int *budget=nullptr;
  explicit operator bool() const {return m;}
  size_t size() const {return (*m)[path].size();}
  size_t read(uint8_t *p,size_t n){auto &d=(*m)[path];n=std::min(n,d.size()-pos);memcpy(p,d.data()+pos,n);pos+=n;return n;}
  size_t write(const uint8_t *p,size_t n){size_t k=n;if(budget&&*budget>=0)k=std::min<size_t>(n,*budget);(*m)[path].append((const char*)p,k);return k;}
  void close(){}
};
struct Disk {
  Map files; int budget=-1;
  bool exists(const char *p){return files.count(p);}
  bool remove(const char *p){return files.erase(p);}
  File open(const char *p,const char *mode,bool=false){
    File f; if(*mode=='r'&&!exists(p))return f;
    f.m=&files;f.path=p;f.budget=&budget; if(*mode=='w')files[p]=""; return f;}
};
struct Nvs {
  Map keys; unsigned writes=0; bool full=false;
  bool isKey(const char *k){return keys.count(k);}
  size_t getBytesLength(const char *k){return keys[k].size();}
  size_t getBytes(const char *k,void *p,size_t n){auto &d=keys[k];if(d.size()>n)return 0;memcpy(p,d.data(),d.size());return d.size();}
  size_t putBytes(const char *k,const void *p,size_t n){if(full)return 0;++writes;keys[k].assign((const char*)p,n);return n;}
};
int main(){
  Disk d; Nvs n;
  assert(vaultSave(d,n)&&!n.writes);
  d.files["/identity/_main.id"]=std::string(96,'K');
  d.files["/prefs.json"]="{\"name\":\"SQ6RT Solar\"}";
  assert(vaultSave(d,n)&&n.writes==2);
  assert(vaultSave(d,n)&&n.writes==2);                 // unchanged: no flash wear
  d.files["/prefs.json"]+=" ";assert(vaultSave(d,n)&&n.writes==3);
  Map good=d.files;
  d.files.clear();assert(vaultRestore(d,n)==2&&d.files==good); // formatted disk
  d.files["/prefs.json"]="newer";assert(!vaultRestore(d,n)&&d.files["/prefs.json"]=="newer");
  d.files.clear();d.budget=10;assert(!vaultRestore(d,n)&&d.files.empty()); // no half-written files
  d.budget=-1;
  d.files["/identity/_main.id"]="short";assert(!vaultSave(d,n)&&n.keys["id"].size()==96);
  d.files.clear();d.files["/s_contacts"]=std::string(4000,'a');assert(!vaultSave(d,n)&&!n.isKey("acl"));
  n.full=true;d.files["/s_contacts"]="a";assert(!vaultSave(d,n));
  int r[3]={50,-50,50};migrateR100(r);assert(r[0]==100&&r[1]==-100&&r[2]==100);
  migrateR100(r);assert(r[0]==100&&r[1]==-100);
  int c[3]={100,47,10};migrateR100(c);assert(c[0]==100&&c[1]==47&&c[2]==10);
  Rail x;x.update(5000,1000<<3,1000,100);assert(fabsf(x.ma-400)<.01f); // 40 mV on R100
  puts("PASS vault copy, unchanged data not rewritten, restore after format, newer file kept, partial write removed, R050 to R100 once");
}
