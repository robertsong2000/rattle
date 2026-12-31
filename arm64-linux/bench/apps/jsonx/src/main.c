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

    int32_t *out=zeros((len*2)*sizeof(int32_t));
    size_t used = 0;
    size_t *state=zeros((1024)*sizeof(size_t));
    size_t depth = 0;
    size_t i = 0;
    while (i<len) {
        uint8_t c = a[i]; i+=1;
        size_t st = state[depth];
        int32_t tag = 0; int32_t v = 0;
        if (c==32 || c==9 || c==10 || c==13) { tag=0; }
        else if (c==44) {
            check(st==4 || st==6);
            state[depth]=st+10;
        } else if (c==58) {
            check(st==2);state[depth]=3;
        } else if (c==125) {
            check(depth>0 && (st==1 || st==4)); depth-=1; tag=2;
        } else if (c==93) {
            check(depth>0 && (st==5 || st==6)); depth-=1; tag=4;
        } else {
            if (st==1 || st==14) { check(c==34);state[depth]=2; }
            else if (st==0) { state[depth]=9; }
            else if (st==3) { state[depth]=4; }
            else { check(st==5 || st==16); state[depth]=6; }
            if (c==123) { depth+=1; state[depth]=1; tag=1; }
            else if (c==91) { depth+=1; state[depth]=5; tag=3; }
            else if (c==34) {
                tag=5;
                while (a[i]!=34) {
                    int32_t cp = I(a[i]); i+=1;
                    if (cp==92) {
                        cp=I(a[i]);i+=1;
                        if (cp==117) {
                            int32_t first = 0; size_t again = 1;
                            while (again==1) {
                                again=0; cp=0;
                                for(size_t k=0; k<(4); k++){
                                    int32_t digit = I(a[i]);i+=1;
                                    if (digit>=97 && digit<=102) { digit-=87; }
                                    else if (digit>=65 && digit<=70) { digit-=55; }
                                    else { check(digit>=48 && digit<=57);digit-=48; }
                                    cp=cp*16+digit;
                                }
                                if (first>0) { check(cp>=56320 && cp<57344); cp=65536+(first-55296)*1024+cp-56320; }
                                else if (cp>=55296 && cp<56320) {
                                    check(a[i]==92 && a[i+1]==117);
                                    first=cp; i+=2;again=1;
                                }
                            }
                        } else if (cp==116) { cp=9; } else if (cp==110) { cp=10; }
                        else if (cp==114) { cp=13; } else if (cp==98) { cp=8; }
                        else if (cp==102) { cp=12; } else { check(cp==34 || cp==92 || cp==47); }
                    } else if (cp>=128) {
                        size_t left = 0;
                        if (cp>=240) { left=3;cp=cp&7; } else if (cp>=224) { left=2;cp=cp&15; }
                        else { check(cp>=192);left=1;cp=cp&31; }
                        for(size_t z=0; z<(left); z++){ check(a[i]>=128 && a[i]<192); cp=cp*64+I(a[i])-128;i+=1; }
                    } else { check(cp>=32); }
                    v=(v*31+cp)&16777215;
                }
                i+=1;
            } else if (c==110) { check(a[i]==117 && a[i+1]==108 && a[i+2]==108);tag=7;i+=3; }
            else if (c==116) { check(a[i]==114 && a[i+1]==117 && a[i+2]==101);tag=8;i+=3; }
            else if (c==102) { check(a[i]==97 && a[i+1]==108 && a[i+2]==115 && a[i+3]==101);tag=9;i+=4; }
            else {
                tag=6;size_t startpos = i-1;i=startpos;
                if (a[i]==45) { i+=1; }
                check(a[i]>=48 && a[i]<=57);
                if (a[i]==48) { i+=1; } else { while (i<len && a[i]>=48 && a[i]<=57) { i+=1; } }
                if (i<len && a[i]==46) { i+=1; check(a[i]>=48 && a[i]<=57);while (i<len && a[i]>=48 && a[i]<=57) { i+=1; } }
                if (i<len && (a[i]==101 || a[i]==69)) {
                    i+=1;if (a[i]==45 || a[i]==43) { i+=1; }
                    check(a[i]>=48 && a[i]<=57);while (i<len && a[i]>=48 && a[i]<=57) { i+=1; }
                }
                for(size_t k=startpos; k<(i); k++){ v=(v*31+I(a[k]))&16777215; }
            }
        }
        if (tag!=0) { out[used]=tag;out[used+1]=v;used+=2; }
    }
    check(depth==0 && state[0]==9);

    report(start);
    emit(out,used*sizeof(int32_t));return 0;
}
