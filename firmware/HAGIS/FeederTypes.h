// Types live in a header so the Arduino IDE's generated prototypes can see them.
#pragma once
#include <Arduino.h>

enum Direction : uint8_t { DIR_BRAKE, DIR_FORWARD, DIR_REVERSE };

struct Motor {
  uint8_t fwdPin;
  uint8_t revPin;
  uint8_t pwmPin;
  Direction dir;
  uint16_t speed;   // 0-1023, applied now
  uint16_t target;  // 0-1023, reached by ramping up
  uint32_t rampMs;  // time for a ramp from 0 to full
  uint32_t maxPercent;  // driver duty at speed 1023 (hard ceiling)
  // Keep last: positional initializers that omit them get DIR_BRAKE and 0.
  Direction lastDir;    // direction before the last brake
  uint32_t brakedAt;    // when that brake started
};

enum Phase : uint8_t { PHASE_IDLE, PHASE_PRE_SPIN, PHASE_FEEDING, PHASE_POST_SPIN, PHASE_JAM_CLEAR, PHASE_RESTING };

struct FeedJob {
  uint16_t augerSpeed;
  uint16_t impellerSpeed;
  uint32_t preMs;
  uint32_t feedMs;
  uint32_t postMs;
  const char* source;  // "app", "button", "schedule", "jam"
  // Keep last: positional initializers that omit it get 0.
  uint32_t restMs;     // 0 = feed once; > 0 = intermittent: rest this long, then feed again until stopped
};

struct Button {
  uint8_t pin;
  bool pressed;      // debounced
  bool lastReading;  // raw, true = pressed
  uint32_t changedAt;
};

struct Schedule {
  uint8_t hour;
  uint8_t minute;
  uint8_t daysMask;  // bit 0 = Sunday ... bit 6 = Saturday
  bool enabled;
  FeedJob job;
};

struct CommandBuffer {
  char json[512];
};
