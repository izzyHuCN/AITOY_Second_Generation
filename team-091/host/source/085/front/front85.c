#include "front85.h"

/* Test power > max(6,1.95 * median of 41 reflected neighbours).
 * Count strict comparisons instead of sorting or constructing a full trace. */
static int active85(float v, const float ring[41]){
    if(v<=6.f)return 0;
    int less=0;
    for(int j=0;j<41;++j)less+=v>1.95f*ring[j];
    return less>=21;
}
int detail85(const int16_t *pcm, int n, int values[8]){
    int local[8],*d=values?values:local;
    for(int j=0;j<8;++j)d[j]=0;
    if(!pcm||n!=96000)return 0;
    float ring[2][41];
    unsigned bits[2]={0,0};
    int count[2]={0,0};
    /* Reflect frames -20..-1 to 20..1 and 300..319 to 298..279. */
    for(int t=0;t<340;++t){
        int k=t-20;
        if(k<0)k=-k;
        if(k>=300)k=598-k;
        const int16_t *p=pcm+k*320;
        int sum=0;
        for(int i=0;i<320;++i)sum+=p[i];
        float mean=sum*(1.f/320.f);
        float diff=0.f,ac=0.f,prev=0.f;
        for(int j=0;j<320;j+=4){
            float y=(p[j]+p[j+1]+p[j+2]+p[j+3])*.25f;
            float z=y-mean,dy=y-prev;
            ac+=z*z;
            if(j)diff+=dy*dy;
            prev=y;
        }
        ring[0][t%41]=diff*(1.f/79.f);
        ring[1][t%41]=ac*(1.f/80.f);
        if(t<40)continue;
        int frame=t-40;
        for(int b=0;b<2;++b){
            int a=active85(ring[b][(frame+20)%41],ring[b]);
            d[2+b]+=a;
            count[b]+=a-(int)((bits[b]>>11)&1u);
            bits[b]=(bits[b]<<1)|(unsigned)a;
            if(frame>=11&&count[b]>d[b]){
                d[b]=count[b];
                d[4+b]=frame+1;
            }
        }
    }
    return d[0]<4&&d[1]<4;
}
int quiet85(const int16_t *pcm,int n){
    return detail85(pcm,n,0);
}
