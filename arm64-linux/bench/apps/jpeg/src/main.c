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

    size_t *tree=zeros((131072)*sizeof(size_t));
    int64_t *qt=zeros((64)*sizeof(int64_t));
    size_t *zig=zeros((64)*sizeof(size_t));
    int64_t *basis=zeros((64)*sizeof(int64_t));
    zig[0]=0; basis[0]=5793;
    zig[1]=1; basis[1]=8035;
    zig[2]=8; basis[2]=7568;
    zig[3]=16; basis[3]=6811;
    zig[4]=9; basis[4]=5793;
    zig[5]=2; basis[5]=4551;
    zig[6]=3; basis[6]=3135;
    zig[7]=10; basis[7]=1598;
    zig[8]=17; basis[8]=5793;
    zig[9]=24; basis[9]=6811;
    zig[10]=32; basis[10]=3135;
    zig[11]=25; basis[11]=-1598;
    zig[12]=18; basis[12]=-5793;
    zig[13]=11; basis[13]=-8035;
    zig[14]=4; basis[14]=-7568;
    zig[15]=5; basis[15]=-4551;
    zig[16]=12; basis[16]=5793;
    zig[17]=19; basis[17]=4551;
    zig[18]=26; basis[18]=-3135;
    zig[19]=33; basis[19]=-8035;
    zig[20]=40; basis[20]=-5793;
    zig[21]=48; basis[21]=1598;
    zig[22]=41; basis[22]=7568;
    zig[23]=34; basis[23]=6811;
    zig[24]=27; basis[24]=5793;
    zig[25]=20; basis[25]=1598;
    zig[26]=13; basis[26]=-7568;
    zig[27]=6; basis[27]=-4551;
    zig[28]=7; basis[28]=5793;
    zig[29]=14; basis[29]=6811;
    zig[30]=21; basis[30]=-3135;
    zig[31]=28; basis[31]=-8035;
    zig[32]=35; basis[32]=5793;
    zig[33]=42; basis[33]=-1598;
    zig[34]=49; basis[34]=-7568;
    zig[35]=56; basis[35]=4551;
    zig[36]=57; basis[36]=5793;
    zig[37]=50; basis[37]=-6811;
    zig[38]=43; basis[38]=-3135;
    zig[39]=36; basis[39]=8035;
    zig[40]=29; basis[40]=5793;
    zig[41]=22; basis[41]=-4551;
    zig[42]=15; basis[42]=-3135;
    zig[43]=23; basis[43]=8035;
    zig[44]=30; basis[44]=-5793;
    zig[45]=37; basis[45]=-1598;
    zig[46]=44; basis[46]=7568;
    zig[47]=51; basis[47]=-6811;
    zig[48]=58; basis[48]=5793;
    zig[49]=59; basis[49]=-6811;
    zig[50]=52; basis[50]=3135;
    zig[51]=45; basis[51]=1598;
    zig[52]=38; basis[52]=-5793;
    zig[53]=31; basis[53]=8035;
    zig[54]=39; basis[54]=-7568;
    zig[55]=46; basis[55]=4551;
    zig[56]=53; basis[56]=5793;
    zig[57]=60; basis[57]=-8035;
    zig[58]=61; basis[58]=7568;
    zig[59]=54; basis[59]=-6811;
    zig[60]=47; basis[60]=5793;
    zig[61]=55; basis[61]=-4551;
    zig[62]=62; basis[62]=3135;
    zig[63]=63; basis[63]=-1598;

    size_t p = 2;
    size_t w = 0;
    size_t h = 0;
    check(a[0]==255 && a[1]==216);
    while (p<len) {
        check(a[p]==255);
        uint8_t mark = a[p+1]; p+=2;
        size_t stop = p+S(a[p])*256+S(a[p+1]); p+=2;
        if (mark==192) {
            check(a[p]==8 && a[p+5]==1);
            h=S(a[p+1])*256+S(a[p+2]); w=S(a[p+3])*256+S(a[p+4]);
        }
        if (mark==219) {
            check(a[p]==0);
            for(size_t i=0; i<(64); i++){ qt[i]=L(a[p+1+i]); }
        }
        if (mark==196) {
            while (p<stop) {
                size_t base = S(a[p])*4096;
                size_t cnt = p; p+=17;
                size_t code = 0;
                for(size_t l=1; l<(17); l++){
                    code*=2;
                    size_t span = 1<<(16-l);
                    for(size_t j=0; j<(S(a[cnt+l])); j++){
                        size_t startidx = base+code*span;
                        for(size_t i=0; i<(span); i++){ tree[startidx+i]=l*256+S(a[p]); }
                        p+=1; code+=1;
                    }
                }
            }
        }
        p=stop;
        if (mark==218) { break; }
    }
    check(w>0 && h>0 && w%8==0 && h%8==0);
    uint8_t *data=zeros((len+8)*sizeof(uint8_t));
    size_t pos = 0;
    while (p<len) {
        uint8_t c = a[p]; p+=1;
        if (c==255) {
            if (a[p]==217) { break; }
            check(a[p]==0); p+=1;
        }
        data[pos]=c; pos+=1;
    }
    size_t used = w*h;
    uint8_t *out=zeros((used)*sizeof(uint8_t));
    int64_t *blk=zeros((64)*sizeof(int64_t));
    int64_t *buf2=zeros((64)*sizeof(int64_t));
    size_t bit = 0;
    int64_t prev = 0;
    for(size_t by=0; by<(h/8); by++){
        for(size_t bx=0; bx<(w/8); bx++){
            for(size_t j=0; j<(64); j++){ blk[j]=0; }
            size_t z = 0;
            while (z<64) {
                size_t at = bit/8;
                size_t win = S(data[at])*65536+S(data[at+1])*256+S(data[at+2]);
                size_t idx = (win>>(8-bit%8))&65535;
                if (z>0) { idx+=65536; }
                size_t entry = tree[idx];
                check(entry>0); bit+=entry/256;
                size_t sym = entry%256;
                if (z>0 && sym==0) { break; }
                size_t bits = sym%16;
                int64_t v = 0;
                if (bits>0) {
                    size_t q = bit/8;
                    size_t t = S(data[q])*65536+S(data[q+1])*256+S(data[q+2]);
                    size_t span = 1<<bits;
                    size_t val = (t>>(24-bit%8-bits))&(span-1);
                    v=L(val);
                    if (val<span/2) { v=v+1-L(span); }
                    bit+=bits;
                }
                if (z==0) { prev+=v; v=prev; }
                z+=sym/16; blk[zig[z]]=v*qt[z]; z+=1;
            }
            for(size_t y=0; y<(8); y++){
                for(size_t x=0; x<(8); x++){
                    int64_t acc = 0;
                    for(size_t j=0; j<(8); j++){ acc+=blk[y*8+j]*basis[x*8+j]; }
                    buf2[y*8+x]=acc;
                }
            }
            for(size_t y=0; y<(8); y++){
                for(size_t x=0; x<(8); x++){
                    int64_t acc = 0;
                    for(size_t j=0; j<(8); j++){ acc+=buf2[j*8+x]*basis[y*8+j]; }
                    int64_t pix = ((acc+134217728)>>28)+128;
                    if (pix<0) { pix=0; }
                    if (pix>255) { pix=255; }
                    out[(by*8+y)*w+bx*8+x]=B(pix);
                }
            }
        }
    }

    report(start);
    emit(out,used*sizeof(uint8_t));return 0;
}
