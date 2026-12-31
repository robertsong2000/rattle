// This program is for the fixed, generated fixtures, not general-purpose parsing.
#define _POSIX_C_SOURCE 200809L
#include <stdint.h>
#include <inttypes.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#if __BYTE_ORDER__ != __ORDER_LITTLE_ENDIAN__
#error Little-endian target required
#endif
_Static_assert(sizeof(float)==4 && sizeof(size_t)==8, "expected AArch64 data model");

static void check(bool ok) { if (!ok) exit(2); }
static void *alloc_bytes(size_t n) {
    void *a=malloc(n?n:1);
    check(a!=NULL);
    return a;
}
static void *zeros(size_t n) {
    // Same zeroed allocation semantics as vec![0; n]. Do not force
    // the OS to back every page before the timer begins.
    void *a=calloc(n?n:1,1);
    check(a!=NULL);
    __asm__ volatile("" : : "r"(a) : "memory");
    return a;
}
static uint64_t now(void) {
    struct timespec t;
    check(!clock_gettime(CLOCK_MONOTONIC,&t));
    return (uint64_t)t.tv_sec*1000000000u+(uint64_t)t.tv_nsec;
}
static void report(uint64_t start) {
    uint64_t elapsed=now()-start;
    fprintf(stderr,"%" PRIu64 "\n",elapsed);
}
static void emit(const void *p,size_t n) { if(n) check(fwrite(p,1,n,stdout)==n); }

#include <math.h>
#define I(x) ((int32_t)(x))
#define U(x) ((uint32_t)(x))
#define B(x) ((uint8_t)(x))
#define S(x) ((size_t)(x))
#define Q(x) ((int8_t)(x))
#define D(x) ((double)(x))
#define F(x) ((float)(x))
#define L(x) ((int64_t)(x))
// Benchmark harness for the fixed, trusted inputs in stage/data only.

int main(void){
    uint8_t *buf=alloc_bytes(32*1024*1024);
    size_t size=fread(buf,1,32*1024*1024,stdin);check(size>0 && size<32*1024*1024);
    size_t len=size/sizeof(uint8_t); uint8_t *a=(uint8_t*)buf;
    uint64_t start=now();

    size_t *base=zeros((29)*sizeof(size_t));
    base[0]=3;
    base[1]=4;
    base[2]=5;
    base[3]=6;
    base[4]=7;
    base[5]=8;
    base[6]=9;
    base[7]=10;
    base[8]=11;
    base[9]=13;
    base[10]=15;
    base[11]=17;
    base[12]=19;
    base[13]=23;
    base[14]=27;
    base[15]=31;
    base[16]=35;
    base[17]=43;
    base[18]=51;
    base[19]=59;
    base[20]=67;
    base[21]=83;
    base[22]=99;
    base[23]=115;
    base[24]=131;
    base[25]=163;
    base[26]=195;
    base[27]=227;
    base[28]=258;

    size_t *lookup=zeros((512)*sizeof(size_t));
    for(size_t i=0; i<(288); i++){
        size_t code = 0;
        size_t width = 8;
        if (i<144) { code=48+i; } else if (i<256) { code=i+256; width=9; } else if (i<280) { code=i-256; width=7; } else { code=i-88; }
        size_t rev = 0;
        for(size_t j=0; j<(width); j++){ rev=2*rev+code%2; code/=2; }
        while (rev<512) { lookup[rev]=i+512*width; rev+=1<<width; }
    }
    size_t w = S(a[18])*256+S(a[19]);
    size_t h = S(a[22])*256+S(a[23]);
    check(a[24]==8 && a[25]==0 && a[37]==73);
    size_t n = (w+1)*h;
    uint8_t *data=zeros((n)*sizeof(uint8_t));
    size_t bit = 344;
    size_t pos = 0;
    size_t last = 0;
    while (last==0) {
        size_t tag = (((S(a[bit/8])+256*S(a[bit/8+1])+65536*S(a[bit/8+2]))>>(bit%8))&(7)); bit+=3; last=tag%2;
        if (tag/2==0) {
            size_t p = (bit+7)/8;
            size_t count = S(a[p])+256*S(a[p+1]);
            for(size_t i=0; i<(count); i++){ data[pos+i]=a[p+4+i]; }
            pos+=count; bit=(p+4+count)*8;
        } else {
            check(tag/2==1);
            while (bit<len*8) {
                size_t pair = lookup[(((S(a[bit/8])+256*S(a[bit/8+1])+65536*S(a[bit/8+2]))>>(bit%8))&(511))]; bit+=pair/512;
                size_t sym = pair%512;
                if (sym<256) { data[pos]=B(sym); pos+=1; }
                else if (sym==256) { break; }
                else {
                    size_t id = sym-257;
                    size_t count = base[id];
                    if (id>=8 && id<28) {
                        size_t eb = id/4-1;
                        count+=(((S(a[bit/8])+256*S(a[bit/8+1])+65536*S(a[bit/8+2]))>>(bit%8))&((1<<eb)-1)); bit+=eb;
                    }
                    size_t v = (((S(a[bit/8])+256*S(a[bit/8+1])+65536*S(a[bit/8+2]))>>(bit%8))&(31)); bit+=5;
                    size_t d = 0;
                    for(size_t j=0; j<(5); j++){ d=2*d+v%2; v/=2; }
                    size_t dist = d+1;
                    if (d>=4) {
                        size_t eb = d/2-1;
                        dist=((2+d%2)<<eb)+1+(((S(a[bit/8])+256*S(a[bit/8+1])+65536*S(a[bit/8+2]))>>(bit%8))&((1<<eb)-1)); bit+=eb;
                    }
                    check(dist<=pos);
                    for(size_t i=0; i<(count); i++){ data[pos]=data[pos-dist]; pos+=1; }
                }
            }
        }
    }
    check(pos==n);
    size_t blocks = (n+65534)/65535;
    size_t plen = 6+5*blocks+n;
    size_t used = 57+plen;
    uint8_t *out=zeros((used)*sizeof(uint8_t));
    for(size_t i=0; i<(33); i++){ out[i]=a[i]; }
    for(size_t i=0; i<(4); i++){ out[33+i]=B((plen>>(24-i*8))&255); out[37+i]=a[37+i]; }
    for(size_t i=0; i<(12); i++){ out[used-12+i]=a[len-12+i]; }
    out[41]=120; out[42]=1;
    for(size_t y=0; y<(h); y++){
        size_t p = y*(w+1);
        uint8_t filter = data[p]; data[p]=1;
        int32_t left = 0;
        int32_t diag = 0;
        for(size_t x=1; x<(w+1); x++){
            int32_t up = 0;
            if (y!=0) { up=I(data[p+x-w-1]); }
            int32_t pred = 0;
            if (filter==1) { pred=left; }
            if (filter==2) { pred=up; }
            if (filter==3) { pred=(left+up)/2; }
            if (filter==4) {
                int32_t da = up-diag;
                int32_t db = left-diag;
                int32_t dc = da+db;
                if (da<0) { da=0-da; }
                if (db<0) { db=0-db; }
                if (dc<0) { dc=0-dc; }
                if (da<=db && da<=dc) { pred=left; } else if (db<=dc) { pred=up; } else { pred=diag; }
            }
            left=(I(data[p+x])+pred)&255;
            data[p+x]=B(left); diag=up;
        }
    }
    for(size_t y=0; y<(h); y++){
        size_t p = y*(w+1);
        int32_t left = 0;
        for(size_t x=1; x<(w+1); x++){
            int32_t val = I(data[p+x]);
            data[p+x]=B((256+val-left)&255); left=val;
        }
    }
    size_t s = 1;
    size_t t = 0;
    size_t q = 43;
    for(size_t j=0; j<(blocks); j++){
        size_t count = n-j*65535;
        if (count>65535) { count=65535; } else { out[q]=1; }
        out[q+1]=B(count%256); out[q+2]=B(count/256);
        out[q+3]=255-out[q+1]; out[q+4]=255-out[q+2]; q+=5;
        for(size_t i=0; i<(count); i++){
            uint8_t val = data[j*65535+i];
            out[q]=val; q+=1;
            s=(s+S(val))%65521; t=(t+s)%65521;
        }
    }
    out[q]=B(t/256); out[q+1]=B(t%256); out[q+2]=B(s/256); out[q+3]=B(s%256); q+=4;
    uint32_t *tab=zeros((256)*sizeof(uint32_t));
    for(size_t i=0; i<(256); i++){
        uint32_t val = U(i);
        for(size_t j=0; j<(8); j++){
            if (val%2==1) { val=(val>>1)^3988292384; } else { val=val>>1; }
        }
        tab[i]=val;
    }
    uint32_t crc = 4294967295;
    for(size_t i=37; i<(q); i++){ crc=(crc>>8)^tab[S((crc^U(out[i]))&255)]; }
    crc=crc^4294967295;
    for(size_t i=0; i<(4); i++){ out[q+i]=B((crc>>(24-i*8))&255); }

    report(start);
    emit(out,used*sizeof(uint8_t));return 0;
}
