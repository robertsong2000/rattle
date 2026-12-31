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
    size_t len=size/sizeof(float); float *a=(float*)buf;
    uint64_t start=now();

    size_t count = S(a[0]);
    size_t used = count*10;
    float *out=zeros((used)*sizeof(float));
    float *x=zeros((65536)*sizeof(float));
    float *y=zeros((65536)*sizeof(float));
    for(size_t b=0; b<(count); b++){
        for(size_t j=0; j<(1024); j++){ x[j]=a[len-count*1024+b*1024+j]; }
        size_t p = 1; size_t width = 32; size_t ci = 1;
        for(size_t layer=0; layer<(27); layer++){
            size_t co = S(a[p]); size_t k = S(a[p+1]); size_t st = S(a[p+2]);
            p+=3;
            size_t wo = width/st;
            for(size_t h=0; h<(wo); h++){
                for(size_t w=0; w<(wo); w++){
                    for(size_t c=0; c<(co); c++){
                        float v = a[p+c];
                        if (k==1) {
                            for(size_t r=0; r<(ci); r++){ v+=x[(h*width+w)*ci+r]*a[p+co+c*ci+r]; }
                        } else {
                            size_t channel = c;
                            if (ci==1) { channel=0; }
                            for(size_t dy=0; dy<(3); dy++){
                                size_t yy = h*st+dy;
                                if (yy>0 && yy<=width) {
                                    for(size_t dx=0; dx<(3); dx++){
                                        size_t xx = w*st+dx;
                                        if (xx>0 && xx<=width) {
                                            v+=x[((yy-1)*width+xx-1)*ci+channel]*a[p+co+c*9+dy*3+dx];
                                        }
                                    }
                                }
                            }
                        }
                        if (v<0.0f) { v=0.0f; }
                        if (v>6.0f) { v=6.0f; }
                        y[(h*wo+w)*co+c]=v;
                    }
                }
            }
            if (k==1) { p+=co+ci*co; } else { p+=co*10; }
            for(size_t m=0; m<(wo*wo*co); m++){ x[m]=y[m]; }
            width=wo; ci=co;
        }
        for(size_t c=0; c<(ci); c++){
            float v = 0.0f;
            for(size_t i=0; i<(width*width); i++){ v+=x[i*ci+c]; }
            y[c]=v/F(width*width);
        }
        for(size_t j=0; j<(10); j++){
            float v = a[p+j];
            for(size_t i=0; i<(ci); i++){ v+=y[i]*a[p+10+j*ci+i]; }
            out[b*10+j]=v;
        }
    }
    report(start);
    emit(out,used*sizeof(float));return 0;
}
