@echo off
setlocal
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
if errorlevel 1 exit /b 1
set "W=C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\093\A\work"
set "B=%W%\build"
set "T=%W%\fw\main"
set "S=C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\083\scores"
set "U=C:\AITOY_NEW\Second_Generation\transition-20261208\source-led"
cd /d "%B%"
set "TEMP=%B%"
set "TMP=%B%"
cl /nologo /O2 /c /std:c++17 /EHsc /fp:strict /I"%S%" /I"%T%" "%T%\rt84.cpp" "%T%\rank92.cpp"
if errorlevel 1 exit /b 1
cl /nologo /O2 /std:c11 /fp:strict /Drestrict=__restrict /D_CRT_SECURE_NO_WARNINGS /FI"%U%\win_host_compat.h" /I"%S%" /I"%T%" /I"C:\AITOY_NEW\Second_Generation\transition-20261208\en-asr-target\specialized-asr\core-rebuild\真人定向采集\092\board\fw\main" /LD /Fe:host83.dll "%W%\board\host.c" "%T%\engine.c" "%T%\tinyasr.c" "%T%\kernels.c" "%T%\tinyasr_lm.c" "%T%\tasr_nemo.c" "%T%\tasr_seg.c" "%T%\front_port.c" rt84.obj rank92.obj
if errorlevel 1 exit /b 1
cl /nologo /LD /std:c++17 /EHsc /O2 /fp:strict /I"%W%" "%W%\board\front90.cpp"
if errorlevel 1 exit /b 1
echo BUILD_OK