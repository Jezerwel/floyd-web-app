// Fake hardware for running the HAGIS sketch on a computer. Time moves only when a test moves it.
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <ctime>
#include <deque>
#include <map>
#include <string>
#include <vector>
#include <sys/time.h>  // before the macros at the end
#define CONFIG_IDF_TARGET_ESP32S3 1
#define CONFIG_NIMBLE_ENABLED 1
#define CONFIG_BT_NIMBLE_MAX_BONDS 3
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define IRAM_ATTR
#define constrain(x, a, b) ((x) < (a) ? (a) : ((x) > (b) ? (b) : (x)))
using std::max;
using std::min;

inline std::vector<std::string> events;  // motors and messages, in the order they happened
inline uint32_t fakeMs = 0;
inline time_t fakeClock = 0;
inline int pins[64];
inline bool loopWatchdog = false;
inline uint32_t millis() { return fakeMs; }
inline void delay(uint32_t ms) { fakeMs += ms; }
inline int digitalRead(int pin) { return pins[pin]; }
inline void setPin(int pin, int value) {
  if (pins[pin] != value) events.push_back("pin" + std::to_string(pin) + "=" + std::to_string(value) + "@" + std::to_string(fakeMs));
  pins[pin] = value;
}
inline void digitalWrite(int pin, int value) { setPin(pin, value); }
inline void pinMode(int, int) {}
inline bool ledcAttach(int, uint32_t, int) { return true; }
inline void ledcDetach(int) {}
inline bool ledcWrite(int pin, uint32_t duty) { setPin(pin, (int)duty); return true; }
inline void enableLoopWDT() { loopWatchdog = true; }

struct FakeSerial {
  void begin(int) {}
  void flush() {}
  template <class... A> void printf(const char*, A...) {}
  void println(const char*) {}
};
inline FakeSerial Serial;
struct FakeEsp { uint64_t getEfuseMac() { return 0xAAAAAA; } };
inline FakeEsp ESP;
struct String : std::string {
  using std::string::string;
  String(const std::string& s) : std::string(s) {}
};
inline String operator+(const String& a, const char* b) { return String(std::string(a) + b); }

struct portMUX_TYPE {};
#define portMUX_INITIALIZER_UNLOCKED {}
#define portENTER_CRITICAL(m) (void)(m)
#define portEXIT_CRITICAL(m) (void)(m)
#define pdTRUE 1
struct FakeQueue { size_t capacity, size; std::deque<std::vector<uint8_t>> items; };
using QueueHandle_t = FakeQueue*;
inline QueueHandle_t xQueueCreate(size_t capacity, size_t size) { return new FakeQueue{capacity, size, {}}; }
inline int xQueueSend(QueueHandle_t q, const void* item, int) {
  if (q->items.size() >= q->capacity) return 0;
  const uint8_t* bytes = (const uint8_t*)item;
  q->items.emplace_back(bytes, bytes + q->size);
  return pdTRUE;
}
inline int xQueueReceive(QueueHandle_t q, void* item, int) {
  if (q->items.empty()) return 0;
  memcpy(item, q->items.front().data(), q->size);
  q->items.pop_front();
  return pdTRUE;
}
inline time_t fakeTime(void*) { return fakeClock; }
#define time(x) fakeTime(x)
#define settimeofday(tv, tz) (fakeClock = (tv)->tv_sec)
