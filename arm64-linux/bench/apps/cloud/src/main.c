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
    size_t len=size/sizeof(int32_t); int32_t *a=(int32_t*)buf;
    uint64_t start=now();

    int32_t *vox=zeros((1048576)*sizeof(int32_t));
    int32_t *out=zeros((1048576)*sizeof(int32_t));
    size_t used = 0;
    for(size_t i=0; i<(len/3); i++){
        int32_t x = a[3*i]; int32_t y = a[3*i+1];
        int32_t u = 32000+(800*x-600*y)/1000;
        int32_t v = 32000+(600*x+800*y)/1000;
        int32_t h = a[3*i+2]+1800;
        if (u>=0 && v>=0 && h>=0 && u<64000 && v<64000 && h<8000) {
            size_t j = 4*S(u/500+(v/500)*128+(h/500)*16384);
            vox[j]+=u; vox[j+1]+=v; vox[j+2]+=h; vox[j+3]+=1;
        }
    }
    for(size_t i=0; i<(262144); i++){
        size_t j = i*4;
        int32_t count = vox[j+3];
        if (count>0) {
            out[used]=vox[j]/count; out[used+1]=vox[j+1]/count;
            out[used+2]=vox[j+2]/count; out[used+3]=count;
            used+=4;
        }
    }
    report(start);
    emit(out,used*sizeof(int32_t));return 0;
}
