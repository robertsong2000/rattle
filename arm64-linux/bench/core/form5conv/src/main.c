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
static void run_conv(const uint8_t *a,size_t len,size_t width){
    size_t n = 638;
    size_t used = 304964;
    int32_t *out=zeros((used)*sizeof(int32_t));
    uint64_t start=now();
    for(size_t y=0; y<(478); y++){
        size_t b0 = 0;
        while (b0+4<=n) {
        { size_t x = b0+0;
            int32_t acc = 0;
            for(size_t dy=0; dy<(3); dy++){
                for(size_t dx=0; dx<(3); dx++){ acc+=I(a[(y+dy)*(n+2)+x+dx])*I(Q(a[640*480+dy*3+dx])); }
            }
            out[y*n+x]=acc;
        }
        { size_t x = b0+1;
            int32_t acc = 0;
            for(size_t dy=0; dy<(3); dy++){
                for(size_t dx=0; dx<(3); dx++){ acc+=I(a[(y+dy)*(n+2)+x+dx])*I(Q(a[640*480+dy*3+dx])); }
            }
            out[y*n+x]=acc;
        }
        { size_t x = b0+2;
            int32_t acc = 0;
            for(size_t dy=0; dy<(3); dy++){
                for(size_t dx=0; dx<(3); dx++){ acc+=I(a[(y+dy)*(n+2)+x+dx])*I(Q(a[640*480+dy*3+dx])); }
            }
            out[y*n+x]=acc;
        }
        { size_t x = b0+3;
            int32_t acc = 0;
            for(size_t dy=0; dy<(3); dy++){
                for(size_t dx=0; dx<(3); dx++){ acc+=I(a[(y+dy)*(n+2)+x+dx])*I(Q(a[640*480+dy*3+dx])); }
            }
            out[y*n+x]=acc;
        }
        b0+=4; }
        for(size_t x=b0; x<(n); x++){
        int32_t acc = 0;
        for(size_t dy=0; dy<(3); dy++){
            for(size_t dx=0; dx<(3); dx++){ acc+=I(a[(y+dy)*(n+2)+x+dx])*I(Q(a[640*480+dy*3+dx])); }
        }
        out[y*n+x]=acc;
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
    case 0:run_conv((const uint8_t*)a,n/sizeof(uint8_t),width);break;
    default: return 1;}
}
