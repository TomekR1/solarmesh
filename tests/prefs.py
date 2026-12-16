"""Cut the power after every single flash operation of the production savePrefs()."""
import subprocess,tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
cli=(root/'src/helpers/CommonCLI.cpp').read_text()
roof=(root/'variants/sq6rt/Roof.cpp').read_text()
a=cli.index('#ifdef SQ6RT_SERVICE\n  // A power cut'); body=cli[a:cli.index('#endif',a)+6]
b=roof.index('void restoreIfPending() {'); restore=roof[b:roof.index('#include <Wire.h>',b)]
code=r'''
#include <cassert>
#include <cstdio>
#include <map>
#include <string>
#define SQ6RT_SERVICE
struct Cut{};
std::map<std::string,std::string> disk; int steps=-1;
void op(){if(steps==0)throw Cut();if(steps>0)--steps;}
struct File{std::string p;bool ok=false;
 operator bool(){return ok;} size_t size(){return disk[p].size();} void close(){}};
struct FILESYSTEM{
 bool exists(const char*p){return disk.count(p);}
 bool remove(const char*p){op();return disk.erase(p);}
 bool rename(const char*a,const char*b){op();if(!disk.count(a)||disk.count(b))return false;disk[b]=disk[a];disk.erase(a);return true;}
 File open(const char*p,const char*m,bool=false){File f;f.p=p;if(*m=='r'){f.ok=exists(p);return f;}op();disk[p]="";f.ok=true;return f;}
}SPIFFS;
std::string wanted;
struct Prefs{bool saveSerial(File&f){for(char c:wanted){op();disk[f.p]+=c;}return true;}}prefs,*_prefs=&prefs;
'''+restore+'\nbool save(FILESYSTEM*fs){\n'+body+r'''
 return false;}
int main(){
 const std::string one="{\"pw\":\"first-password\"}",two="{\"pw\":\"second-password\"}";
 unsigned cuts=0;bool done=false;
 for(int i=0;!done;i++){
  disk.clear();steps=-1;wanted=one;assert(save(&SPIFFS));wanted=two;assert(save(&SPIFFS));wanted=one;
  steps=i;
  try{assert(save(&SPIFFS));done=true;}catch(Cut&){++cuts;}
  steps=-1;restoreIfPending();
  assert(disk["/prefs.json"]==(done?one:two)||disk["/prefs.json"]==one);
 }
 assert(cuts>20);
 printf("PASS settings survive a power cut at each of %u flash steps\n",cuts);
}
'''
with tempfile.TemporaryDirectory() as d:
    exe=Path(d)/'prefs'
    subprocess.run(['g++','-std=c++11','-x','c++','-','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe],check=True)
