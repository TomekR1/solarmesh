"""Run firmware upload state machine with fake IDF slots and OpenSSL hash adapter."""
import pathlib,subprocess,tempfile,sys
base=pathlib.Path(__file__).resolve().parents[1]
s=(base/'variants/sq6rt/Manage.cpp').read_text()
route=s.split('web.on("/ota/start",HTTP_POST,[](){')[1].split('  });')[0]
body=s[s.index('struct FirmwareUpload'):s.index('void status(char *reply)')]
code=r'''
#include <string>
#include <fstream>
#include <vector>
#include <cassert>
#include <cstring>
#include <openssl/sha.h>
#include <openssl/evp.h>
using namespace std;
struct String: string {
 using string::string;
 using string::operator=;
 String(unsigned long n):string(to_string(n)){}
 String(unsigned int n):string(to_string(n)){}
 long toInt()const{return stol(*this);}
 bool isEmpty() const{return empty();}
};
using esp_ota_handle_t=int;
using esp_err_t=int;
using mbedtls_sha256_context=SHA256_CTX;
struct esp_partition_t {size_t size;};
enum {ESP_OK=0,ESP_ERR_INVALID_ARG,ESP_ERR_INVALID_SIZE,ESP_ERR_INVALID_STATE,ESP_ERR_INVALID_CRC,OTA_WITH_SEQUENTIAL_WRITES};
static int switched=0,begun=0;
bool persist=true;bool saveResume(){return persist;}void removeResume(){}
vector<uint8_t> flash;
uint32_t millis(){return 100;}
int esp_ota_begin(const esp_partition_t*,int,int* h){begun++;*h=1;flash.clear();return 0;}
int esp_ota_write(int,const uint8_t* b,size_t n){flash.insert(flash.end(),b,b+n);return 0;}
int esp_ota_end(int){return 0;}
int esp_ota_set_boot_partition(const esp_partition_t*){++switched;return 0;}
void esp_ota_abort(int){}
void mbedtls_sha256_init(SHA256_CTX*){}
void mbedtls_sha256_free(SHA256_CTX*){}
void mbedtls_sha256_starts_ret(SHA256_CTX* h,int){SHA256_Init(h);}
void mbedtls_sha256_update_ret(SHA256_CTX* h,uint8_t* b,size_t n){SHA256_Update(h,b,n);}
void mbedtls_sha256_finish_ret(SHA256_CTX* h,uint8_t* b){SHA256_Final(b,h);}
int mbedtls_base64_decode(uint8_t* b,size_t cap,size_t* n,const uint8_t* s,size_t len){
 int m=EVP_DecodeBlock(b,s,len);if(m<0)return -1;
 while(len && s[len-1]=='='){--len;--m;} *n=m;return 0;
}
String encode(const uint8_t* b,size_t n){
 unsigned char t[2050];int len=EVP_EncodeBlock(t,b,n);return String((char*)t,len);
}
'''+body+r'''
unsigned started,rebootAt;
bool scanning,verified,pending;
bool allowed(){return verified;}
bool roofPending(){return pending;}
unsigned esp_random(){return 12;}
constexpr size_t capacity=CONFIG_IDF_FIRMWARE_CHIP_ID==9?0x640000:0x140000;
esp_partition_t target{capacity};
auto esp_ota_get_running_partition()->esp_partition_t*{return nullptr;}
auto esp_ota_get_next_update_partition(void*)->esp_partition_t*{return &target;}
struct Server {
 String hash,len;
 int status;
 String arg(const char* key){return !strcmp(key,"plain")?hash:len;}
 void send(int n,const char* type="",string reply=""){status=n;}
}web;
void beginUpload(){'''+route+r'''}
int main(int argc,char** argv){
 web.hash=argv[2];web.len="1300000";
 beginUpload();assert(!ota.active());
 verified=true;pending=true;beginUpload();assert(web.status==409&&!ota.active());
 pending=false;web.len=to_string(capacity+1).c_str();beginUpload();assert(web.status==400&&!ota.active());
 web.len="1300000";beginUpload();assert(web.status==200&&ota.session==13&&ota.expected==argv[2]);
 ota.offset=1536;beginUpload();assert(web.status==200&&ota.offset==1536);
 web.hash=string(64,'b');beginUpload();assert(web.status==409&&ota.offset==1536);
 web.hash="bad";beginUpload();assert(web.status==400);
 puts("PASS: authenticated OTA start, pending boot, slot limit, resume and conflicting image");

 ifstream f(argv[1],ios::binary);
 vector<uint8_t> image((istreambuf_iterator<char>(f)),istreambuf_iterator<char>());
 esp_partition_t slot{capacity};
 assert(image.size()>=288 && image.size()<=capacity && image[12]==CONFIG_IDF_FIRMWARE_CHIP_ID);
 auto start=[&](){ota.clear();ota.slot=&slot;ota.expected=argv[2];ota.total=image.size();};
 start();assert(!ota.finish());
 auto bad=image;bad[32]=0;assert(!ota.append(encode(bad.data(),1536)));assert(!begun);
 bad=image;bad[12]=CONFIG_IDF_FIRMWARE_CHIP_ID==9?5:9;assert(!ota.append(encode(bad.data(),1536)));assert(!begun);
 assert(!ota.append(encode(image.data(),1024)));
 start();assert(ota.append(encode(image.data(),1536)));assert(!ota.finish());assert(!switched);
 for(int i=-1;i<2;i++){
   persist=i>=0;
   start();
   if(!i) ota.expected[0]^=1;
   while(ota.offset<image.size()){
     size_t n=min(size_t(1536),image.size()-ota.offset);
     assert(ota.append(encode(image.data()+ota.offset,n)));
   }
   assert(flash==image);
   assert(ota.finish()==(i>0));
   assert(switched==(i>0));
 }
 puts("PASS: firmware upload, chip and application descriptor, partial data, abort, image SHA-256, boot slot only after correct digest");
}
'''
import hashlib
# Optional S3 run with the SQ6RT_S3_E22P application as the argument.
s3=len(sys.argv)>1
app=pathlib.Path(sys.argv[1]) if s3 else base/'.pio/build/SQ6RT_C3_E22P/firmware.bin'
with tempfile.TemporaryDirectory() as d:
    exe=pathlib.Path(d)/'ota'
    subprocess.run(['g++','-std=c++11',f'-DCONFIG_IDF_FIRMWARE_CHIP_ID={9 if s3 else 5}','-Wno-deprecated-declarations','-x','c++','-','-lcrypto','-o',exe],input=code,text=True,check=True)
    subprocess.run([exe,app,hashlib.sha256(app.read_bytes()).hexdigest()],check=True)
