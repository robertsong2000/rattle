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

static void fp32(const float *a) {
    const size_t n=160;
    float *out=zeros(n*n*sizeof(*out));
    uint64_t t=now();
    for(size_t i=0;i<n;i++) {
        for(size_t j=0;j<n;j++) {
            float acc=0.0f;
            for(size_t k=0;k<n;k++) acc+=a[i*n+k]*a[n*n+k*n+j];
            out[i*n+j]=acc;
        }
    }
    report(t);
    emit(out,n*n*sizeof(*out));
    free(out);
}
static void int8(const uint8_t *a) {
    const size_t n=160;
    int32_t *out=zeros(n*n*sizeof(*out));
    uint64_t t=now();
    for(size_t i=0;i<n;i++) {
        for(size_t j=0;j<n;j++) {
            int32_t acc=0;
            for(size_t k=0;k<n;k++)
                acc+=(int32_t)(int8_t)a[i*n+k]*(int32_t)(int8_t)a[n*n+k*n+j];
            out[i*n+j]=acc;
        }
    }
    report(t);
    emit(out,n*n*sizeof(*out));
    free(out);
}
static void gray(const uint8_t *a,size_t len) {
    uint8_t *out=zeros(len/3);
    uint64_t t=now();
    for(size_t i=0;i<len/3;i++) {
        size_t j=3*i;
        out[i]=(uint8_t)((77u*a[j]+150u*a[j+1]+29u*a[j+2]+128u)>>8);
    }
    report(t);
    emit(out,len/3);
    free(out);
}
static void resize(const uint8_t *a) {
    uint8_t *out=zeros(800*450);
    uint64_t t=now();
    for(size_t y=0;y<450;y++) {
        size_t v=y*720*256/450;
        uint32_t dy=v&255;
        for(size_t x=0;x<800;x++) {
            size_t u=x*1280*256/800;
            uint32_t dx=u&255;
            size_t p=(v>>8)*1280+(u>>8);
            uint32_t top=(256-dx)*a[p]+dx*a[p+1];
            uint32_t bot=(256-dx)*a[p+1280]+dx*a[p+1281];
            out[y*800+x]=(uint8_t)(((256-dy)*top+dy*bot+32768)>>16);
        }
    }
    report(t);
    emit(out,800*450);
    free(out);
}
static void conv(const uint8_t *a) {
    int32_t *out=zeros(638*478*sizeof(*out));
    uint64_t t=now();
    for(size_t y=0;y<478;y++) {
        for(size_t x=0;x<638;x++) {
            int32_t acc=0;
            for(size_t dy=0;dy<3;dy++) {
                for(size_t dx=0;dx<3;dx++)
                    acc+=(int32_t)a[(y+dy)*640+x+dx]*(int32_t)(int8_t)a[640*480+dy*3+dx];
            }
            out[y*638+x]=acc;
        }
    }
    report(t);
    emit(out,638*478*sizeof(*out));
    free(out);
}
static void memory(const uint8_t *a,size_t len,bool compare) {
    size_t n=compare?len/2:len;
    uint8_t *out=zeros(n);
    if(compare) memcpy(out,a+n,n);
    __asm__ volatile("" : : "r"(out) : "memory");
    uint64_t t=now();
    if(compare) {
        size_t count=0;
        for(size_t i=0;i<n;i++) if(a[i]!=out[i]) count++;
        report(t);
        emit(&count,sizeof(count));
    } else {
        memcpy(out,a,n);
        report(t);
        emit(out,n);
    }
    free(out);
}
static void quick(int32_t *a,size_t lo,size_t hi) {
    if(hi-lo<2) return;
    int32_t pivot=a[lo+(hi-lo)/2];
    size_t i=lo,j=hi;
    while(i<j) {
        while(i<j && a[i]<pivot) i++;
        while(i<j && a[j-1]>pivot) j--;
        if(i<j) {
            j--;
            int32_t v=a[i]; a[i]=a[j]; a[j]=v;
            i++;
        }
    }
    if(j>lo) quick(a,lo,j);
    if(i<hi) quick(a,i,hi);
}
static void sort(int32_t *a,size_t n) {
    uint64_t t=now();
    quick(a,0,n);
    report(t);
    emit(a,n*sizeof(*a));
}
typedef struct {int32_t *data; size_t len,cap;} Vec;
static void push(Vec *v,int32_t value) {
    if(v->len==v->cap) {
        v->cap=v->cap?v->cap*2:4;
        v->data=realloc(v->data,v->cap*sizeof(*v->data));
        check(v->data!=NULL);
    }
    v->data[v->len++]=value;
}
static void grep(const uint8_t *a,size_t len) {
    Vec ids={0};
    uint64_t t=now();
    int32_t line=1;
    bool matched=false;
    for(size_t i=0;i<len;i++) {
        if(a[i]==10) { line++; matched=false; }
        else if(!matched && a[i]=='E' && i+5<=len && !memcmp(a+i,"ERROR",5)) {
            push(&ids,line);
            matched=true;
        }
    }
    report(t);
    emit(ids.data,ids.len*sizeof(int32_t));
    free(ids.data);
}
static void fft(float *v) {
    const size_t n=65536;
    uint64_t t=now();
    size_t j=0;
    for(size_t i=1;i<n;i++) {
        size_t bit=n>>1;
        while(j&bit) {j^=bit;bit>>=1;}
        j^=bit;
        if(i<j) for(size_t k=0;k<2;k++) {
            float temp=v[2*i+k];
            v[2*i+k]=v[2*j+k];
            v[2*j+k]=temp;
        }
    }
    for(size_t m=2;m<=n;m*=2) {
        for(size_t start=0;start<n;start+=m) {
            for(size_t k=0;k<m/2;k++) {
                size_t i=2*(start+k),h=i+m,w=2*(n+k*(n/m));
                float re=v[h]*v[w]-v[h+1]*v[w+1];
                float im=v[h]*v[w+1]+v[h+1]*v[w];
                float x=v[i],y=v[i+1];
                v[i]=x+re; v[i+1]=y+im; v[h]=x-re; v[h+1]=y-im;
            }
        }
    }
    report(t);
    emit(v,2*n*sizeof(*v));
}
static size_t expect(const uint8_t *a,size_t len,size_t p,const char *key,size_t size) {
    check(p<=len && size<=len-p && !memcmp(a+p,key,size));
    return p+size;
}
#define EXPECT(key) p=expect(a,len,p,key,sizeof(key)-1)
static void json(const uint8_t *a,size_t len) {
    Vec fields={0};
    size_t p=0;
    uint64_t t=now();
    while(p<len) {
        EXPECT("{\"id\":");
        int32_t id=0;
        check(p<len && a[p]>=48 && a[p]<=57);
        while(p<len && a[p]>=48 && a[p]<=57) {
            check(id<=(INT32_MAX-(a[p]-48))/10);
            id=id*10+(a[p]-48); p++;
        }
        EXPECT(",\"ok\":");
        int32_t flag;
        if(p<len && a[p]=='t') {EXPECT("true");flag=1;}
        else {EXPECT("false");flag=0;}
        EXPECT(",\"name\":\"");
        int32_t checksum=0;
        while(p<len && a[p]!=34) {
            if(a[p]==92) {
                p++;
                check(p<len && (a[p]==34 || a[p]==92));
            }
            check(checksum<=INT32_MAX-a[p]);
            checksum+=a[p++];
        }
        EXPECT("\"}\n");
        push(&fields,id);push(&fields,flag);push(&fields,checksum);
    }
    report(t);
    emit(fields.data,fields.len*sizeof(int32_t));
    free(fields.data);
}
int main(void) {
    size_t cap=65536,len=0;
    uint8_t *raw=alloc_bytes(cap);
    while(1) {
        if(len==cap) {
            check(cap<=16u*1024*1024);
            cap*=2;
            raw=realloc(raw,cap);
            check(raw!=NULL);
        }
        size_t got=fread(raw+len,1,cap-len,stdin);
        if(!got) break;
        len+=got;
    }
    check(!ferror(stdin) && len>0);
    len--;
    const uint8_t *a=raw+1;
    // Only typed arrays are unpacked before timing, matching main.rt.
    float *f=NULL;
    int32_t *ints=NULL;
    if(raw[0]==4 || raw[0]==11) {
        check(len%4==0);
        f=alloc_bytes(len);
        for(size_t i=0;i<len/4;i++) memcpy(f+i,a+4*i,4);
    }
    switch(raw[0]) {
    case 3: json(a,len);break;
    case 4: check(len==2*160*160*4);fp32(f);break;
    case 5: check(len==2*160*160);int8(a);break;
    case 6: gray(a,len);break;
    case 7: check(len==1280*720);resize(a);break;
    case 8: memory(a,len,false);break;
    case 9:
        check(len%4==0);
        ints=alloc_bytes(len);
        for(size_t i=0;i<len/4;i++) memcpy(ints+i,a+4*i,4);
        sort(ints,len/4);break;
    case 10: grep(a,len);break;
    case 11: check(len==3*65536*4);fft(f);break;
    case 12: check(len==640*480+9);conv(a);break;
    case 13: check(len%2==0);memory(a,len,true);break;
    default: return 2;
    }
    free(f);free(ints);free(raw);
    return fflush(stdout)!=0;
}
