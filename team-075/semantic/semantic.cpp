// English text -> answer-group candidate. The only runtime context is an unexpired parent group.
// This code grants no playback. A selected ID alone has no evidence for a spelling correction.
#include <stdint.h>
#include <initializer_list>
#include <string.h>
#include "table.inc"
#ifdef S75_HOST
#define ABI extern "C" __declspec(dllexport)
#else
#define ABI extern "C"
#endif
namespace {
enum Why {NoMatch=0,Literal=1,Concept=2,Correction=3,Context=4,Polarity=5,Ambiguous=6,Malformed=7,Identity=8};
constexpr int pack(int id,int route){return id|(route<<8);}
int finish(int id,int parent,int why){
    if(!id)return pack(0,NoMatch);
    if(parents[id]&&parents[id]!=parent)return pack(0,Context);
    return pack(id,why);
}
int literal(const char* s){
    int l=0,h=1000;
    while(l<h){int m=(l+h)/2;int diff=strcmp(s,words+offsets[m]);if(!diff)return groups[m];if(diff>0)l=m+1;else h=m;}
    return 0;
}
bool normalize(const char* src,char* b){
    int n=0; bool space=false;
    if(!src)return false;
    for(int i=0;i<256;i++){
        unsigned x=(unsigned char)src[i];
        if(!x){b[n]=0;return n!=0;}
        if(x>=65&&x<=90)x+=32;
        if(x>=128||x==34||x=='/')return false;
        if(x==39)continue;
        if((x>=97&&x<=122)||(x>=48&&x<=57)){
            if(n>187)return false;
            if(space&&n)b[n++]=' ';
            space=false;b[n++]=char(x);
        }else space=true;
    }
    return false;
}
struct Sentence {
    const char* s;
    bool has(const char* key) const {
        size_t n=strlen(key);
        for(auto p=s;(p=strstr(p,key))!=nullptr;++p)
            if((p==s||p[-1]==' ')&&(p[n]==0||p[n]==' '))return true;
        return false;
    }
    bool any(const char* pool)const{
        for(auto p=s;*p;){
            size_t n=strcspn(p," ");
            for(auto a=pool;*a;){
                size_t m=strcspn(a," ");
                if(m==n&&memcmp(p,a,n)==0)return true;
                a+=m;if(*a)++a;
            }
            p+=n;if(*p)++p;
        }
        return false;
    }
    bool only(const char* pool)const{
        for(auto p=s;*p;){
            size_t n=strcspn(p," ");bool ok=false;
            for(auto a=pool;*a;){
                size_t m=strcspn(a," ");
                if(m==n&&memcmp(p,a,n)==0){ok=true;break;}
                a+=m;if(*a)++a;
            }
            if(!ok)return false;
            p+=n;if(*p)++p;
        }
        return true;
    }
};
int route(const char* s,int parent,bool repaired){
    Sentence t{s};
    auto any=[&](const char* a){return t.any(a);};
    auto has=[&](const char* a){return t.has(a);};
    // Negative expressions in the original bank are known exceptions. Never strip a negator.
    int exact=literal(s);
    if(exact)return finish(exact,parent,repaired?Correction:Literal);
    if((has("wouldnt let me")||has("didnt let me")||has("wont let me"))&&any("join play")&&!any("not never"))return pack(EM07,Concept);
    if((has("cant stop")||has("cannot stop"))&&has("i")&&any("worrying nervous")&&!any("not never"))return pack(EM04,Concept);
    if((has("dont have")||has("have no"))&&any("friends friend")&&has("i")&&!has("want"))return pack(EM05,Concept);
    if(has("cant calm down")&&has("i")&&any("how help what")&&!any("not never"))return pack(EM11,Concept);
    if(has("they say no")&&has("if"))return finish(EM07_1,parent,Concept);
    if(has("don t")||has("isn t")||has("can t")||has("didn t")||has("wouldn t")||has("won t"))return pack(0,Polarity);
    if(any("not no never neither nor hardly nobody nothing nope without dont didnt isnt arent wasnt werent wont wouldnt couldnt shouldnt cant cannot doesnt havent hasnt aint"))return pack(0,Polarity);
    int pick=0;
    auto offer=[&](int group){if(!pick||pick==group)pick=group;else pick=-1;};
    bool christmas=any("christmas xmas"), halloween=has("halloween");
    if((christmas&&halloween)||any("playback volume songbook playlist music timer alarm pause stop skip repeat translate spelling spell joke recipe favorite favourite price buy dollars hurt injured kill emergency dangerous"))return pack(0,Ambiguous);
    bool question=any("what whats why who whos when whens how where wheres which could explain tell wondering makes does make curious is are can do");
    bool self=any("i im ive me id myself");
    bool third=any("he she hes shes his her him friend mom dad mother father sister brother they theyre someone boy girl kid");
    bool holiday=christmas||halloween;
    if(!holiday&&third&&!any("me")&&any("angry sad happy frightened lonely scared excited worried joyful nervous mad"))return pack(0,Ambiguous);
    if(any("died death broken pain dangerous doctor hospital hurt")||has("i am in trouble")||has("how old")||(has("last night")&&any("sky thunder rain")))return pack(0,Ambiguous);
    bool fear=any("scary scare scared scares afraid frightened frightens spooky creepy frightening terrified terrified");
    bool date=any("date when whens month december october calendar weekday")||has("what day")||has("which day");
    bool greet=any("greeting greetings greet wish wishes say merry");
    if(any("birthday christmases eve easter valentine thanksgiving hanukkah years countdown until days howlong")||has("how many")||has("how long")||has("how much")||has("what time"))return pack(0,Ambiguous);
    if(christmas){
        if(greet&&question)offer(CH06);
        if(any("tree trees ornaments decorate decorating")&&!any("grow grows age tall"))offer(CH04);
        if(any("gift gifts gifting present presents give giving card")&&!any("santa claus")&&any("good give make get idea ideas choose pick help should can could want wrap need"))offer(CH05);
        if(any("celebrate celebrating celebration traditions tradition activities fun enjoy do")&&!date&&!pick&&!any("santa carol carols sing gift gifts songs"))offer(CH02);
    }
    if(any("santa claus")&&(any("who whos explain about")||has("what is")||has("whats"))&&!any("where when live house eat elves reindeer wearing name wife real"))offer(CH03);
    if((any("carol carols caroling")||(has("christmas song")&&any("called call mean")))&&question&&!any("sing play lyrics")&&!halloween)offer(CH07);
    if(halloween&&fear&&self)offer(HW06);
    if((any("costume costumes outfit outfits")||has("dress up")||has("wear"))&&!christmas&&!fear&&(halloween||any("halloween costume costumes"))&&any("wear choose pick ideas idea help should could can need"))offer(HW03);
    if((has("trick or treat")||has("trick or treating"))&&question&&!any("after later time start finish where"))offer(HW04);
    if(any("lantern lanterns")&&any("jack pumpkin")&&question)offer(HW05);
    if(any("pumpkin pumpkins")&&any("face faces light lights glowing candle carved lit")&&question&&!any("make cut carve cook"))offer(HW05);
    if(halloween&&!date&&!pick&&!fear&&any("celebrate celebration traditions enjoy activities fun do"))offer(HW02);
    if(holiday&&date&&question&&!greet&&!any("santa party gift tree costume trick end start"))offer(christmas?CH01:HW01);
    if(!holiday){
        if(self&&(has("left out")||has("leave me out")||has("let me join")||has("join in")||has("play with them")||has("left me out")||has("excluded me"))&&any("left excluded out wont wouldnt refused"))offer(EM07);
        if(self&&any("miss missing homesick")&&!any("bus class school game train test chance time ball tooth key keys toy toys phone what"))offer(EM08);
        if(self&&any("mistake mistakes messed wrong failed error goofed")&&!has("wrong with")&&!has("wrong way"))offer(EM09);
        if(any("apologize apologise apology apologies sorry")&&any("say make help should how tell need want"))offer(EM10);
        if(self&&any("calming calm relax breathe breathing settle")&&any("down help need can could how ways want"))offer(EM11);
        if(self&&(has("by myself")||any("alone space privacy")||has("quiet time")||has("on my own"))&&any("want need like prefer can please wish"))offer(EM12);
        if(any("me im")&&(any("bully bullied bullying teased teasing")||has("picking on me")||has("pick on me")||has("making fun of me")))offer(EM13);
        if((any("nightmare nightmares")||(any("bad scary terrible awful frightening")&&any("dream dreams")))&&self&&!third)offer(EM14);
        if(self&&!third&&(has("feeling down")||has("feel down")||has("feel blue")||has("feel like crying"))&&!any("what why how rain sky"))offer(EM01);
        if(self&&!third&&(has("on my own")||has("by myself"))&&any("lonely sad"))offer(EM05);
        if(self&&!third&&(has("feel great")||has("feel good")||has("good mood")||has("so pleased")||has("over the moon")))offer(EM06);
        if(self&&!third&&(has("feel left out")||has("on my own"))&&any("out left"))offer(EM07);
        if((self||repaired||!strchr(s,' '))&&!third&&!any("if why what how because or but was used yesterday")&&
             t.only("i im am ive been getting feel feels feeling get right now today lately a little tiny bit kind of so really very extremely just super pretty quite too seriously totally still honestly actually real rather at the moment and much very sad unhappy miserable down blue upset angry mad furious annoyed frustrated cross scared afraid frightened nervous anxious worried worrying lonely alone happy glad joyful excited thrilled delighted cheerful scared terrified grumpy upset proud overjoyed really now")) {
            if(any("sad unhappy miserable down blue"))offer(EM01);
            if(any("angry mad furious annoyed frustrated cross grumpy"))offer(EM02);
            if(any("scared afraid frightened terrified"))offer(EM03);
            if(any("worried nervous anxious worrying"))offer(EM04);
            if(any("lonely alone"))offer(EM05);
            if(any("happy glad excited joyful thrilled delighted cheerful overjoyed"))offer(EM06);
        }
    }
    if(!holiday&&question&&!any("buy price tomorrow forecast joke game song poem draw picture story pet eat food name named color colour hot cold danger dangerous hurt dry distance tallest age size big fast times favorite favourite birthday")){
        bool rain=any("rain rains raining raindrops rainfall rainy");
        bool snow=any("snow snows snowing snowflake snowflakes");
        bool cloud=any("cloud clouds");
        bool wind=any("wind winds windy breeze breezes");
        bool thunder=any("thunder thunders thundering");
        bool cause=any("why how what whats make makes caused causes formed form forms happen happens come comes get turns");
        if(rain&&cause&&!any("stop last smell rainbow dark ride go frogs"))offer(SC01);
        if(snow&&cause&&!any("white melt melts melting color"))offer(SC03);
        if(cloud&&!rain&&!snow&&!thunder&&any("inside in made form forms contain holds water bits makes"))offer(SC02);
        if((wind&&cause&&!any("strong power turbine turbines mill") )||(any("air")&&any("moves move moving")&&cause&&!any("plane planes")))offer(SC04);
        if((thunder&&cause&&!any("light first before after") )||(has("lightning")&&any("noise sound loud")))offer(SC05);
        if(any("sky skies")&&any("blue bluish")&&cause&&!any("red pink gray grey orange green sunset night"))offer(SC06);
        if(has("night")&&any("dark darker darkness day daytime nighttime sunlight sun")&&cause&&!any("moon stars planets"))offer(SC07);
        if(has("sun")&&any("star stars")&&!any("bigger brighter hotter energy warm moon planets"))offer(SC08);
        if(has("moon")&&any("shine shines shining light bright glow glows glowing sunlight lights lit")&&!any("shape round full change changes"))offer(SC09);
        if(any("shadow shadows")&&cause&&!any("long longer short color change changes night"))offer(SC10);
        if(has("ice")&&any("float floats floating top surface")&&!any("melt melts cold"))offer(SC11);
        if(any("magnet magnets")&&any("work works pull attract attracts sticks stick metal magnetic")&&!any("fridge break broken make"))offer(SC12);
        if(any("echo echoes")||(any("voice sound")&&has("back")&&any("hear bounce bounces come coming")))offer(SC13);
        if(any("plant plants flower flowers seed seeds")&&any("sprout grow grows growing need")&&!any("light sunlight flowerpot bee bees"))offer(SC14);
        if(any("bees bee")&&any("flower flowers blossom blossoms")&&!any("color sting hurt kill"))offer(SC15);
        if(any("fish fishes")&&any("breathe breathing breath oxygen gills"))offer(SC16);
        if(any("sweat sweating sweaty perspire")&&cause&&any("i we people humans body skin get run"))offer(SC17);
    }
    if(!pick&&parent>0&&!holiday){
        if(has("every year")&&any("same always date day"))offer(CH01_1);
        if(has("have to")&&has("celebrate"))offer(CH02_1);
        if(any("lights bulbs")&&has("why"))offer(CH04_1);
        if(any("card cards")&&any("draw make create"))offer(CH05_1);
        if(any("stay staying")&&has("home"))offer(HW02_1);
        if(has("old")&&any("clothes clothing shirt"))offer(HW03_1);
        if(any("say tell")&&any("after next afterwards later"))offer(HW04_1);
        if(any("stay keep be")&&any("quiet silent"))offer(EM01_1);
        if(has("still")&&any("mad angry"))offer(EM02_1);
        if(any("prepare ready")&&question)offer(EM04_1);
        if(any("refuse refuses refused"))offer(EM07_1);
        if(has("try")&&any("again more"))offer(EM09_1);
        if(has("where")&&any("go goes end"))offer(SC01_1);
        if(any("first before")&&any("see flash light"))offer(SC05_1);
        if(any("big large huge")&&has("why"))offer(SC08_1);
        if(any("shape shapes")&&any("changes change look looks different"))offer(SC09_1);
        if(any("light sunlight")&&has("need"))offer(SC14_1);
    }
    if(pick<=0)return pack(0,pick?Ambiguous:NoMatch);
    return finish(pick,parent,repaired?Correction:Concept);
}
}
ABI int semantics75(const char *source,int parent){
    if(parent<0||parent>61)return pack(0,Malformed);
    char buf[192];
    if(!normalize(source,buf))return pack(0,Malformed);
    int id=literal(buf);if(id)return finish(id,parent,Literal);
    const char *last=nullptr;
    for(const char* lead:{"hey ","um ","please ","okay ","well ","excuse me ","can you tell me ","could you tell me ","no i mean ","i mean "}){
        auto n=strlen(lead);
        if(!strncmp(buf,lead,n)&&buf[n]){
            memmove(buf,buf+n,strlen(buf+n)+1);
            id=literal(buf);if(id)return finish(id,parent,Concept);
        }
    }
    const char *cuts[]={" no "," i mean "," sorry i mean "," actually "," instead i "," but now "," but i am "," but im "," scratch that "," wait i mean "," no wait "," sorry im "," sorry i am "};
    for(auto key:cuts){
        const char* x=buf;
        while((x=strstr(x,key))!=nullptr){x+=strlen(key);if(!last||last<x)last=x;}
    }
    if(last){
        auto r=route(last,parent,true);
        if((r&255)!=0)return r;
        return pack(0,Ambiguous);
    }
    return route(buf,parent,false);
}
ABI int candidate75(int id,int parent){
    if(id<1||id>1000||parent<0||parent>61)return pack(0,Malformed);
    return finish(top1[id],parent,Identity);
}
