#pragma once
#include <Arduino.h>
#define GPIO_OUT_W1TS_REG 1
#define GPIO_OUT_W1TC_REG 0
inline void REG_WRITE(int level, uint32_t mask) { for (int pin = 0; pin < 32; ++pin) if (mask & (1u << pin)) setPin(pin, level); }
