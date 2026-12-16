#pragma once
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
// Flight recorder: rows wait in RAM and are appended to a text file. The full
// file becomes the old one, so between one and two file sizes are kept.
class FlightLog {
  static constexpr unsigned slots=12;
  char rows[slots][200];
  unsigned first=0,count=0,hourRows=0;
  uint32_t hourAt=0;
 public:
  unsigned skipped=0;
  static constexpr unsigned hourLimit=60;
  bool waiting() const {return count;}
  // Frequent faults must not wear the flash out: 60 ordinary rows an hour.
  bool add(bool always,uint32_t now,uint32_t epoch,const char *text,...) {
    if (now-hourAt>=3600000u) {hourAt=now;hourRows=0;}
    if ((!always && hourRows>=hourLimit) || count==slots) {++skipped;return false;}
    ++hourRows;
    char *row=rows[(first+count)%slots];
    int n=snprintf(row,40,"%lu|%lu.%03lu|",(unsigned long)epoch,(unsigned long)(now/1000),(unsigned long)(now%1000));
    va_list args;va_start(args,text);
    vsnprintf(row+n,sizeof(rows[0])-n-1,text,args);
    va_end(args);
    for (char *p=row;*p;p++) if (*p=='\n' || *p=='\r') *p=' ';
    strcat(row,"\n");
    ++count;
    return true;
  }
  bool flush(const char *current,const char *old,long limit) {
    FILE *fp=fopen(current,"ab");
    if (!fp) return false;
    fseek(fp,0,SEEK_END);
    if (ftell(fp)>=limit) {
      fclose(fp);
      remove(old);
      if (rename(current,old)) remove(current);
      fp=fopen(current,"ab");
      if (!fp) return false;
    }
    bool ok=true;
    while (count && ok) {
      const char *row=rows[first];
      ok=fputs(row,fp)>=0;
      if (ok) {first=(first+1)%slots;--count;}
    }
    return fclose(fp)==0 && ok;
  }
};
