// Same input opcodes, little-endian payloads and timer boundaries as ../kernels/main.rt.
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

#define I(x) ((int32_t)(x))
#define U(x) ((uint32_t)(x))
#define B(x) ((uint8_t)(x))
#define S(x) ((size_t)(x))
#define Q(x) ((int8_t)(x))
#define D(x) ((double)(x))
#define F(x) ((float)(x))
#define L(x) ((int64_t)(x))
int main(void){
    uint8_t *a=alloc_bytes(32*1024*1024);
    size_t len=fread(a,1,32*1024*1024,stdin);
    check(len==4194218);
    uint8_t *out=zeros((1024)*sizeof(uint8_t));
    int32_t *buckets=zeros((256)*sizeof(int32_t));
    size_t i = 0;
    while (i<len) {
        while (a[i]!=45) { i+=1; }
        i+=1;
        size_t pos = 4*((S(a[i])-48)*10+S(a[i+1])-48);
        i+=2;
        buckets[pos]+=1;
        for(size_t f=1; f<(4); f++){
            while (a[i]!=58) { i+=1; }
            i+=1; int32_t v = 0;
            while (a[i]>=48 && a[i]<=57) { v=v*10+I(a[i])-48; i+=1; }
            if (f==1) { if (v>=400) { buckets[pos+1]+=1; } }
            else { buckets[pos+f]+=v; }
        }
        while (a[i]!=10) { i+=1; }
        i+=1;
    }
    for(size_t b=0; b<(256); b++){
        for(size_t j=0; j<(4); j++){ out[4*b+j]=B((buckets[b]>>(8*j))&255); }
    }
    emit(out,1024);return 0;
}
