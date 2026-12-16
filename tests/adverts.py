"""Run MeshCore advert encoder/decoder and SQ6RT neighbour handling on the host."""
from pathlib import Path
import tempfile
import subprocess

root = Path(__file__).resolve().parents[1]
src = (root / "variants/sq6rt/Roof.cpp").read_text()
advert = (root / "src/helpers/AdvertDataHelpers.cpp").read_text().split("#include <Arduino.h>")[0]
code = r"""
#include <cassert>
#include <cstring>
#include <cstdio>
#include <cstdint>
unsigned now=0;
unsigned millis(){return now;}
namespace mesh { namespace Utils {
void toHex(char *dst,const uint8_t *key,int n){
 for(int i=0;i<n;++i)sprintf(dst+i*2,"%02X",key[i]);
}
}}
""" + advert + src[src.index("struct Peer {"):src.index("struct Journal")] + src[src.index("void roofNeighbour("):src.index("void MyMesh::probeHome")] + r"""
int main(){
 uint8_t id[4]={1,2,3,4},buf[MAX_ADVERT_DATA_SIZE];
 AdvertDataBuilder builder(ADV_TYPE_REPEATER,"Node",-10.125,17.625);
 builder.setFeat1(1);builder.setFeat2(2);
 auto len=builder.encodeTo(buf);
 AdvertDataParser a(buf,len);
 assert(a.isValid() && a.hasLatLon() && !strcmp("Node",a.getName()));
 assert(a.getIntLat()==-10125000 && a.getIntLon()==17625000);
 for(int i=0;i<13;i++)assert(!AdvertDataParser(buf,i).isValid());
 assert(!AdvertDataParser(nullptr,0).isValid());
 roofNeighbour(id,a.getName(),-98,4,a.getIntLat(),a.getIntLon());
 Peer *slot=nullptr;
 for(auto &p:peers)if(p.count)slot=&p;
 assert(slot && slot->count==1 && slot->lat==a.getIntLat());
 roofNeighbour(id,"Node",-92,6,0,0);
 assert(slot->count==2 && !slot->lat && !slot->lon);
 roofNeighbour(id,"Node",-92,6,90000001,23000000);
 assert(!slot->lat && !slot->lon);
 for(int i=0;i<60;++i){++now;id[0]=i;roofNeighbour(id,"Node",-88,4,0,1234567);}
 for(auto &p:peers)assert(p.count && p.lon==1234567);
 puts("PASS: MeshCore location, omitted and invalid coordinates, truncated adverts, 50-entry neighbour table");
}
"""
with tempfile.TemporaryDirectory() as td:
    stub = Path(td)/"Mesh.h"
    stub.write_text(next(line for line in (root/"src/MeshCore.h").read_text().splitlines()
                         if line.startswith("#define MAX_ADVERT_DATA_SIZE")))
    exe = Path(td)/"peers"
    subprocess.run(["g++", "-std=c++11", "-I"+td, "-Isrc", "-x", "c++", "-", "-o", exe],
                   cwd=root, input=code, text=True, check=True)
    subprocess.run([exe], check=True)
