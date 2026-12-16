from pathlib import Path
import tempfile,subprocess
root=Path(__file__).resolve().parents[1]
src=(root/'examples/simple_repeater/MyMesh.cpp').read_text()
check=src[src.index('  const bool home = client->permissions'):src.index('#else',src.index('  const bool home = client->permissions'))]
cond=src.split('} else if (type == PAYLOAD_TYPE_TXT_MSG && ')[1].split(') {')[0]
action=src[src.index('        const char *action = strlen(command)'):src.index('      int text_len = strlen(reply);',src.index('        const char *action = strlen(command)'))].replace('#endif','').rstrip()[:-1]
test=r'''
#include "HomeWifi.h"
#include <cassert>
#include <cstdio>
#define SQ6RT_SERVICE
struct Client { unsigned permissions; bool isAdmin() const { return (permissions&3)==3; }};
int route;
bool serviceAdmin(const char* cmd,char*reply){route=1;return true;}
void probeHome(Client*,int,char*){route=2;}
void handleCommand(int,const char*,char*){route=3;}
void run(Client* client,const char*command){
 int secret=0,sender_timestamp=0;char reply[200];unsigned len=strlen(command)+5;
 route=0;
'''+check+' if (!('+cond+'))return;\n'+action+r'''
}
int main(){
 for(unsigned i=0;i<256;i++){
  Client c{i};
  for(auto cmd:{"svc wifi","svc status","01|svc wifi","03|svc status","svc restart","svc keys","svc setup","svc off","svc wifi ","svc ota abort","svc ping","setperm","get radio","svc both","svc webreset","00|svc keys"}){
   run(&c,cmd);
   const char *x=cmd[2]=='|'?cmd+3:cmd;
   bool ok=!strcmp(x,"svc wifi")||!strcmp(x,"svc status");
   if(c.isAdmin())assert(route==2||route==3);
   else assert(route==int(i==65 && ok));
  }
 }
 puts("PASS 256 permission values, home WiFi/status, prefixes and admin dispatch");
}
'''
with tempfile.TemporaryDirectory() as d:
 exe=Path(d)/'test'
 subprocess.run(['g++','-std=c++11','-include','initializer_list','-Ivariants/sq6rt','-x','c++','-','-o',exe],input=test,text=True,check=True,cwd=root)
 subprocess.run([exe],check=True)
