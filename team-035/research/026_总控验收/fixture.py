from audit import *
root=P('<SG>/build026_codex_ascii')
src=r/'ZCode-D';app=root/'target';m=app/'main'
m.mkdir(parents=True,exist_ok=False)
for f in ['lat026.c','lat026.h']:(root/f).write_bytes((src/f).read_bytes())
for f in ['zq_core.h','zq_core.cpp']:(m/f).write_bytes((r/'ZCode-B/cpp'/f).read_bytes())
(m/'zd_core.h').write_bytes((d/'013/ZCode-B/core/zd_core.h').read_bytes())
(app/'sdkconfig.defaults').write_bytes((src/'target/sdkconfig.defaults').read_bytes())
(app/'CMakeLists.txt').write_text((src/'target/CMakeLists.txt').read_text(encoding='utf8').replace('project(hw_lat026)','idf_build_set_property(MINIMAL_BUILD ON)\nproject(hw_lat026)'),encoding='utf8')
(m/'CMakeLists.txt').write_text((src/'target/main/CMakeLists.txt').read_text().replace('"app_lat026.c"','"app_lat026.c" "zq_core.cpp"'))
test="""
#include "zq_core.h"
static ZqEngine engine;
static int probe_decoder(void){
 static const int32_t ids[]={1,2,3};
 static const uint32_t off[]={0,1,2,3};
 static const uint16_t reps[]={0,0,0};
 static const uint8_t intents[]={0,1,2};
 ZdConfig cfg={.chunk=8};
 ZdResult result;
 float x[4]={-4,-0.1f,-6,-7};
 int32_t fx[4];
 if(zq_init(&engine,ids,off,intents,reps,3,4,1,NULL,0,&cfg)!=0)return 0;
 if(zq_convert(x,1,4,fx)!=0)return 0;
 return zq_process(&engine,fx,1,4,&result)==0 && result.top3[0].index==0;
}
"""
s=(src/'target/main/app_lat026.c').read_text(encoding='utf8')
(m/'app_lat026.c').write_text(s.replace('void app_main(void)',test+'\nvoid app_main(void)').replace('    int64_t t0 =','    check(probe_decoder(),"Q12 smoke");\n    int64_t t0 ='),encoding='utf8')
env=(src/'scripts/build_target.bat').read_text(encoding='utf8')
env=env[env.index('set MSYSTEM='):env.index('cd /d S:')]
(root/'build.bat').write_text('@echo off\nsetlocal\n'+env+'cd /d "%~dp0target"\npython "%IDF_PATH%\\tools\\idf.py" -B build build\nexit /b %ERRORLEVEL%\n',encoding='ascii')
