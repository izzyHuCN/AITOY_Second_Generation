set(APP_ES035_MODE "selftest" CACHE STRING "035 mode: selftest|record")
string(TOUPPER "${APP_ES035_MODE}" APP_ES035_MODE_UPPER)
idf_component_register(
    SRCS "app_es035.cpp" "../../acoustic_chain.cpp" "../../x1_model.cpp"
         "../../proto/x1_stream.cpp" "../../proto/x1_proto.cpp"
         "../../src/tone034.cpp" "../../src/capture034.cpp" "../../src/early_ops034.cpp"
         "../../src/audio_io034.cpp" "../../shared8.c" "../../coarse8.c"
         "../../zq_core.cpp" "../../lat026.c"
    INCLUDE_DIRS "." "../.." "../../gen" "../../proto" "../../src"
    EMBED_FILES "weights030.bin"
    REQUIRES esp_timer heap esp_psram esp_driver_i2s esp_driver_i2c esp_driver_gpio
    PRIV_REQUIRES espressif__esp_codec_dev
)
target_compile_definitions(${COMPONENT_LIB} PRIVATE APP_ES035_MODE_${APP_ES035_MODE_UPPER}=1)
