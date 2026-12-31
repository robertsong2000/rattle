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

    size_t w = S(a[0])+256*S(a[1]);
    size_t h = S(a[4])+256*S(a[5]);
    size_t fw = S(a[8])+256*S(a[9]);
    size_t fh = S(a[12])+256*S(a[13]);
    size_t ox = (640-fw)/2; size_t oy = (640-fh)/2;
    float *out=zeros((1279200)*sizeof(float));
    size_t used = 1228800;
    for(size_t i=0; i<(used); i++){ out[i]=114.0f/255.0f; }
    for(size_t i=0; i<(fh); i++){
        size_t v = i*h*256/fh;
        size_t y = v/256; int32_t dy = I(v%256);
        size_t y1 = y+1; if (y1>=h) { y1=h-1; }
        for(size_t j=0; j<(fw); j++){
            size_t u = j*w*256/fw;
            size_t x = u/256; int32_t dx = I(u%256);
            size_t x1 = x+1; if (x1>=w) { x1=w-1; }
            for(size_t ch=0; ch<(3); ch++){
                size_t b = 16+ch;
                int32_t top = I(a[b+(y*w+x)*3])*(256-dx)+I(a[b+(y*w+x1)*3])*dx;
                int32_t bot = I(a[b+(y1*w+x)*3])*(256-dx)+I(a[b+(y1*w+x1)*3])*dx;
                int32_t pixel = (top*(256-dy)+bot*dy+32768)/65536;
                out[ch*409600+(i+oy)*640+j+ox]=F(pixel)/255.0f;
            }
        }
    }
    size_t offset = 16+3*w*h;
    float *cand=zeros((50400)*sizeof(float));
    size_t *order=zeros((8400)*sizeof(size_t));
    size_t count = 0;
    for(size_t i=0; i<(8400); i++){
        float hi = 0.0f; size_t cls = 0;
        for(size_t j=0; j<(80); j++){
            float q = readf(a,offset+4*((4+j)*8400+i));
            if (q>hi) { hi=q; cls=j; }
        }
        if (hi>=0.25f) {
            size_t p = offset+4*i; size_t k = count*6;
            float x = readf(a,p); float y = readf(a,p+33600);
            float hx = readf(a,p+67200)*0.5f; float hy = readf(a,p+100800)*0.5f;
            cand[k]=x-hx; cand[k+1]=y-hy; cand[k+2]=x+hx; cand[k+3]=y+hy;
            cand[k+4]=F(cls); cand[k+5]=hi;
            size_t pos = count;
            while (pos>0 && cand[order[pos-1]+5]<hi) { order[pos]=order[pos-1]; pos-=1; }
            order[pos]=k; count+=1;
        }
    }
    for(size_t j=0; j<(count); j++){
        size_t k = order[j];
        size_t p = 1228800; size_t accept = 1;
        while (p<used && accept==1) {
            if (cand[k+4]==out[p+4]) {
                float l = cand[k]; float t = cand[k+1];
                float r = cand[k+2]; float b = cand[k+3];
                if (out[p]>l) { l=out[p]; }
                if (out[p+1]>t) { t=out[p+1]; }
                if (out[p+2]<r) { r=out[p+2]; }
                if (out[p+3]<b) { b=out[p+3]; }
                if (r>l && b>t) {
                    float inter = (r-l)*(b-t);
                    float area = (cand[k+2]-cand[k])*(cand[k+3]-cand[k+1])+(out[p+2]-out[p])*(out[p+3]-out[p+1]);
                    if (inter*3.0f>area) { accept=0; }
                }
            }
            p+=6;
        }
        if (accept==1) {
            for(size_t c=0; c<(6); c++){ out[used+c]=cand[k+c]; }
            used+=6;
        }
    }
    size_t idx = 1228800;
    while (idx<used) {
        for(size_t j=0; j<(2); j++){
            size_t z = idx+2*j;
            float x = (out[z]-F(ox))*F(w)/F(fw);
            float y = (out[z+1]-F(oy))*F(h)/F(fh);
            if (x<0.0f) { x=0.0f; } if (x>F(w)) { x=F(w); }
            if (y<0.0f) { y=0.0f; } if (y>F(h)) { y=F(h); }
            out[z]=x;out[z+1]=y;
        }
        idx+=6;
    }

    report(start);
    emit(out,used*sizeof(float));return 0;
}
