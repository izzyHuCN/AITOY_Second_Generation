/* Local O V2 A/B only, included from tasr_nemo.c in the streaming section.
 * pair84 runs group boundaries synchronously. Never share temporary buffers
 * across workers. No additional persistent state. Never fuse across frames. */
static inline int s88_enabled(const tasr_nemo_t *m)
{
    return (trace84.mode>=0 && trace84.mode<=2) && m->stack == 2 && m->sc == 64 &&
           m->d == 176 && m->ff == 704 && m->f1 == 40 && m->f2 == 20 &&
           m->c2.k == 576 && m->c2.kp == 576 && m->sub.kp == 1280;
}

/* Output order [ch,f]. The original stores a transposed float intermediate
 * in external RAM, re-reads it for absmax, then again to convert into int8.
 * Absmax after ReLU is simply max(0,raw). Keep the identical float scaling. */
static void flat88(const float *co, int8_t *out, float *scale)
{
    float a=0.f,b=0.f,c=0.f,d=0.f;
    for(int i=0;i<1280;i+=4) {
        if(co[i]>a)a=co[i];
        if(co[i+1]>b)b=co[i+1];
        if(co[i+2]>c)c=co[i+2];
        if(co[i+3]>d)d=co[i+3];
    }
    float mx = a>b?a:b;
    if(c>mx)mx=c;
    if(d>mx)mx=d;
    if(mx<1e-30f)mx=1e-30f;
    const float inv=127.f/mx;
    *scale=mx/127.f;
    for(int ch=0;ch<64;ch++)
        for(int f=0;f<20;f++){
            float v=co[f*64+ch];
            *out++=relu_rne87(v>0.f?v:0.f,inv);
        }
}

/* Read consecutive cells of one channel, reusing the overlapping value.
 * Workers own contiguous groups of channels in each destination patch.
 * In this variant (unlike V1) each patch has exactly 64*9 bytes. */
static void patch88_job(void *p,int b,int e,int w)
{
    (void)w;
    patch87_t *a=(patch87_t*)p;
    const nim_t *j=a->j;
    for(int dt=0;dt<3;dt++){
        const float *row=j->rows[dt];
        for(int ch=b;ch<e;ch++){
            int8_t *q=j->col+ch*9+dt*3;
            if(!row) {
                for(int f=0;f<20;f++)q[f*576]=q[f*576+1]=q[f*576+2]=0;
                continue;
            }
            const float *x=row+ch*42;
            float left=x[0];
            for(int f=0;f<20;f++){
                const float mid=x[2*f+1],right=x[2*f+2],inv=a->inv[f];
                q[f*576]=relu_rne87(left,inv);
                q[f*576+1]=relu_rne87(mid,inv);
                q[f*576+2]=relu_rne87(right,inv);
                left=right;
            }
        }
    }
}
static void patch88(nim_t *j)
{
    patch87_t a;
    a.j=j;
    for(int f=0;f<20;f++){
        float mx=1e-30f;
        for(int dt=0;dt<3;dt++) if(j->rows[dt])
            for(int df=0;df<3;df++){
                const float v=j->cmax[dt][2*f+df];
                if(v>mx)mx=v;
            }
        a.inv[f]=127.f/mx;
        j->xs[f]=mx/127.f;
    }
    NPAR(6,patch88_job,&a,64);
}

/* No change to the order within each row. Normalization or activation
 * and the following row quantizer are submitted as a single worker job.
 * N.B. the layer input xq has a physical row stride W.ldq, unlike V1. */
typedef struct {
    tasr_nemo_stream_t *s;
    nln_t norm;
    int kp;
} s88_job_t;
static void s88_norm_job(void *p,int b,int e,int w)
{
    (void)w;
    const s88_job_t *j=(const s88_job_t*)p;
    tasr_nemo_stream_t *s=j->s;
    nctx_t *q=&s->W;
    for(int t=b;t<e;t++){
        float *y=s->hb+t*176;
        layernorm_row(s->x+t*176,176,j->norm,y);
        tasr_quant_rows(y,1,176,176,q->xq+t*q->ldq,q->ldq,j->kp,q->xs+t);
    }
}
static void s88_silu_job(void *p,int b,int e,int w)
{
    const s88_job_t *j=(const s88_job_t*)p;
    tasr_nemo_stream_t *s=j->s;
    nctx_t *q=&s->W;
    for(int t=b;t<e;t++){
        float *y=s->h2+t*704;
        nsilu_job(y,0,704,w);
        tasr_quant_rows(y,1,704,704,q->xq+t*q->ldq,q->ldq,j->kp,q->xs+t);
    }
}
static void s88_norm(tasr_nemo_stream_t *s,nln_t norm,const tasr_qlin_t *L,int n,int ldy)
{
    NB(t88);
    s88_job_t j={s,norm,L->kp};
    NPAR(1,s88_norm_job,&j,n);
    NE(t88,N_LN);
    nqlin(&s->W,L,n,s->h2,ldy);
}
static void s88_silu(tasr_nemo_stream_t *s,const tasr_qlin_t *L,int n,int ldy)
{
    NB(t88);
    s88_job_t j={0};
    j.s=s; j.kp=L->kp;
    NPAR(2,s88_silu_job,&j,n);
    NE(t88,N_ACT);
    nqlin(&s->W,L,n,s->hb,ldy);
}
