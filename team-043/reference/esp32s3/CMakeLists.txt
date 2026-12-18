idf_component_register(
 SRCS "app.cpp" "../../acoustic_chain.cpp" "../../src/capture034.cpp" "../../shared8.c" "../../coarse8.c" "../../zq_core.cpp" "../../lat026.c" "../../src/tone034.cpp" "../../src/audio_io034.cpp" "../../x1_model3.cpp" "../../acoustic_chain3.cpp"
 INCLUDE_DIRS "." "../.." "../../gen" "../../src"
 EMBED_FILES "f80.bin"
 REQUIRES esp_timer heap esp_psram hal esp_driver_i2c esp_driver_i2s esp_driver_gpio
 PRIV_REQUIRES espressif__esp_codec_dev)
target_compile_options(${COMPONENT_LIB} PRIVATE -fno-fast-math -ffp-contract=off -fstack-usage)
target_compile_definitions(${COMPONENT_LIB} PRIVATE OPT=1)

set_source_files_properties("../../x1_model3.cpp" "../../acoustic_chain3.cpp" PROPERTIES COMPILE_OPTIONS "-O3;-fno-fast-math;-ffp-contract=off")
