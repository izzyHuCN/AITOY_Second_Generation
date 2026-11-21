idf_component_register(
    SRCS "app_main.c"
    INCLUDE_DIRS "."
    REQUIRES driver esp_adc esp_driver_gpio esp_driver_i2c esp_driver_i2s
)
