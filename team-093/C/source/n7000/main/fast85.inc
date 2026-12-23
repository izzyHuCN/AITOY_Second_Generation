/*
 * Reuse the encoder's idle quantized row buffer before layer 0.
 * In the pinned Conformer, 64 x 704 bytes are available. One full conv2
 * activation consists of 20 x 1584 bytes. Twelve projection inputs fit
 * as well (12 x 3520 bytes). Never alias the two concurrently.
 * Each worker reads one whole row of signed 8-bit weights into its own
 * aligned wtmp and reuses it across the local set of activation rows.
 * 3520 x 128 x 128 = 57,671,680 fits both ACCX and signed int32_t.
 */
typedef struct {
    nctx_t *c;
    const tasr_qlin_t *q;
    const float *scales;
    float *y;
    int T,ld;
    const int8_t *second;
} long85_t;
static void long85_job(void *p,int b,int e,int w){
    long85_t *j=(long85_t*)p;
    int8_t *wt=j->c->wtmp[w];
    int32_t *a=j->c->acc[w];
    const int kp=j->q->kp;
    for(int n=b;n<e;n++){
        memcpy(wt,j->q->w+(size_t)n*kp,(size_t)kp);
        tasr_dot_rows_s8(wt,j->c->xq,kp,j->T,kp,a);
        if(j->second) tasr_dot_rows_s8(wt,j->second,kp,j->T,kp,a+j->T);
        tasr_epilogue_col(j->y+n,j->ld,a,j->scales,j->q->s[n],j->q->b[n],j->second ? 2*j->T : j->T);
    }
}
static void long85(nctx_t *c,const tasr_qlin_t *q,const int8_t *x,const float *scales,int T,float *y,int ld){
    int rows=RB*c->ldq/q->kp;
    for(int t0=0;t0<T;t0+=rows){
        int tn=T-t0<rows?T-t0:rows;
        if(x!=c->xq)memcpy(c->xq,x+(size_t)t0*q->kp,(size_t)tn*q->kp);
        long85_t j={c,q,scales+t0,y+(size_t)t0*ld,tn,ld,NULL};
        NPAR(10,long85_job,&j,q->n);
        trace84.staged+=tn;
    }
}
static int safe85(const nctx_t *c,const tasr_nemo_t *m){
    return ((trace84.mode==1&&c->T<64) || (trace84.mode==2&&trace84.diagnostic)) && m->c2.bits==8 && m->sub.bits==8 &&
      !m->c2.blocked && !m->sub.blocked && m->c2.kp==1584 && m->sub.kp==3520 &&
      m->f2==20 && m->sc==176 && m->d==176 && c->ldq==704 &&
      m->sub.kp<=16*c->ldq && m->c2.kp*m->f2<=RB*c->ldq;
}
/* On-chip row-local SiLU then quantization. Original per-element
   evaluation order and rounding are unchanged. */
static void feed85_job(void *p,int b,int e,int w){
    nqj_t *j=(nqj_t*)p;
    for(int row=b;row<e;row++){
        float *x=(float*)j->x+(size_t)row*j->ldx;
        // FF output is dead after quantization. Use the worker's idle
        // unpack buffer for activation/quantization, avoiding a PSRAM write.
        float *r=x;
        if(j->c->T<RB && j->K==704 && j->c->ldq==704){
            r=(float*)j->c->wtmp[w];
            memcpy(r,x,704*sizeof(float));
        }
        nsilu_job(r,0,j->K,w);
        tasr_quant_rows(r,1,j->K,j->ldx,j->c->xq+(size_t)row*j->c->ldq,j->c->ldq,j->kp,j->c->xs+row);
    }
}
static void feed85(nctx_t *c,float *x,int T,int K,int kp){
    if(!((trace84.mode==1&&c->T<64)||(trace84.mode==3&&trace84.diagnostic))){
        nsilu(x,T*K);nquant(c,x,T,K,K,kp);return;
    }
    nqj_t j={x,K,K,kp,c};
    NPAR(4,feed85_job,&j,T);
}
// Diagnostic only after full digest verification of a public fixture.
static void hash85(uint32_t *state,const void *data,size_t bytes){
    if(!trace84.diagnostic)return;
    const uint8_t *p=(const uint8_t*)data;
    uint32_t h=*state;
    for(size_t i=0;i+4<=bytes;i+=4){
        uint32_t word;
        memcpy(&word,p+i,4);
        h=(h^word)*16777619u;
    }
    *state=h;
}

// 086: keep the 085.2 mode gates, including its long-input paths.
// Before projection x is unused. In the single-projection case it can
// hold the second 20-row patch until the last pair84 join.
static void pairconv86(nctx_t *c, const tasr_qlin_t *q, const int8_t *second, float *out){
    long85_t j={c,q,c->xs,out,20,176,second};
    NPAR(10,long85_job,&j,q->n);
    trace84.staged+=40;
}

// ReLU -> transpose -> quantize. Finite floats, nonnegative maximum
// and the identical RNE operations used by tasr_quant_rows.
static void flat86(const float *in, int8_t *out, float *scale){
    float mx=1e-30f;
    for(int i=0;i<3520;i++) if(in[i]>mx) mx=in[i];
    const float inv=127.f/mx;
    *scale=mx/127.f;
    for(int ch=0;ch<176;ch++){
        for(int f=0;f<20;f++){
            float v=in[f*176+ch];
            *out++=v>0.f?(int8_t)(int)((v*inv+12582912.f)-12582912.f):0;
        }
    }
}

typedef struct {
    nctx_t *c;
    const nlayer_t *L;
    const float *in;
    float *out;
    float *scratch;
} enc86_t;

// Each head owns its entire quantized region, including VT padding.
static void qkv86_job(void *p,int b,int e,int w){
    (void)w;
    enc86_t *j=(enc86_t*)p;
    nctx_t *c=j->c;
    const int T=c->T,Tp=c->Tp;
    float tmp[44];
    int8_t v[44];
    for(int h=b;h<e;h++){
        const int o=h*44;
        int8_t *vt=c->vt+o*Tp;
        for(int t=0;t<T;t++){
            const int i=h*T+t;
            const float *q=j->in+t*528+o;
            for(int a=0;a<44;a++)tmp[a]=q[a]+j->L->pbu[o+a];
            c->squ[i]=qvec(tmp,44,c->qu+i*48,48);
            for(int a=0;a<44;a++)tmp[a]=q[a]+j->L->pbv[o+a];
            c->sqv[i]=qvec(tmp,44,c->qv+i*48,48);
            c->sk[i]=qvec(q+176,44,c->k8+i*48,48);
            c->sv[i]=qvec(q+352,44,v,44);
            for(int a=0;a<44;a++)vt[a*Tp+t]=v[a];
        }
        for(int a=0;a<44;a++)memset(vt+a*Tp+T,0,(size_t)(Tp-T));
    }
}

typedef struct {nctx_t *c; const float *in; int r0,NP;} pos86_t;
static void pos86_job(void *p,int b,int e,int w){
    (void)w;
    pos86_t *j=(pos86_t*)p;
    for(int r=b;r<e;r++) for(int h=0;h<4;h++){
        int i=h*j->NP+j->r0+r;
        j->c->sp[i]=qvec(j->in+r*176+h*44,44,j->c->p8+i*48,48);
    }
}

// PW1 input is dead and PW2 has not started. Each half gets one
// 45056-byte scratch area (xq or hb). Layout per half is a zero-padded
// GLU [T+30][88] then weights [31][88], <=43648 bytes at T=63.
// The original depthwise kernel retains its float accumulation order.
static void conv86_job(void *p,int b,int e,int w){
    enc86_t *j=(enc86_t*)p;
    const int T=j->c->T;
    for(int group=b;group<e;group++){
        const int ch=group*88;
        float *a=group?j->scratch:(float*)j->c->xq;
        float *wt=a+(T+30)*88;
        memset(a,0,15*88*sizeof(float));
        memset(a+(T+15)*88,0,15*88*sizeof(float));
        for(int t=0;t<T;t++){
            const float *g=j->in+t*352+ch;
            float *z=a+(t+15)*88;
            for(int k=0;k<88;k++)z[k]=g[k]*nsig(g[176+k]);
        }
        for(int k=0;k<31;k++)memcpy(wt+k*88,j->L->dw_wt+k*176+ch,88*sizeof(float));
        nlayer_t L;
        L.dw_b=j->L->dw_b+ch;
        L.dw_wt=wt;
        ndw_t job={a,j->out+ch,&L,T,88,31,176};
        ndw_job(&job,0,T,w);
    }
}

static void finish86_job(void *p,int b,int e,int w){
    (void)w;
    enc86_t *j=(enc86_t*)p;
    for(int t=b;t<e;t++){
        float *r=j->out+t*176;
        for(int i=0;i<176;i++) r[i]+=0.5f*j->in[t*176+i];
        layernorm_row(r,176,j->L->n_out,r);
    }
}
