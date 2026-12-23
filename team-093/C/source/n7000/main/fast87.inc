/* Private to the utterance engine. No persistent state or new allocation.
 * Only used on the pinned 176-channel, 80-mel front end. The worker
 * dispatcher rounds 176 to 96/80; 22 groups of 8 split exactly 88/88. */
static void c0_87_job(void *p, int b, int e, int w)
{
    nc0_job(p, 8*b, 8*e, w);
}

typedef struct { const nim_t *j; float inv[20]; } patch87_t;

static inline int8_t relu_rne87(float x, float inv)
{
    /* x is a nonnegative ReLU output, x*inv in [0,127] up to float
     * roundoff. The float spacing at 1.5*2^23 is 1 and its low byte
     * is zero. The low byte therefore carries the same rounded value
     * as subtracting 12582912.f and converting to int. */
    float shifted = x*inv + 12582912.f;
    uint32_t bits;
    memcpy(&bits, &shifted, sizeof(bits));
    return (int8_t)(bits & 255u);
}

static void patch87_job(void *p, int b, int e, int w)
{
    (void)w;
    patch87_t *a = (patch87_t*)p;
    const nim_t *j = a->j;
    for (int dt=0;dt<3;dt++) {
        const float *row=j->rows[dt];
        for (int ch=8*b;ch<8*e;ch++) {
            int8_t *base=j->col+ch*9+dt*3;
            if (!row) {
                for (int f=0;f<20;f++) {
                    int8_t *q=base+f*1584;
                    q[0]=q[1]=q[2]=0;
                }
                continue;
            }
            // One sequential walk of the padded source channel. Reuse
            // the rightmost value as the leftmost of the next patch.
            const float *x=row+ch*42;
            float left=x[0];
            for (int f=0;f<20;f++) {
                float middle=x[f*2+1], right=x[f*2+2], inv=a->inv[f];
                int8_t *q=base+f*1584;
                q[0]=relu_rne87(left,inv);
                q[1]=relu_rne87(middle,inv);
                q[2]=relu_rne87(right,inv);
                left=right;
            }
        }
    }
}

static void patch87(nim_t *j)
{
    patch87_t a;
    a.j=j;
    for (int f=0;f<20;f++) {
        float mx=0.f;
        for (int dt=0;dt<3;dt++) if (j->rows[dt])
            for (int df=0;df<3;df++) {
                float v=j->cmax[dt][2*f+df];
                mx=v>mx?v:mx;
            }
        if (mx<1e-30f) mx=1e-30f;
        a.inv[f]=127.f/mx;
        j->xs[f]=mx/127.f;
    }
    NPAR(6,patch87_job,&a,22);
}

static void c2_87_job(void *p,int b,int e,int w)
{
    long85_job(p,b*8,e*8,w);
}

static void c2_87(nctx_t *c,const tasr_qlin_t *q,const int8_t *second,float *out)
{
    long85_t j={c,q,c->xs,out,20,176,second};
    NPAR(10,c2_87_job,&j,22);
    trace84.staged+=second?40:20;
}

static void flat87(const float *in, int8_t *out, float *scale)
{
    float mx=1e-30f;
    for (int i=0;i<3520;i++) if (in[i]>mx) mx=in[i];
    float inv=127.f/mx;
    *scale=mx/127.f;
    for (int ch=0;ch<176;ch++)
        for (int f=0;f<20;f++) {
            float v=in[f*176+ch];
            *out++=relu_rne87(v>0.f?v:0.f,inv);
        }
}

typedef struct {
    nctx_t *c;
    const float *x;
    float *hb;
    nln_t norm;
} norm87_t;

static void norm87_job(void *p,int b,int e,int w)
{
    (void)w;
    norm87_t *j=(norm87_t*)p;
    for (int t=b;t<e;t++) {
        float *o=j->hb+t*176;
        layernorm_row(j->x+t*176,176,j->norm,o);
        tasr_quant_rows(o,1,176,176,j->c->xq+t*704,704,176,j->c->xs+t);
    }
}

static void norm87(nctx_t *c,const float *x,nln_t norm,float *hb)
{
    norm87_t j={c,x,hb,norm};
    NPAR(1,norm87_job,&j,c->T);
}

// Rows rather than heads. Each worker writes all heads of a frame and
// only that frame's column of VT. Padding is set before the dispatch.
static void qkv87_job(void *p,int b,int e,int w)
{
    (void)w;
    enc86_t *j=(enc86_t*)p;
    nctx_t *c=j->c;
    float tmp[44];
    int8_t v[44];
    for (int t=b;t<e;t++) {
        for (int h=0;h<4;h++) {
            int o=h*44, i=h*c->T+t;
            const float *q=j->in+t*528+o;
            for(int k=0;k<44;k++) tmp[k]=q[k]+j->L->pbu[o+k];
            c->squ[i]=qvec(tmp,44,c->qu+i*48,48);
            for(int k=0;k<44;k++) tmp[k]=q[k]+j->L->pbv[o+k];
            c->sqv[i]=qvec(tmp,44,c->qv+i*48,48);
            c->sk[i]=qvec(q+176,44,c->k8+i*48,48);
            c->sv[i]=qvec(q+352,44,v,44);
            for(int k=0;k<44;k++) c->vt[(o+k)*c->Tp+t]=v[k];
        }
    }
}

// 40..63 frames retain the single-frame conv2 gate. The depthwise
// module here splits time, never the 088/088 channel path of 086.1.
// xq holds all 31*176 float weights; hb is a 64-row padded GLU window.
// The first 32 outputs need [0,62) padded rows. For the remaining
// outputs preserve the overlap [32,62) before adding any new rows.
static void glu87_job(void *p,int b,int e,int w)
{
    (void)w;
    enc86_t *j=(enc86_t*)p;
    for(int t=b;t<e;t++) {
        const float *g=j->in+t*352;
        float *out=j->out+t*176;
        for(int ch=0;ch<176;ch++) out[ch]=g[ch]*nsig(g[ch+176]);
    }
}
static void dw87(nctx_t *c,const nlayer_t *L,const float *h2,float *cv,float *hb)
{
    const int T=c->T;
    const size_t row=176*sizeof(float);
    nlayer_t local;
    local.dw_b=L->dw_b;
    local.dw_wt=(float*)c->xq;
    memcpy(local.dw_wt,L->dw_wt,31*row);
    const int first=T<47?T:47;
    memset(hb,0,15*row);
    enc86_t g={c,L,h2,hb+15*176,NULL};
    NPAR(8,glu87_job,&g,first);
    if (first<47) memset(hb+(15+first)*176,0,(47-first)*row);
    ndw_t d={hb,cv,&local,32,176,31,176};
    NPAR(8,ndw_job,&d,32);
    memmove(hb,hb+32*176,30*row);
    if (T>47) {
        g.in=h2+47*352;
        g.out=hb+30*176;
        NPAR(8,glu87_job,&g,T-47);
    }
    memset(hb+(T-17)*176,0,15*row);
    d.T=T-32;
    d.out=cv+32*176;
    NPAR(8,ndw_job,&d,T-32);
}
