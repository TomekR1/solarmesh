from pathlib import Path
import tempfile,subprocess
root=Path(__file__).resolve().parents[1]
src=(root/'examples/simple_repeater/MyMesh.cpp').read_text()
method=src[src.index('int MyMesh::webRoles'):].split('#endif')[0]
code=r'''
#include <memory>
#include <string>
#include <cstring>
#include <cstdint>
#include <cstdio>
#include <cassert>
#include "HomeWifi.h"
#define SQ6RT_SERVICE
#define MAX_PATH_SIZE 64
#define PUB_KEY_SIZE 32
struct File {
 FILE* f;
 explicit File(FILE* p):f(p){}
 File(File&& x):f(x.f){x.f=nullptr;}
 operator bool() const{return f!=nullptr;}
 void close(){if(f)fclose(f);f=nullptr;}
 ~File(){close();}
 size_t read(void*p,size_t n){return fread(p,1,n,f);}
 size_t write(void*p,size_t n){return fwrite(p,1,n,f);}
 long size(){fseek(f,0,SEEK_END);return ftell(f);}
};
struct FILESYSTEM{
 bool fail=false;
 File open(const char*p,const char*m="r",bool b=false){return File(fopen(p+1,m));}
 bool exists(const char*p){return bool(open(p));}
 bool remove(const char*p){return !::remove(p+1);}
 bool rename(const char*a,const char*b){return !(fail&&!strcmp(a,"/acl.new"))&&!::rename(a+1,b+1);}
};
namespace mesh{
struct Identity{
 uint8_t pub_key[32]={};
 Identity()=default;
 Identity(const uint8_t*p){memcpy(pub_key,p,32);}
 bool matches(const Identity& i)const{return !memcmp(pub_key,i.pub_key,32);}
};
struct LocalIdentity:Identity{
 void calcSharedSecret(uint8_t*d,const uint8_t*k)const{memcpy(d,k,32);}
};
struct Utils{
 static bool fromHex(uint8_t*d,int n,const char*p){for(int i=0;i<n;i++)sscanf(p+i*2,"%2hhx",d+i);return true;}
 static void toHex(char*d,const uint8_t*k,int n){for(int i=0;i<n;i++)snprintf(d+2*i,3,"%02x",k[i]);}
};
}
struct String:std::string{
 using std::string::string;
 using std::string::operator+=;
 String(const std::string&s):std::string(s){}
 bool reserve(size_t n){std::string::reserve(n);return true;}
 void operator+=(unsigned x){append(std::to_string(x));}
};
#include "ClientACL.cpp"
struct MyMesh{
 ClientACL acl; mesh::LocalIdentity self_id;
 FILESYSTEM fs; FILESYSTEM* _fs=&fs; int dirty_contacts_expiry=0;
 int webRoles(const String&,String&);
 MyMesh(){acl.load(_fs,self_id);}
};
'''+method+r'''
int main(){
 MyMesh m;String out;
 std::string a(64,'a'),b(64,'b');
 assert(m.webRoles("W"+a,out)==200&&out=="65 "+a+"\n");
 out.clear();assert(m.webRoles("A"+b,out)==200&&out=="65 "+a+"\n3 "+b+"\n");
 MyMesh boot;out.clear();assert(boot.webRoles("list",out)==200&&out=="65 "+a+"\n3 "+b+"\n");
 boot.fs.fail=true;assert(boot.webRoles("D"+a,out)==507);
 MyMesh recovered;out.clear();assert(recovered.webRoles("list",out)==200&&out=="65 "+a+"\n3 "+b+"\n");
 out.clear();assert(recovered.webRoles("D"+b,out)==200&&out=="65 "+a+"\n");
 out.clear();assert(recovered.webRoles("A"+a,out)==200&&out=="3 "+a+"\n");
 puts("PASS role storage, reboot, failed rename recovery, removal and promotion");
}
'''
with tempfile.TemporaryDirectory() as d:
 p=Path(d)
 for f in ['ClientACL.h','ClientACL.cpp']:
  s=(root/'src/helpers'/f).read_text()
  (p/f).write_text('\n'.join(l for l in s.splitlines() if not l.startswith('#include <')))
 subprocess.run(['g++','-std=c++14','-I'+str(root/'variants/sq6rt'),'-x','c++','-','-o','test'],input=code,text=True,cwd=d,check=True)
 subprocess.run(['./test'],cwd=d,check=True)
