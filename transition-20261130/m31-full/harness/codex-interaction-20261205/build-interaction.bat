@echo off
set IDF_PYTHON_ENV_PATH=C:\AITOY_NEW\Second_Generation\.tmp\idf55\tools\python_env\idf5.5_py3.12_env
set IDF_TOOLS_PATH=C:\AITOY_NEW\Second_Generation\.tmp\idf55\tools
set PATH=%IDF_PYTHON_ENV_PATH%\Scripts;C:\AITOY_NEW\Second_Generation\.tmp\idf55\esp-idf\tools;%PATH%
call C:\AITOY_NEW\Second_Generation\.tmp\idf55\esp-idf\export.bat > idf-export-final.log 2>&1
if errorlevel 1 exit /b %errorlevel%
idf.py -B build-interaction -D SDKCONFIG="%CD%\sdkconfig.play80" -DM31_IDLE_TEST=0 -DM31_MIC_FRONTEND_ALT=0 -DM31_CAPTURE_SAVE=0 -DM31_PCM_AB=0 -DM31_MEDIA_CANDIDATE=1 -DM31_R8_BENCH=0 -DM31_R8_CTRL_BENCH=0 -DM31_ASR_SELFTEST=0 -DM31_MIC_DUMP=0 -DM31_MIC_LOOPBACK=0 -DM31_MIC_GAIN_SWEEP=0 -DM31_MIC_SWEEP_AUTO=0 -DM31_MIC_TONE_SWEEP=0 -DM31_MIC_FIXED_REPLAY=0 -DM31_LIGHT_DIAG_BOOT=0 -DM31_LIGHT_RING_TEST=0 -DM31_I2C_SCAN_TEST=0 -DM31_R8_PHASE_BENCH=0 build > build-interaction.log 2>&1
exit /b %errorlevel%
