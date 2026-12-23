idf_component_register(
  SRCS "app.cpp" "rank93.cpp" "audio_io034.cpp" "tone034.cpp" "acoustic_chain.cpp" "tinyasr.c" "tasr_nemo.c" "tinyasr_lm.c" "kernels.c" "tasr_seg.c" "engine.c" "rt84.cpp" "front_port.c"
  INCLUDE_DIRS "."
  REQUIRES esp_timer esp_psram esp_driver_uart esp_system esp_app_format heap mbedtls hal esp_driver_i2c esp_driver_i2s esp_driver_gpio espressif__esp_codec_dev spi_flash fatfs sdmmc esp_driver_sdmmc)
target_compile_options(${COMPONENT_LIB} PRIVATE -fno-fast-math -ffp-contract=off -O3 -fstack-usage -Wno-unused-function)

target_compile_definitions(${COMPONENT_LIB} PRIVATE NF_DOT_MODE=0 NF_SILU_MODE=1 NANO_DSP_WT_FLOAT=1 NANO_DSP_CTRL_FLOAT=1 NANO_DSP_OPT_W_PRE=1 NANO_DSP_OPT_IFFT_ROW=1)

target_compile_definitions(${COMPONENT_LIB} PRIVATE T93_EARLY_DEFAULT=1 T93_WAKE_DEFAULT=0 C93_ROWS=1)
