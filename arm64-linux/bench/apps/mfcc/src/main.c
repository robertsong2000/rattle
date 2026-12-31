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

    size_t offset = 8444;
    size_t frames = (len-offset-400)/160+1;
    size_t used = frames*13;
    float *out=zeros((used)*sizeof(float));
    float *re=zeros((512)*sizeof(float));
    float *im=zeros((512)*sizeof(float));
    float *mel=zeros((26)*sizeof(float));
    for(size_t b=0; b<(frames); b++){
        for(size_t j=0; j<(512); j++){
            size_t q = S(a[912+j]);
            float v = 0.0f;
            if (j<400) {
                size_t ix = offset+b*160+j;
                v=a[ix]; if (ix>offset) { v-=a[ix-1]*0.97f; }
                v=v*a[j];
            }
            re[q]=v; im[q]=0.0f;
        }
        size_t span = 2;
        while (span<=512) {
            size_t half = span/2;
            for(size_t g=0; g<(512/span); g++){
                for(size_t j=0; j<(half); j++){
                    size_t l = g*span+j; size_t r = l+half;
                    size_t ix = j*(512/span)+400;
                    float vr = re[r]*a[ix]-im[r]*a[ix+256];
                    float vi = re[r]*a[ix+256]+im[r]*a[ix];
                    re[r]=re[l]-vr; im[r]=im[l]-vi;
                    re[l]+=vr; im[l]+=vi;
                }
            }
            span=span*2;
        }
        for(size_t k=0; k<(257); k++){ re[k]=(re[k]*re[k]+im[k]*im[k])/512.0f; }
        for(size_t j=0; j<(26); j++){
            float e = 0.0f;
            for(size_t k=0; k<(257); k++){ e+=re[k]*a[1424+j*257+k]; }
            if (e<0.0000000001f) { e=0.0000000001f; }
            int32_t exponent = 0;
            while (e<1.0f) { e=e*2.0f; exponent-=1; }
            while (e>=2.0f) { e=e*0.5f; exponent+=1; }
            float u = (e-1.0f)/(e+1.0f);
            float v = u; float logv = 0.0f;
            for(size_t i=0; i<(8); i++){ logv+=v/F(i*2+1); v=v*u*u; }
            mel[j]=2.0f*logv+F(exponent)*0.69314718056f;
        }
        for(size_t t=0; t<(13); t++){
            float d = 0.0f;
            for(size_t k=0; k<(26); k++){ d+=mel[k]*a[8106+t*26+k]; }
            out[b*13+t]=d;
        }
    }
    report(start);
    emit(out,used*sizeof(float));return 0;
}
