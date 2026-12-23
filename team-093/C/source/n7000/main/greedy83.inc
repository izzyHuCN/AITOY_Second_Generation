/* Same blank, tie and repeat treatment as tasr_nemo_transcribe(dec=NULL). */
int greedy83(const tasr_nemo_t *m,const float *logits,int frames,char *text,int maxlen) {
    int prev=-1,len=0;
    if(!m || m->V!=1024 || frames<1 || frames>152)return -1;
    text[0]=0;
    for(int t=0;t<frames;t++){
        const float *row=logits+t*1025;
        int best=0;
        for(int v=1;v<=1024;v++)if(row[v]>row[best])best=v;
        if(best!=prev && best!=1024){
            const int n=m->tok_len[best];
            if(len+n+1>=maxlen)return -2;
            memcpy(text+len,m->tok[best],n);len+=n;text[len]=0;
        }
        prev=best;
    }
    if(text[0]==' ')memmove(text,text+1,strlen(text));
    return 0;
}
