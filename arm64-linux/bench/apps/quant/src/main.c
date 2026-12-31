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
static float readf(const uint8_t *a, size_t i){float v; memcpy(&v,a+i,4);return v;}
int main(void){
    uint8_t *buf=alloc_bytes(32*1024*1024);
    size_t size=fread(buf,1,32*1024*1024,stdin);check(size>0 && size<32*1024*1024);
    size_t len=size/sizeof(uint8_t); uint8_t *a=(uint8_t*)buf;
    uint64_t start=now();

    size_t mode = S(a[0]);
    size_t used = S(a[4])+256*S(a[5]);
    float *x=zeros((2048)*sizeof(float));
    for(size_t i=0; i<(2048); i++){ x[i]=readf(a,8+i*4); }
    float *out=zeros((used)*sizeof(float));
    float *lut=zeros((32)*sizeof(float));
    lut[0]=0.000000059604644775390625f;
    lut[1]=lut[0];
    for(size_t i=2; i<(32); i++){ lut[i]=lut[i-1]*2.0f; }
    size_t off = 8200+used*128;
    for(size_t row=0; row<(used); row++){
        float sum = 0.0f;
        if (mode==16) {
            for(size_t k=0; k<(2048); k++){
                size_t p = 8200+2*(row*2048+k);
                size_t hi = S(a[p+1]);
                size_t power = (hi>>2)&31;
                int32_t q = I(a[p])+I(hi&3)*256;
                if (power!=0) { q+=1024; }
                if (hi>=128) { q=0-q; }
                sum+=x[k]*(F(q)*lut[power]);
            }
        } else {
            for(size_t g=0; g<(32); g++){
                size_t id = row*32+g;
                float scale = readf(a,8200+id*4);
                float v = 0.0f;
                if (mode==8) {
                    for(size_t k=0; k<(64); k++){ v+=x[g*64+k]*F(Q(a[off+id*64+k])); }
                } else {
                    for(size_t k=0; k<(32); k++){
                        int32_t both = I(a[off+id*32+k]);
                        int32_t low = ((both&15)^8)-8;
                        int32_t high = ((both>>4)^8)-8;
                        v+=x[g*64+k*2]*F(low);
                        v+=x[g*64+k*2+1]*F(high);
                    }
                }
                sum+=v*scale;
            }
        }
        out[row]=sum;
    }
    report(start);
    emit(out,used*sizeof(float));return 0;
}
