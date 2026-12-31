/* TIDE HK research. All arrays are produced in-process from fixed public graph data.
 * Windows x64, no files, threads or hidden world. Build recipe in docs.
 */
#include <stdint.h>
#include <stddef.h>
#include <string.h>
#define API __declspec(dllexport)

API int version(void){return 401;}

/* Neighbour means. Sum in order to agree with the portable NumPy / CUDA model. */
API int neighbours(int n,int width,int edges,const int *ptr,const int *col,
                   const float *x,float *result) {
    if(n<=0||edges<0||width<1||width>1024||!ptr||!col||!x||!result)return -1;
    if(ptr[0]!=0||ptr[n]!=edges)return -2;
    for (int i=0;i<n;i++) {
        int start=ptr[i],end=ptr[i+1];
        if(end<start||end>edges)return -3;
        float *row=result+(size_t)i*width;
        memset(row,0,width*sizeof(float));
        for(int j=start;j<end;j++){
            if((unsigned)col[j]>=(unsigned)n)return -4;
            const float *in=x+(size_t)col[j]*width;
            for(int a=0;a<width;a++) row[a]+=in[a];
        }
        if(end>start) for(int a=0;a<width;a++) row[a]/=(float)(end-start);
    }
    return 0;
}

/* Solve P A P' = L D L' (unit lower L in CSC), several residuals together. */
API int backsolve(int n,int width,int entries,const int *ptr,const int *row,
                  const double *v,const double *inv,double *rhs){
    if(n<=0||entries<0||width<1||width>512||!ptr||!row||!v||!inv||!rhs)return -1;
    if(ptr[0]!=0||ptr[n]!=entries)return -2;
    for(int i=0;i<n;i++){
        if(ptr[i+1]<ptr[i]||ptr[i+1]>entries)return -3;
        double *p=rhs+(size_t)i*width;
        for(int j=ptr[i];j<ptr[i+1];j++){
            if(row[j]<=i||row[j]>=n)return -4;
            double *q=rhs+(size_t)row[j]*width;
            for(int a=0;a<width;a++)q[a]-=v[j]*p[a];
        }
    }
    for(int i=n-1;i>=0;i--){
        double *p=rhs+(size_t)i*width;
        for(int a=0;a<width;a++)p[a]*=inv[i];
        for(int j=ptr[i];j<ptr[i+1];j++){
            const double *q=rhs+(size_t)row[j]*width;
            for(int a=0;a<width;a++)p[a]-=v[j]*q[a];
        }
    }
    return 0;
}
