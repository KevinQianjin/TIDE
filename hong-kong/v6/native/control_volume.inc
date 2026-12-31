/* TIDE research extension for a restricted audit on the Hong Kong test decks.
 * Added to US EPA SWMM 5.2.4's dynwave.c. Not an official EPA algorithm.
 * No change to dwflow.c, routing.c, massbal.c or the reported mass error.
 * Units here are SWMM internal ft and seconds. Dry, constant-area shafts;
 * free outfalls, fixed step, ordinary circular and rectangular conduits only.
 *
 * A cell owns its shaft and half of each adjacent pipe (all of a terminal
 * pipe). This is a lumped end-area quadrature, not a free-surface profile.
 * A positive volume is advanced across one complete interval with centered
 * flux q[n]. The mean of its two staggered volumes stores V[n], giving
 * V[n]-V[n-1] = dt*(q[n-1]+q[n])/2. This matches routing.c's trapezoid.
 * A predictor and one corrected momentum evaluation determine q[n].
 */
#define TGRID 192
typedef struct {
    double v[TGRID+1], half, next, fraction, scale, predicted, shaft;
    int k;
} TideCell;
typedef struct {
    double up[TGRID+1], dn[TGRID+1];
} TidePipe;
static TideCell *TideCells;
static TidePipe *TidePipes;
static int TideMode;
static double TideStats[16], TideLast[4], TideDt;
__declspec(dllexport) int tide_mode(int flag) {
    if (TideCells || TidePipes || (flag != 0 && flag != 1)) return -1;
    TideMode = flag;
    for (int i=0;i<16;i++) TideStats[i]=0;
    for (int i=0;i<4;i++) TideLast[i]=0;
    TideDt=0;
    return 0;
}
__declspec(dllexport) double tide_stat(int i) {
    return (i<0 || i>=16) ? -1 : TideStats[i];
}
static void tide_close(void) {
    free(TideCells); free(TidePipes);
    TideCells=NULL; TidePipes=NULL; TideMode=0;
}
static int tide_error(int reason) {
    TideStats[15] = reason;
    report_writeErrorMsg(ERR_SYSTEM, " TIDE control-volume audit: outside supported scope.");
    return 0;
}
static double tide_z(int i, int k) {
    double r=(double)k/TGRID;
    return Node[i].fullDepth*r*r;
}
static int tide_setup(void) {
    int i,j,k;
    if (CourantFactor != 0.0 || AllowPonding || Nobjects[POLLUT] ||
        Nobjects[SUBCATCH] || SurchargeMethod == SLOT) return tide_error(1);
    TideCells=calloc(Nobjects[NODE],sizeof(TideCell));
    TidePipes=calloc(Nobjects[LINK],sizeof(TidePipe));
    if (!TideCells || !TidePipes) return tide_error(2);
    for (i=0;i<Nobjects[NODE];i++) {
        TideCell *c=TideCells+i;
        if (Node[i].type == OUTFALL) {
            if (Outfall[Node[i].subIndex].type != FREE_OUTFALL) return tide_error(3);
            continue;
        }
        if (Node[i].type!=STORAGE || Node[i].initDepth!=0 ||
            Node[i].fullDepth<=0 || Node[i].fullVolume<=0 ||
            Storage[Node[i].subIndex].shape!=FUNCTIONAL ||
            Storage[Node[i].subIndex].a1!=0 || Node[i].surDepth>0)
            return tide_error(4);
        c->half=Node[i].oldVolume;
        c->shaft=Node[i].fullVolume/Node[i].fullDepth;
        TideStats[0]+=c->half;
        for (k=0;k<=TGRID;k++) c->v[k]=c->shaft*tide_z(i,k);
    }
    for (j=0;j<Nobjects[LINK];j++) {
        if (!isTrueConduit(j) || Link[j].q0!=0) return tide_error(5);
        int a=Link[j].node1, b=Link[j].node2, p=Link[j].subIndex;
        if (Node[a].type==OUTFALL && Node[b].type==OUTFALL) return tide_error(6);
        TideStats[0]+=Link[j].oldVolume;
        for (int e=0;e<2;e++) {
            i=e?b:a;
            if (Node[i].type==OUTFALL) continue;
            double share=Node[e?a:b].type==OUTFALL ? 1.0:0.5;
            double off=e ? Link[j].offset2:Link[j].offset1;
            double length=share*link_getLength(j)*Conduit[p].barrels;
            double *v=e?TidePipes[j].dn:TidePipes[j].up;
            TideCells[i].half+=share*Link[j].oldVolume;
            for(k=0;k<=TGRID;k++) {
                double y=tide_z(i,k)-off;
                if (y>Link[j].xsect.yFull) y=Link[j].xsect.yFull;
                v[k]=y<=0?0.0:length*xsect_getAofY(&Link[j].xsect,y);
                TideCells[i].v[k]+=v[k];
            }
        }
    }
    for (i=0;i<Nobjects[NODE];i++) {
        if (Node[i].type==OUTFALL) continue;
        for (k=1;k<=TGRID;k++)
            if (TideCells[i].v[k]<=TideCells[i].v[k-1]) return tide_error(7);
    }
    return 1;
}
static double tide_invert(int i, double v) {
    TideCell *c=TideCells+i;
    int lo=0, hi=TGRID;
    while (hi-lo>1) {
        int mid=(hi+lo)/2;
        if (c->v[mid]>v) hi=mid; else lo=mid;
    }
    c->k=lo;
    double f=(v-c->v[lo])/(c->v[hi]-c->v[lo]);
    c->fraction=fmax(0,fmin(1,f));
    return tide_z(i,lo)*(1-c->fraction)+tide_z(i,hi)*c->fraction;
}
static double tide_part(int i, const double *curve) {
    TideCell *c=TideCells+i;
    return curve[c->k]*(1-c->fraction)+curve[c->k+1]*c->fraction;
}
static int tide_execute(double dt) {
    int i,j;
    if (!TideCells && !tide_setup()) return 0;
    if (TideDt>0 && fabs(dt-TideDt)>1.e-9) return tide_error(8);
    TideDt=dt;
    Steps=0; Omega=OMEGA; initRoutingStep();
    for (Steps=0; Steps<2; Steps++) {
        initNodeStates();
        findLinkFlows(dt);
        int limited=0;
        for (i=0;i<Nobjects[NODE];i++) {
            TideCell *c=TideCells+i;
            if (Node[i].newLatFlow<0 || Node[i].losses!=0) return tide_error(9);
            double avail=(Node[i].type==OUTFALL)?0:c->half/dt+Node[i].newLatFlow;
            c->scale=1;
            if (Node[i].outflow>avail) {
                c->scale=avail/Node[i].outflow;
                limited=1;
                if (Steps) {
                    TideStats[8]++;
                    TideStats[9]+=dt*(Node[i].outflow-avail);
                }
            }
        }
        if (limited) {
            initNodeStates();
            for (j=0;j<Nobjects[LINK];j++) {
                double q=Link[j].newFlow;
                i=q>=0?Link[j].node1:Link[j].node2;
                int p=Link[j].subIndex;
                q*=TideCells[i].scale;
                Link[j].newFlow=q;
                Conduit[p].q1=Conduit[p].q2=q/Conduit[p].barrels;
                updateNodeFlows(j);
            }
        }
        for (j=0;j<Nobjects[LINK];j++) link_setOutfallDepth(j);
        for (i=0;i<Nobjects[NODE];i++) {
            TideCell *c=TideCells+i;
            if (Node[i].type==OUTFALL) continue;
            double v=c->half+dt*(Node[i].inflow-Node[i].outflow);
            if (!isfinite(v) || v< -1.e-7) return tide_error(10);
            double cap=c->v[TGRID];
            Node[i].overflow=(v>cap)?(v-cap)/dt:0;
            c->next=fmin(cap,fmax(0,v));
            double y=tide_invert(i,0.5*(c->half+c->next));
            if (Steps==0) c->predicted=y;
            else {
                double gap=fabs(c->predicted-y);
                if (gap>TideStats[6]) TideStats[6]=gap;
                if (gap>HeadTol) TideStats[7]++;
                if (Node[i].ID[0]=='K' && Node[i].overflow>0) return tide_error(11);
                c->half=c->next;
                Node[i].newVolume=fmin(Node[i].fullVolume,c->shaft*y);
                Xnode[i].dYdT=fabs(y-Node[i].oldDepth)/dt;
            }
            Node[i].newDepth=y;
        }
    }
    /* A second, independent integration of the boundary fluxes for audit. */
    double flux[3]={0,0,0}, held=0;
    for (i=0;i<Nobjects[NODE];i++) {
        flux[0]+=Node[i].newLatFlow;
        if (Node[i].type==OUTFALL) flux[1]+=Node[i].inflow-Node[i].outflow;
        else {
            flux[2]+=Node[i].overflow;
            held+=Node[i].newVolume;
        }
    }
    for (j=0;j<Nobjects[LINK];j++) {
        Link[j].newVolume=tide_part(Link[j].node1,TidePipes[j].up)
                         +tide_part(Link[j].node2,TidePipes[j].dn);
        held+=Link[j].newVolume;
    }
    for (i=0;i<3;i++) {
        TideStats[i+1]+=0.5*dt*(TideLast[i]+flux[i]);
        TideLast[i]=flux[i];
    }
    TideStats[4]=held;
    double diff=fabs(TideStats[0]+TideStats[1]-TideStats[2]-TideStats[3]-held);
    if (diff>TideStats[5]) TideStats[5]=diff;
    TideStats[10]++;
    /* Companion sample under v3's original two-second endpoint rule. */
    if (((long)TideStats[10])%((long)llround(2.0/dt))==0)
        TideStats[12]+=2.0*flux[2];
    TideStats[11]+=Nobjects[NODE]-Nnodes[OUTFALL];
    findLimitedLinks();
    return Steps;
}
