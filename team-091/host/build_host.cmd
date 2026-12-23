@echo off
setlocal
where cl >nul 2>&1 || (echo Open the x64 Native Tools Command Prompt for VS first.& exit /b 1)
pushd "%~dp0source\091\board"
set "T=fw\main"
cl /nologo /O2 /c /std:c++17 /EHsc /fp:strict /I"..\..\083\scores" /I"%T%" "%T%\rt84.cpp" "%T%\rank91.cpp"
if errorlevel 1 goto fail
cl /nologo /O2 /std:c11 /fp:strict /Drestrict=__restrict /D_CRT_SECURE_NO_WARNINGS /FI"..\..\win_host_compat.h" /I"..\..\083\scores" /I"%T%" /LD /Fe:"%~dp0host83.dll" host.c "%T%\engine.c" "%T%\score_port.c" "%T%\tinyasr.c" "%T%\kernels.c" "%T%\tinyasr_lm.c" "%T%\tasr_nemo.c" "%T%\tasr_seg.c" "%T%\front_port.c" rt84.obj rank91.obj
if errorlevel 1 goto fail
cl /nologo /LD /std:c++17 /EHsc /O2 /fp:strict /Fe:"%~dp0front90.dll" front90.cpp
if errorlevel 1 goto fail
popd
exit /b 0
:fail
popd
exit /b 1
