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
static void run_heaps(const int32_t *a,size_t len,size_t width){
    int32_t *out=zeros((32768)*sizeof(int32_t));
    size_t used = 32768;
    for(size_t i=0; i<(len); i++){ out[i]=a[i]; }
    uint64_t start=now();
    size_t root = len/2;
    size_t end = len;
    while (end>1) {
        if (root>0) { root-=1; } else {
            end-=1; int32_t t = out[0]; out[0]=out[end]; out[end]=t;
        }
        size_t p = root;
        while (p*2+1<end) {
            size_t j = p*2+1;
            if (j+1<end && out[j+1]>out[j]) { j+=1; }
            if (out[p]>=out[j]) { break; }
            int32_t t = out[p]; out[p]=out[j]; out[j]=t; p=j;
        }
    }
    report(start);

    emit(out,used*sizeof(int32_t));
}
int main(void){
    uint32_t hd[2]; check(fread(hd,4,2,stdin)==2);
    size_t n=0,width=hd[1],cap=32*1024*1024; uint8_t *a=alloc_bytes(cap);
    n=fread(a,1,cap,stdin);check(n<cap);
    switch(hd[0]){
    case 0:run_heaps((const int32_t*)a,n/sizeof(int32_t),width);break;
    default: return 1;}
}
