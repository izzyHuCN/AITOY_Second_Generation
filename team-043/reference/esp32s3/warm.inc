// Prospective addition to run_dialog before turn.begin(), after RAM allocation.
// Never call a codec or advance a turn here. Invalid or partial banks are unusable.
static int warm43(){
    memset(cached,0,sizeof(cached));
    char command[96];
    int pos=0;
    printf("WARM43 size=%d\n",SIZE);
    while(pos<SIZE){
        fflush(stdout);
        int len=uart0_read_line(command,sizeof(command),3000);
        if(len<0)return -1;
        if(!strcmp(command,"!")){printf("WARM_CANCELLED\n");return -1;}
        int n=(SIZE-pos>8192)?8192:SIZE-pos;
        char want[64];snprintf(want,sizeof(want),"PART %d %d",pos,n);
        if(strcmp(command,want))return -1;
        printf("PART_READY %d\n",pos);fflush(stdout);
        if(uart0_read_bytes(cache+pos,n,3000)!=n)return -1;
        pos+=n;
        printf("PART_OK %d\n",pos);
    }
    if(fnv_bytes(fnv_init(),cache,SIZE)!=CACHE)return -1;
    for(int id=0;id<61;id++){
        if(lengths[id]<=0||lengths[id]>256000||offsets[id]<0||offsets[id]+bytes042(id)>SIZE)return -1;
        expand_audio(cache+offsets[id],lengths[id],g_pcm);
        if(fnv_bytes(fnv_init(),g_pcm,2*lengths[id])!=hashes[id])return -1;
        vTaskDelay(1);
    }
    memset(g_pcm,0,512000);
    for(int i=0;i<61;i++)cached[i]=true;
    printf("WARM_OK count=61 bytes=%d fnv=%016llX\n",SIZE,(unsigned long long)CACHE);
    return 0;
}
