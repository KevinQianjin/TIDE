/* TIDE HK 2D. Only called with validated contiguous arrays constructed in Python.
   Public Windows x64 ABI. No threads, file handles, sockets or global model state. */
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#define API __declspec(dllexport)
typedef int (*ReadValue)(void *,int,int,double *);
typedef int (*WriteValue)(void *,int,int,double);

API int tide_version(void){return 300;}
API int node_set(WriteValue setter,void *handle,int n,const int *index,int code,const double *v){
    if(!handle || !setter || n<0) return -100;
    for(int i=0;i<n;i++){
        int rc=setter(handle,index[i],code,v[i]);
        if(rc) return rc;
    }
    return 0;
}
API int values(ReadValue getter,void *handle,int n,const int *index,int code,double *v){
    if(!handle || !getter || n<0) return -100;
    for(int i=0;i<n;i++){
        int rc=getter(handle,index[i],code,&v[i]);
        if(rc) return rc;
    }
    return 0;
}

/* 2 s conservative pipeline reservoirs with explicit shafts, parallel links and
   backlogs. Every reach has an inlet limit, a Manning transit time, and bounded
   storage. A change in obstruction acts at the inlet; water already downstream
   is not removed. Sinks are only declared terminal nodes. Units m, s, m3. */
#define DW 2
#define WARM 180
#define FIN 1980
#define BUCKET 10
#define FRAMES 31
#define SMALL 1.e-12
static inline double low(double a,double b){return a<b?a:b;}
static inline double high(double a,double b){return a>b?a:b;}

API int route(int m,int n,int lag,
        const int *a,const int *b,const uint8_t *out,
        const double *input,const double *fac,const double *shaft,
        const double *storage,const double *capacity,const double *before,const double *after,
        double *spill,float *state,double *balance,double *peak,double *releases) {
    if(m<=0 || n<=0 || m>500000 || n>500000 || lag<0) return 1;
    double *work=calloc(5*m+5*n,sizeof(double));
    if(!work)return 2;
    double *pool=work,*rate=pool+m,*avail=rate+m,*share=avail+m,*flood=share+m;
    double *volume=flood+m,*slot=volume+n,*moving=slot+n,*ratio=moving+n,*limit=ratio+n;
    for(int i=0;i<n;i++){
        if(a[i]<0 || a[i]>=m || b[i]<0 || b[i]>=m || storage[i]<=0 || capacity[i]<=0){
            free(work);return 3;
        }
        /* The two-second transport floor is an integration assumption for very short links. */
        ratio[i]=low(1.,DW*capacity[i]/storage[i]);
        limit[i]=high(storage[i],DW*capacity[i]);
    }
    for(int j=0;j<m;j++)rate[j]=1.;
    double added=0,escaped=0,overflow=0;
    for(int t=DW;t<=FIN;t+=DW){
        double *bucket=spill+(size_t)((t-1)/BUCKET)*m;
        const double *caps=t>lag?after:before;
        for(int j=0;j<m;j++){
            rate[j]*=fac[j];
            double inc=input[j]*(1.-rate[j])*DW;
            pool[j]+=inc;added+=inc;avail[j]=0;
        }
        for(int i=0;i<n;i++){
            double release=volume[i]*ratio[i];
            volume[i]-=release;
            pool[b[i]]+=release;
            moving[i]=release;
            double room=high(0.,limit[i]-volume[i]);
            slot[i]=low(caps[i]*DW,room);
            avail[a[i]]+=slot[i];
        }
        for(int j=0;j<m;j++){
            flood[j]=0;
            if(out[j]){
                escaped+=pool[j];pool[j]=0;share[j]=0;continue;
            }
            double accepted=low(pool[j],avail[j]);
            share[j]=avail[j]>0?accepted/avail[j]:0.;
            pool[j]-=accepted;
            if(pool[j]>shaft[j]){
                double excess=pool[j]-shaft[j];
                pool[j]=shaft[j];
                bucket[j]+=excess;
                flood[j]=excess/DW;
                overflow+=excess;
                peak[j]=high(peak[j],flood[j]);
            }
        }
        for(int i=0;i<n;i++) volume[i]+=slot[i]*share[a[i]];
        if(t>=WARM && (t-WARM)%60==0){
            int k=(t-WARM)/60;
            float *z=state+(size_t)k*n*3;
            double stored=0;
            for(int j=0;j<m;j++) stored+=pool[j];
            for(int i=0;i<n;i++){
                stored+=volume[i];
                z[i]=(float)high(volume[i]/limit[i],pool[a[i]]/shaft[a[i]]);
                z[i+n]=(float)(moving[i]/DW);
                z[i+2*n]=(float)flood[a[i]];
            }
            double *r=balance+4*k;
            r[0]=added;r[1]=escaped;r[2]=stored;r[3]=overflow;
        }
    }
    for(int i=0;i<n;i++)releases[i]=volume[i];
    free(work);
    return 0;
}

/* Common 5 m overland surface. Contents are volumes in m3. Only wetted cells
   are materialized. Four-neighbour finite-volume relaxation uses a separate
   delta buffer and a downhill boundary flux; no untracked clipping. */
/* Stable stencil slots. The four face elevations and neighbours are fixed
   once a location is wetted. A compact active list preserves the arrival
   order and flux arithmetic of the independent scalar implementation. */
typedef struct {
    double v,d;
    int p,road,active;
    int next[4],rise[4];
} Pixel;
typedef struct {
    int w,h,n,size,used;
    int highmark,highway,peak;
    const uint32_t *z;
    const uint8_t *flags;
    int *lookup,*active;
    Pixel *pixels;
    double added,boundary,infiltration,pumped,maximum;
} Surface;

API void *raster(int w,int h,const uint32_t *z,const uint8_t *flags){
    if(w<3 || h<3 || (int64_t)w*h>200000000 || !z || !flags)return NULL;
    Surface *s=calloc(1,sizeof(*s));
    if(!s)return NULL;
    s->lookup=calloc((size_t)w*h,sizeof(int));
    if(!s->lookup){free(s);return NULL;}
    s->w=w;s->h=h;s->z=z;s->flags=flags;
    return s;
}
API void destroy(void *ptr){
    Surface *s=ptr;
    if(!s)return;
    free(s->lookup);free(s->active);free(s->pixels);free(s);
}
static inline void activate(Surface *s,int k){
    if(!s->pixels[k].active){
        s->pixels[k].active=1;
        s->active[s->n++]=k;
    }
}
static int materialize(Surface *s,int p){
    int here=s->lookup[p]-1;
    if(here>=0){activate(s,here);return here;}
    if(s->used>=s->size){
        int n=s->size?2*s->size:4096;
        Pixel *px=realloc(s->pixels,(size_t)n*sizeof(Pixel));
        if(!px)return -1;
        s->pixels=px;
        int *order=realloc(s->active,(size_t)n*sizeof(int));
        if(!order)return -1;
        s->active=order;s->size=n;
    }
    int i=s->used++,w=s->w;
    int face[4]={1,-1,w,-w};
    if(p<w || p>=w*(s->h-1) || p%w==0 || p%w==w-1)return -1;
    Pixel *f=&s->pixels[i];
    *f=(Pixel){.p=p,.road=(s->flags[p]&2)!=0};
    s->lookup[p]=i+1;
    for(int j=0;j<4;j++){
        int q=p+face[j];
        uint8_t flag=s->flags[q];
        if(flag&4)f->next[j]=-1;
        else if(flag&1)f->next[j]=-2;
        else{
            int k=s->lookup[q];
            f->next[j]=k;
            if(k)s->pixels[k-1].next[j^1]=i+1;
            f->rise[j]=(int)s->z[p]-(int)s->z[q];
        }
    }
    activate(s,i);
    return i;
}
static inline void pump(Surface *s,int p,double available){
    int y=p/s->w,x=p%s->w;
    for(int r=0;r<=9 && available>0;r++){
        for(int j=-r;j<=r;j++)for(int i=-r;i<=r;i++){
            if((abs(j)<r&&abs(i)<r)||i*i+j*j>81)continue;
            if(y+j<1||y+j>=s->h-1||x+i<1||x+i>=s->w-1) continue;
            int k=s->lookup[p+j*s->w+i]-1;
            if(k<0)continue;
            double v=low(s->pixels[k].v,available);
            available-=v;s->pixels[k].v-=v;s->pumped+=v;
            if(available<=0)return;
        }
    }
}
API int overland(void *ptr,int count,const int *sources,const double *spill,int pumps,const int *positions,double rate){
    Surface *s=ptr;
    if(!s || count<0 || pumps<0)return -1;
    int w=s->w,h=s->h;
    int step[4]={1,-1,w,-w};
    for(int j=0;j<count;j++){
        double v=spill[j];
        if(v<=0)continue;
        int p=sources[j];
        if(p<0||p>=w*h)return -2;
        s->added+=v;
        if(s->flags[p]&5){s->boundary+=v;continue;}
        int i=materialize(s,p);
        if(i<0)return -3;
        s->pixels[i].v+=v;
    }
    for(int i=0;i<pumps;i++){
        if(positions[i]<0 || positions[i]>=w*h)return -4;
        pump(s,positions[i],rate*BUCKET);
    }
    for(int pass=0;pass<2;pass++){
        int count=s->n;
        for(int k=0;k<count;k++){
            int index=s->active[k];
            Pixel *b=&s->pixels[index];
            int p=b->p;
            double v=b->v;
            if(v<.0025)continue;
            double depth=v*.04,drops[4],sum=0.;
            for(int j=0;j<4;j++){
                int f=b->next[j];
                double drop=0;
                if(f==-1)drop=depth;
                else if(f>=0){
                    double neigh=f?s->pixels[f-1].v*.04:0;
                    drop=high(0.,.01*b->rise[j]+depth-neigh);
                }
                drops[j]=drop;sum+=drop;
            }
            if(sum<1.e-7)continue;
            double mobility=b->road?.74:.53;
            double outflow=low(mobility*v,4.6*sum),proportion=outflow/sum;
            b->d-=outflow;
            for(int j=0;j<4;j++){
                if(drops[j]<=0.)continue;
                double flux=proportion*drops[j];
                int dest=s->pixels[index].next[j];
                if(dest<0){s->boundary+=flux;continue;}
                if(!dest){
                    dest=materialize(s,p+step[j]);
                    if(dest<0)return -6;
                }else{dest--;activate(s,dest);}
                s->pixels[dest].d+=flux;
            }
        }
        int kept=0;
        for(int i=0;i<s->n;i++){
            int k=s->active[i];
            Pixel *b=&s->pixels[k];
            b->v+=b->d;b->d=0;
            if(!isfinite(b->v)||b->v< -1.e-8)return -7;
            double soil=b->road?0.00006944444444:0.0004166666667;
            if(b->v<soil+.0025){
                s->infiltration+=b->v;b->active=0;b->v=0;continue;
            }
            b->v-=soil;s->infiltration+=soil;
            s->active[kept++]=k;
            if(pass && b->v*.04>s->maximum){s->maximum=b->v*.04;s->peak=b->p;}
        }
        s->n=kept;
    }
    return s->n;
}
API int snapshot(void *ptr,int bound,uint32_t *buffer,double *metrics,int n,const int *src,float *depth) {
    Surface *s=ptr;
    if(!s || bound<s->n || n<0)return -1;
    int count=0,road=0,deep=0;
    double held=0,maxdepth=0,street=0;
    s->highmark=0;s->highway=0;
    for(int k=0;k<s->n;k++){
        const Pixel *px=&s->pixels[s->active[k]];
        int p=px->p;
        double v=px->v,h=v*.04;
        held+=v;
        if(h>maxdepth){maxdepth=h;s->highmark=p;}
        if(px->road && h>street){street=h;s->highway=p;}
        if(h>=.05 && px->road)road++;
        if(h>=.15)deep++;
        if(h<.01)continue;
        uint32_t mm=(uint32_t)low(4294967290.,1000*h+.5);
        buffer[2*count]=p;buffer[2*count+1]=mm;
        count++;
    }
    for(int j=0;j<n;j++){
        if(src[j]<0||src[j]>=s->w*s->h)return -2;
        int k=s->lookup[src[j]]-1;
        depth[j]=k>=0?(float)(s->pixels[k].v*.04):0;
    }
    metrics[0]=held;metrics[1]=maxdepth;metrics[2]=road*25.;metrics[3]=deep*25.;
    metrics[4]=s->infiltration;metrics[5]=s->boundary;metrics[6]=s->pumped;
    metrics[7]=s->added;metrics[8]=s->maximum;metrics[9]=street;
    return count;
}

/* Conservative influence envelopes. Include every wet pixel even if it was
   subsequently dry. Two disconnected clusters cannot exchange volume during
   this trajectory. Alternative plumes are checked against all four neighbours. */
API int footprint(void *ptr,int cap,int *cells,int *zone){
    Surface *s=ptr;
    if(!s || cap<0)return -1;
    int n=s->used;
    if(!cap || !n)return n;
    if(n>cap)return -2;
    int *queue=malloc((size_t)n*sizeof(int));
    if(!queue)return -3;
    memset(zone,0,(size_t)n*sizeof(int));
    int id=0;
    for(int i=0;i<n;i++){
        cells[i]=s->pixels[i].p;
        if(zone[i])continue;
        zone[i]=++id;
        int end=1;
        queue[0]=i;
        for(int k=0;k<end;k++){
            Pixel *p=&s->pixels[queue[k]];
            for(int f=0;f<4;f++){
                int j=p->next[f]-1;
                if(j<0 || zone[j])continue;
                zone[j]=id;queue[end++]=j;
            }
        }
    }
    free(queue);
    return n;
}
API void extremes(void *ptr,int *positions){
    Surface *s=ptr;
    positions[0]=s->highmark;
    positions[1]=s->highway;
    positions[2]=s->peak;
}
