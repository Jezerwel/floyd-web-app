#pragma once
#include <driver/gpio.h>
inline void rtc_gpio_pullup_en(gpio_num_t) {}
inline void rtc_gpio_pulldown_dis(gpio_num_t) {}
inline void rtc_gpio_deinit(gpio_num_t) {}
