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
    check(len==6220817);
    uint8_t *out=zeros((518415)*sizeof(uint8_t));
    uint8_t *plane=zeros((2073600)*sizeof(uint8_t));
    for(size_t i=0; i<(2073600); i++){
        size_t p = 17+i*3;
        plane[i]=B((77*U(a[p])+150*U(a[p+1])+29*U(a[p+2])+128)>>8);
    }
    for(size_t y=0; y<(540); y++){
        for(size_t x=0; x<(960); x++){
            size_t p = 3840*y+2*x;
            out[15+y*960+x]=B((U(plane[p])+U(plane[p+1])+U(plane[p+1920])+U(plane[p+1921])+2)>>2);
        }
    }
    out[0]=80; out[1]=53; out[2]=10; out[3]=57; out[4]=54; out[5]=48; out[6]=32; out[7]=53; out[8]=52; out[9]=48; out[10]=10; out[11]=50; out[12]=53; out[13]=53; out[14]=10;
    emit(out,518415);return 0;
}
