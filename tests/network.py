"""Production network(): which credentials become the spare ones."""
import subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
s=(root/'variants/sq6rt/Manage.cpp').read_text()
def part(a,b):return s[s.index(a):s.index(b,s.index(a))]
code=r'''
#include <cassert>
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <map>
#include <string>
struct Network { char ssid[33]; char password[64]; };
std::map<std::string,std::string> nvs;
struct Preferences{bool begin(const char*,bool=false){return true;}
 size_t getBytes(const char*k,void*p,size_t n){if(!nvs.count(k))return 0;memcpy(p,nvs[k].data(),n);return n;}
 size_t putBytes(const char*k,const void*p,size_t n){nvs[k].assign((const char*)p,n);return n;}};
bool sta=true;uint32_t webIP=1;uint8_t netSlot=0;bool station(){return sta;}
'''+part('bool network(const char *data','// Keep the service window')+r'''
std::string pw(const char*k){return nvs.count(k)?((Network*)nvs[k].data())->password:"";}
int main(){
 char r[150];
 sta=false;webIP=5;assert(network("home|good-pass",r)&&pw("network2").empty());
 sta=true;assert(network("home|typo-one",r)&&pw("network")=="typo-one"&&pw("network2")=="good-pass");
 netSlot=1;assert(network("home|typo-two",r)&&pw("network2")=="good-pass"&&!netSlot);   // running on the spare
 sta=false;assert(network("home|typo-three",r)&&pw("network2")=="good-pass");            // own AP
 sta=true;webIP=0;assert(network("home|typo-four",r)&&pw("network2")=="good-pass");      // not connected
 webIP=7;assert(network("new|final-pass",r)&&pw("network2")=="typo-four");
 assert(network("new|final-pass",r)&&pw("network2")=="typo-four");                       // same data again
 assert(!network("x|short",r)&&!network("nopipe",r)&&pw("network")=="final-pass");
 puts("PASS spare network survives repeated typing errors and changes only for a connected one");
}
'''
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'net'
    subprocess.run(['g++','-std=c++11','-x','c++','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
