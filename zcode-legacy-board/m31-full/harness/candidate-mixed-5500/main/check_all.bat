@echo off
call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul
cd /d C:\AITOY_NEW\Second_Generation\transition-20261130\m31-full\harness\integration-light\main
cl /nologo /O2 /DNANO_DSP_WT_FLOAT=1 /DNANO_DSP_CTRL_FLOAT=1 /I voice /I . /c voice\nano_dsp.c /Fo:%TEMP%\nano_stream.obj
if errorlevel 1 exit /b 1
cl /nologo /O2 /DNANO_DSP_WT_FLOAT=1 /DNANO_DSP_CTRL_FLOAT=1 /I voice /I . /c m31_tts.c /Fo:%TEMP%\m31_tts.obj
