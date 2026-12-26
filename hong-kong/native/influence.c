/*
 * Public hydraulic graph. Measurement energy for a unit pipe withdrawal.
 * Compute both endpoint signatures and their inner product for every edge
 * with the sparsity of a pre-factored conductance matrix. No simulations or
 * observations beyond the station weights enter this numerical routine.
 */
#include <stdlib.h>
#include <stddef.h>
#include <stdint.h>
#include <math.h>
#define API __declspec(dllexport)
API int influence_version(void){return 402;}

/* Lookup in strict lower CSC, supplied in elimination order. */
static inline int indexof(int a,int b,const int *p,const int *row) {
    int lo=a<b?a:b;
    int hi=a<b?b:a;
    for(int u=p[lo];u<p[lo+1];u++) if(row[u]==hi)return u;
    return -1;
}
API int energy(int n,int nnz,int m,const int *p,const int *row,const double *l,const double *inv,
               const int *a,const int *b,const double *conduct,const double *wp,const double *wq,
               double *out) {
    if(n<=0 || nnz<0 || m<=0 || n>500000 || nnz>3000000 || m>500000
       ||!p||!row||!l||!inv||!a||!b||!conduct||!wp||!wq||!out)return -1;
    if(p[0] || p[n]!=nnz)return -2;
    for(int i=0;i<n;i++){
        if(p[i+1]<p[i] || p[i+1]>nnz || !(inv[i]>0.))return -3;
        for(int j=p[i];j<p[i+1];j++)if(row[j]<=i || row[j]>=n)return -4;
    }
    int status=0;
    double *t=calloc(3*((size_t)n+nnz),sizeof(double));
    if(!t)return -5;
    double *dd=t,*dl=dd+n,*d=dl+nnz,*s=d+n,*bd=s+nnz,*bs=bd+n;
    /* Measurement Gram matrix D in the node domain. */
    for(int e=0;e<m;e++){
        int i=a[e],j=b[e];
        if((unsigned)i>=(unsigned)n || (unsigned)j>=(unsigned)n || i==j){status=-6;goto done;}
        int u=indexof(i,j,p,row);
        if(u<0){status=-7;goto done;}
        double r=.25*wp[e];
        double q=wq[e]*conduct[e]*conduct[e];
        dd[i]+=r+q;
        dd[j]+=r+q;
        dl[u]+=r-q;
    }
    /* Directional derivative of elimination for A + tD at t=0.
       dd becomes the pivot derivative, dl the unit-lower derivative. */
    for(int i=0;i<n;i++){
        for(int u=p[i];u<p[i+1];u++)dl[u]=(dl[u]-l[u]*dd[i])*inv[i];
        for(int u=p[i];u<p[i+1];u++){
            dd[row[u]]-=l[u]*(2.*dl[u]/inv[i]+l[u]*dd[i]);
            for(int v=p[i];v<u;v++){
                int h=indexof(row[u],row[v],p,row);
                if(h<0){status=-8;goto done;}
                dl[h]-=(l[u]*dl[v]+dl[u]*l[v])/inv[i]+l[u]*l[v]*dd[i];
            }
        }
    }
    /* Inverse entries on fill edges and the negative derivative, A^-1 D A^-1. */
    for(int i=n-1;i>=0;i--){
        d[i]=inv[i];bd[i]=dd[i]*inv[i]*inv[i];
        for(int u=p[i];u<p[i+1];u++){
            for(int v=p[i];v<p[i+1];v++){
                double x,z;
                if(u==v){x=d[row[v]];z=bd[row[v]];}
                else{
                    int h=indexof(row[u],row[v],p,row);
                    if(h<0){status=-9;goto done;}
                    x=s[h];z=bs[h];
                }
                s[u]-=l[v]*x;
                bs[u]+=dl[v]*x-l[v]*z;
            }
            d[i]-=l[u]*s[u];
            bd[i]+=dl[u]*s[u]-l[u]*bs[u];
        }
    }
    for(int e=0;e<m;e++){
        int i=a[e],j=b[e];
        int u=indexof(i,j,p,row);
        /* Inlet flow includes the direct upstream share of local withdrawal. */
        out[e*3]=bd[i]+wq[e]*(1.+2.*conduct[e]*(s[u]-d[i]));
        out[e*3+1]=bs[u]+wq[e]*conduct[e]*(d[j]-s[u]);
        out[e*3+2]=bd[j];
    }
done:
    free(t);
    return status;
}
