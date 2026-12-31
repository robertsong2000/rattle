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

    size_t n = S(a[0]);
    size_t used = n*256;
    float *x=zeros((n*64)*sizeof(float));
    float *z=zeros((n*64)*sizeof(float));
    float *qkv=zeros((n*192)*sizeof(float));
    float *ctx=zeros((n*64)*sizeof(float));
    float *score=zeros((n)*sizeof(float));
    float *out=zeros((used)*sizeof(float));
    for(size_t i=0; i<(n); i++){
        size_t tok = S(a[len-n+i]);
        for(size_t j=0; j<(64); j++){ x[i*64+j]=a[1+tok*64+j]+a[16385+i*64+j]; }
    }
    size_t p = 24577;
    for(size_t layer=0; layer<(2); layer++){

    for(size_t b=0; b<(n); b++){
        float mean = 0.0f; float var = 0.0f;
        for(size_t r=0; r<(64); r++){ mean+=x[b*64+r]; }
        mean=mean/64.0f;
        for(size_t r=0; r<(64); r++){ float diff = x[b*64+r]-mean; var+=diff*diff; }
        var=var/64.0f+0.00001f;
        float scale = 1.0f;
        for(size_t j=0; j<(12); j++){ scale=(scale+var/scale)*0.5f; }
        for(size_t r=0; r<(64); r++){ z[b*64+r]=(x[b*64+r]-mean)/scale; }
    }

    for(size_t b=0; b<(n); b++){
        for(size_t r=0; r<(192); r++){
            float dot = 0.0f;
            for(size_t t=0; t<(64); t++){ dot+=z[b*64+t]*a[p+r*64+t]; }

            qkv[b*192+r]=dot;
        }
    }
    p+=12288;

    for(size_t h=0; h<(4); h++){
        for(size_t i=0; i<(n); i++){
            float high = -100000.0f;
            for(size_t j=0; j<(i+1); j++){
                float s = 0.0f;
                for(size_t r=0; r<(16); r++){ s+=qkv[i*192+h*16+r]*qkv[j*192+64+h*16+r]; }
                s=s*0.25f;
                if (s>high) { high=s; }
                score[j]=s;
            }
            float total = 0.0f;
            for(size_t j=0; j<(i+1); j++){
                float d = score[j]-high;
                if (d< -32.0f) { d= -32.0f; }
                d=d/64.0f;
                float v = 1.0f;
                for(size_t k=0; k<(8); k++){ v=1.0f+v*d/F(8-k); }
                for(size_t k=0; k<(6); k++){ v=v*v; }
                score[j]=v;
                total+=v;
            }
            for(size_t r=0; r<(16); r++){
                float s = 0.0f;
                for(size_t j=0; j<(i+1); j++){ s+=score[j]*qkv[j*192+128+h*16+r]; }
                ctx[i*64+h*16+r]=s/total;
            }
        }
    }

    for(size_t b=0; b<(n); b++){
        for(size_t r=0; r<(64); r++){
            float dot = 0.0f;
            for(size_t t=0; t<(64); t++){ dot+=ctx[b*64+t]*a[p+r*64+t]; }

            x[b*64+r]+=dot;
        }
    }
    p+=4096;

    for(size_t b=0; b<(n); b++){
        float mean = 0.0f; float var = 0.0f;
        for(size_t r=0; r<(64); r++){ mean+=x[b*64+r]; }
        mean=mean/64.0f;
        for(size_t r=0; r<(64); r++){ float diff = x[b*64+r]-mean; var+=diff*diff; }
        var=var/64.0f+0.00001f;
        float scale = 1.0f;
        for(size_t j=0; j<(12); j++){ scale=(scale+var/scale)*0.5f; }
        for(size_t r=0; r<(64); r++){ z[b*64+r]=(x[b*64+r]-mean)/scale; }
    }

    for(size_t b=0; b<(n); b++){
        for(size_t r=0; r<(128); r++){
            float dot = 0.0f;
            for(size_t t=0; t<(64); t++){ dot+=z[b*64+t]*a[p+r*64+t]; }
            if (dot<0.0f) { dot=0.0f; }
            qkv[b*128+r]=dot;
        }
    }
    p+=8192;

    for(size_t b=0; b<(n); b++){
        for(size_t r=0; r<(64); r++){
            float dot = 0.0f;
            for(size_t t=0; t<(128); t++){ dot+=qkv[b*128+t]*a[p+r*128+t]; }

            x[b*64+r]+=dot;
        }
    }
    p+=8192;
    }

    for(size_t b=0; b<(n); b++){
        for(size_t r=0; r<(256); r++){
            float dot = 0.0f;
            for(size_t t=0; t<(64); t++){ dot+=x[b*64+t]*a[p+r*64+t]; }

            out[b*256+r]=dot;
        }
    }
    p+=16384;

    report(start);
    emit(out,used*sizeof(float));return 0;
}
