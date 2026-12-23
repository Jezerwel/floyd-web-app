#pragma once
#include <Arduino.h>
inline std::map<std::string, std::vector<uint8_t>> flash;  // survives a fake restart
inline bool flashFails = false;                            // writes do not reach the flash
struct Preferences {
  std::string space;
  bool begin(const char* name, bool readOnly) {
    space = std::string(name) + "/";
    if (!readOnly) return true;
    auto it = flash.lower_bound(space);
    return it != flash.end() && it->first.compare(0, space.size(), space) == 0;
  }
  void end() {}
  bool isKey(const char* key) { return flash.count(space + key) > 0; }
  size_t getBytesLength(const char* key) { return isKey(key) ? flash[space + key].size() : 0; }
  size_t getBytes(const char* key, void* out, size_t size) {
    size_t length = getBytesLength(key);
    if (length == 0 || length > size) return 0;
    memcpy(out, flash[space + key].data(), length);
    return length;
  }
  size_t putBytes(const char* key, const void* in, size_t length) {
    if (flashFails) return 0;
    const uint8_t* bytes = (const uint8_t*)in;
    flash[space + key].assign(bytes, bytes + length);
    return length;
  }
  int16_t getShort(const char* key, int16_t fallback = 0) {
    int16_t value = fallback;
    getBytes(key, &value, sizeof(value));
    return value;
  }
  size_t putShort(const char* key, int16_t value) { return putBytes(key, &value, sizeof(value)); }
  void clear() {
    for (auto it = flash.begin(); it != flash.end();) it = it->first.compare(0, space.size(), space) == 0 ? flash.erase(it) : std::next(it);
  }
};
