@echo off
rem 1-bit SD fallback for a board with a marginal DAT1..3 / slot.
setlocal
set MSYSTEM=
set PROCESSOR_ARCHITECTURE=AMD64
set IDF_PYTHON_ENV_PATH=C:\AITOY_NEW\Second_Generation\.tmp\idf55\tools\python_env\idf5.5_py3.12_env
set IDF_TOOLS_PATH=C:\AITOY_NEW\Second_Generation\.tmp\idf55\tools
set IDF_PATH=C:\AITOY_NEW\Second_Generation\.tmp\idf55\esp-idf
set PATH=%IDF_PYTHON_ENV_PATH%\Scripts;%IDF_PATH%\tools;%PATH%
call %IDF_PATH%\export.bat > idf-export-candidate-sd1bit.log 2>&1
if errorlevel 1 exit /b %errorlevel%
"%IDF_PYTHON_ENV_PATH%\Scripts\python.exe" %IDF_PATH%\tools\idf.py -B build-candidate-sd1bit -D SDKCONFIG="%CD%\sdkconfig.play80" -DM31_IDLE_TEST=0 -DM31_MIC_FRONTEND_ALT=0 -DM31_CAPTURE_SAVE=0 -DM31_PCM_AB=0 -DM31_MEDIA_CANDIDATE=1 -DM31_R8_BENCH=0 -DM31_R8_CTRL_BENCH=0 -DM31_ASR_SELFTEST=0 -DM31_MIC_DUMP=0 -DM31_MIC_LOOPBACK=0 -DM31_MIC_GAIN_SWEEP=0 -DM31_MIC_SWEEP_AUTO=0 -DM31_MIC_TONE_SWEEP=0 -DM31_MIC_FIXED_REPLAY=0 -DM31_LIGHT_DIAG_BOOT=0 -DM31_LIGHT_RING_TEST=0 -DM31_I2C_SCAN_TEST=0 -DM31_R8_PHASE_BENCH=0 -DM31_SD_1BIT=1 build > build-candidate-sd1bit.log 2>&1
exit /b %errorlevel%
