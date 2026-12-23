#pragma once
#include <cstdint>
enum esp_sleep_wakeup_cause_t { ESP_SLEEP_WAKEUP_UNDEFINED, ESP_SLEEP_WAKEUP_EXT0, ESP_SLEEP_WAKEUP_TIMER };
inline esp_sleep_wakeup_cause_t wakeCause = ESP_SLEEP_WAKEUP_UNDEFINED;
inline int sleeps = 0;
inline esp_sleep_wakeup_cause_t esp_sleep_get_wakeup_cause() { return wakeCause; }
inline void esp_sleep_enable_ext0_wakeup(int, int) {}
inline void esp_sleep_enable_timer_wakeup(uint64_t) {}
inline void esp_deep_sleep_start() { ++sleeps; }
