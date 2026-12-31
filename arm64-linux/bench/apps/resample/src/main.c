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
    check(len==1920044);
    uint8_t *out=zeros((320044)*sizeof(uint8_t));
    int32_t *mono=zeros((480008)*sizeof(int32_t));
    int32_t *coeff=zeros((9)*sizeof(int32_t));
    coeff[0]=1; coeff[1]=8; coeff[2]=28; coeff[3]=56; coeff[4]=70;
    coeff[5]=56; coeff[6]=28; coeff[7]=8; coeff[8]=1;
    for(size_t i=0; i<(480000); i++){
        size_t p = 44+4*i;
        int32_t l = I(a[p])+256*I(Q(a[p+1]));
        int32_t r = I(a[p+2])+256*I(Q(a[p+3]));
        mono[i+4]=(l+r)>>1;
    }
    for(size_t i=0; i<(160000); i++){
        int32_t sum = 0;
        for(size_t j=0; j<(9); j++){ sum+=mono[3*i+j]*coeff[j]; }
        out[44+2*i]=B((sum>>8)&255); out[45+2*i]=B((sum>>16)&255);
    }
    out[0]=82; out[1]=73; out[2]=70; out[3]=70; out[4]=36; out[5]=226; out[6]=4; out[7]=0; out[8]=87; out[9]=65; out[10]=86; out[11]=69; out[12]=102; out[13]=109; out[14]=116; out[15]=32; out[16]=16; out[17]=0; out[18]=0; out[19]=0; out[20]=1; out[21]=0; out[22]=1; out[23]=0; out[24]=128; out[25]=62; out[26]=0; out[27]=0; out[28]=0; out[29]=125; out[30]=0; out[31]=0; out[32]=2; out[33]=0; out[34]=16; out[35]=0; out[36]=100; out[37]=97; out[38]=116; out[39]=97; out[40]=0; out[41]=226; out[42]=4; out[43]=0;
    emit(out,320044);return 0;
}
