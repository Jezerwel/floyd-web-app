#pragma once
#include <Arduino.h>
// A DS3231 clock chip that keeps its own time. Tests move `now` on during a power cut.
struct FakeClockChip {
  bool present = false, stopped = true, garbage = false;
  time_t now = 0;
  uint8_t mark[2] = {0, 0}, control = 0x80;
  static uint8_t bcd(int v) { return (uint8_t)(v / 10 * 16 + v % 10); }
  static int dec(uint8_t v) { return v / 16 * 10 + v % 16; }
  uint8_t read(int reg) const {
    if (garbage && reg < 7) return 0xFF;
    struct tm t; gmtime_r(&now, &t);
    const uint8_t r[] = {bcd(t.tm_sec), bcd(t.tm_min), bcd(t.tm_hour), (uint8_t)(t.tm_wday + 1), bcd(t.tm_mday), bcd(t.tm_mon + 1), bcd(t.tm_year - 100), mark[0], mark[1]};
    return reg < 9 ? r[reg] : reg == 0x0E ? control : reg == 0x0F ? (stopped ? 0x80 : 0) : 0;
  }
  void write(int reg, const std::vector<uint8_t>& d) {
    if (reg == 0 && d.size() >= 7) {
      struct tm t = {};
      t.tm_sec = dec(d[0]); t.tm_min = dec(d[1]); t.tm_hour = dec(d[2]); t.tm_mday = dec(d[4]); t.tm_mon = dec(d[5]) - 1; t.tm_year = dec(d[6]) + 100;
      now = timegm(&t);
      if (d.size() >= 9) { mark[0] = d[7]; mark[1] = d[8]; }
    }
    if (reg == 0x0E) { control = d[0]; if (d.size() > 1 && !(d[1] & 0x80)) stopped = false; }
  }
};
inline FakeClockChip clockChip;
struct FakeWire {
  std::vector<uint8_t> out;
  int reg = 0;
  bool begin(int, int) { return true; }
  void beginTransmission(uint8_t) { out.clear(); }
  size_t write(uint8_t b) { out.push_back(b); return 1; }
  size_t write(const uint8_t* d, size_t n) { out.insert(out.end(), d, d + n); return n; }
  uint8_t endTransmission() {
    if (!clockChip.present) return 2;
    reg = out[0];
    if (out.size() > 1) clockChip.write(reg, {out.begin() + 1, out.end()});
    return 0;
  }
  size_t requestFrom(uint8_t, size_t n) { return clockChip.present ? n : 0; }
  int read() { return clockChip.read(reg++); }
};
inline FakeWire Wire;
