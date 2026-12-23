#!/usr/bin/env bash
# Runs the HAGIS sketch's tests on a computer (needs g++ with C++17, and curl the first time).
# Each test runs in its own process, so it starts like a feeder that was just powered on.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p build
json=build/ArduinoJson.h
version=7.4.2
if [ ! -f "$json" ]; then
  curl -fsSL "https://github.com/bblanchon/ArduinoJson/releases/download/v$version/ArduinoJson-v$version.h" -o "$json.part"
  mv "$json.part" "$json"
fi
"${CXX:-g++}" -std=gnu++17 -O1 -Wall -Wno-missing-field-initializers -DARDUINOJSON_ENABLE_ARDUINO_STRING=0 \
  -DARDUINOJSON_ENABLE_ARDUINO_STREAM=0 -DARDUINOJSON_ENABLE_ARDUINO_PRINT=0 -DARDUINOJSON_ENABLE_PROGMEM=0 \
  -Istubs -Ibuild test_hagis.cpp -o build/test_hagis
# xargs returns non-zero if any test fails.
./build/test_hagis | xargs -d '\n' -n 1 -P "$(getconf _NPROCESSORS_ONLN)" ./build/test_hagis
