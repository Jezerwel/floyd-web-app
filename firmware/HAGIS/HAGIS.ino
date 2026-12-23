/*
  FeedFrendz HAGIS Mk. I firmware - ESP32-S3 SuperMini
  ------------------------------------------
  Talks to the HAGIS web app over Bluetooth LE (Web Bluetooth).

  Board:     "ESP32S3 Dev Module" (Boards Manager: "esp32" by Espressif Systems, FQBN esp32:esp32:esp32s3)
             Tools: USB CDC On Boot = Enabled (Serial goes over the USB-C port), Flash Size = 4MB.
  Libraries: ArduinoJson v7 (Library Manager). BLE comes with the board package.

  Hardware (checked against each part's datasheet)
    MCU      ESP32-S3 SuperMini, 3.3 V logic, powered from the mini 5 V buck on its 5V pin.
             Do not plug in USB while the 5 V buck powers the board.
    Battery  4S Molicel INR-18650-P26A: 14.4 V nominal, 16.8 V full, 10.0 V empty (2.5 V/cell).
    Driver   HC-160A S2 dual H-bridge: 9-30 V supply, 3.3/5 V inputs, PWM duty 0-98 %
             (above 98 % or below 9 V the module shuts off). Fed from the 20 A buck.
             Bench-tested with OPTO_INVERTED = false (ESP32 HIGH = driver HIGH).
    Impeller RS-775 12 V: about 1 A free running, about 30 A stalled.
    Auger    12 V 27 rpm geared motor.
    Isolation Six PC817 optocouplers, one per driver input (A, B, PA, a, b, Pa); no signal wire
             joins the ESP32 to the driver. Both bucks share the battery negative, so the grounds
             still meet at the battery. OPTO_INVERTED sets the polarity for all six.
             The PC817 is slow, so the PWM runs at 1 kHz instead of the driver's 15 kHz.
    Button   One momentary (self-reset) button to GND: starts a feed, and stops whatever is running.
    Clock    Optional DS3231 module with its own coin cell: keeps the time through a power cut.
             Power it from 3V3, never 5V: its pull-ups would put 5 V on the ESP32 pins.

  Wiring (SuperMini GPIO numbers; each line goes ESP32 -> PC817 -> driver)
    GPIO2 - Impeller Forward Enable (A)  GPIO6 - Auger Forward Enable (a)
    GPIO4 - Impeller Reverse Enable (B)  GPIO5 - Auger Reverse Enable (b)
    GPIO1 - Impeller PWM (PA)            GPIO7 - Auger PWM (Pa)
    GPIO8 - Button A (start / stop)
    GPIO9 - DS3231 SDA (optional)        GPIO10 - DS3231 SCL (optional)
  None of these are boot strapping pins (GPIO0, 3, 45, 46).

  Opto polarity (OPTO_INVERTED). Test: ESP32 unplugged, measure driver A to driver GND.
    About 0 V: output resistor goes to driver GND, ESP32 HIGH = driver HIGH -> OPTO_INVERTED = false.
               While the ESP32 is off or starting from power-on, the driver sees all inputs LOW:
               braked, 0 % PWM. After a crash the pins keep their last level until setup() runs.
    About 5 V: output resistor goes to driver 5 V, ESP32 HIGH = driver LOW  -> OPTO_INVERTED = true.
               While the ESP32 is off or resetting the driver sees A=B=1 and PA/Pa held HIGH.
               Check what the HC-160A does with A=B=1 before you trust this wiring.

  Enable pins (at the driver): A=0,B=0 brake | A=1,B=0 forward | A=0,B=1 reverse | A=1,B=1 never driven
  Button:       inverted logic, pressed = LOW (internal pull-up, wire button to GND)

  Behaviour
    Button A : when idle, start a feed with the defaults below. At any other time (single, scheduled
               or intermittent feed, or clearing a jam), stop.
    Feed     : 1. pre-spin  impeller only, at least FEED_MIN_PRE_MS (2.5 s) so its start current settles
               2. feeding   impeller + auger forward for the app's feed duration (button: 5 s)
               3. post-spin auger off, impeller on for 0.5 s to throw the seeds left in it
               4. idle      both motors braked
    Intermittent: a start_feed with restMs > 0 rests (both motors braked) after each feed, then feeds
               again, until stop_feed. The loop runs here, so it keeps going when the app disconnects.
               A rest is not idle, so the feeder does not deep-sleep during one.
    Speeds   : impeller capped at IMPELLER_MAX_PERCENT (75 %) driver duty, auger at AUGER_MAX_PERCENT.
    Clear jam: from the app only; auger in reverse, impeller braked.
    Speed-ups ramp over MOTOR_RAMP_*_MS so the RS-775 start current stays under the 20 A buck's limit.
    Stops and slow-downs apply at once.
    Schedules: stored in flash, run in local time once the web app has synced the clock. A schedule
               that comes due while the feeder is busy, or that a clock correction jumps over, is not
               fed later: it shows in the app as a failed feed, if the app is connected.
    Clock    : set by the app, and copied to the DS3231 if there is one. Every start reads it back, so
               schedules go on after a power cut. Without the module they wait for the app.
    Watchdog : if loop() hangs for 5 s, the driver enables go LOW (brake) and the ESP32 restarts.
    Sleep    : after SLEEP_IDLE_MS (5 min) with no feed and no app connected, the ESP32 deep-sleeps.
               Bluetooth is off while it sleeps. It wakes on Button A (that press only wakes it, it
               does not feed) or SLEEP_WAKE_EARLY_S before the next enabled schedule. The clock and
               schedules survive sleep; the sleep clock is less accurate, so a scheduled feed can be
               off by a little, and the app corrects the clock each time it connects. Motor lines are
               held at their off level during sleep. With USB plugged in, the serial port drops
               while it sleeps.

    Pairing  : the app needs the 6-digit code from the serial monitor once per phone. Up to 3 phones; a
               fourth replaces the oldest. Without the code a phone can only read the status: it gets no
               notifications, cannot send commands, and is disconnected after UNPAIRED_TIMEOUT_MS (90 s).
               To forget all phones (one was lost or sold): hold Button A while the feeder starts or wakes,
               and let go after 10 to 30 s. Then remove the feeder in each phone's Bluetooth settings too.

  BLE contract (service 4fafc201-1fb5-459e-8fcc-c5c9c331914b), same as the web app:
    ...9141 Command   WRITE   {"action":..., "parameters":{...}, "timestamp":...}
                              start_feed parameters: augerSpeed, impellerSpeed, preSpinMs, feedMs,
                              postSpinMs, restMs (optional; > 0 loops until stop_feed)
    ...9142 Response  NOTIFY  {"type":"control_response"|"error","data":{...}}
    ...9143 Telemetry NOTIFY  {"type":"sensor_data","data":{motorState, augerSpeed, impellerSpeed,
                                augerDirection, impellerDirection, buttonAPressed,
                                intermittent, phaseRemainingMs}}, as two messages with half of the
                                fields each: a phone with the smallest usual MTU (185) gets 182 bytes
    ...9144 Status    READ/NOTIFY
    ...9145 Schedules READ/WRITE  pages: uint16 LE index, uint16 LE total, <=480 bytes JSON
    ...9147 Time      WRITE   uint32 LE Unix seconds [+ int16 LE UTC offset in minutes]
    ...9148 Feed log  NOTIFY  {"type":"control_response","data":{"action":"feed_complete",...}}
  Speeds on the wire are 0-1023: 1023 is 75 % driver duty for the impeller, 98 % for the auger.
*/

#include <Arduino.h>
#include <ArduinoJson.h>
#include <BLEDevice.h>
#include <BLEServer.h>
#include <BLEUtils.h>
#include <BLESecurity.h>
#include <Preferences.h>
#include <Wire.h>
#include <driver/gpio.h>
#include <driver/rtc_io.h>
#include <esp_sleep.h>
#include <soc/gpio_reg.h>
#include <sys/time.h>
#include <time.h>
#include "FeederTypes.h"

#if !CONFIG_IDF_TARGET_ESP32S3
#error "Select the ESP32S3 Dev Module board (ESP32-S3 SuperMini) for HAGIS."
#elif !defined(CONFIG_NIMBLE_ENABLED)
#error "Use Espressif Arduino ESP32 3.3.13 with NimBLE enabled."
#endif

// ---------------------------------------------------------------- pins
// Every motor line goes through its own PC817 (see OPTO_INVERTED).
const uint8_t PIN_IMPELLER_FWD = 2;   // A
const uint8_t PIN_IMPELLER_REV = 4;   // B
const uint8_t PIN_IMPELLER_PWM = 1;   // PA
const uint8_t PIN_AUGER_FWD = 6;      // a
const uint8_t PIN_AUGER_REV = 5;      // b
const uint8_t PIN_AUGER_PWM = 7;      // Pa
const uint8_t PIN_CLOCK_SDA = 9;      // optional DS3231
const uint8_t PIN_CLOCK_SCL = 10;
const uint8_t PIN_BUTTON_A = 8;       // start / stop; also wakes the ESP32 from deep sleep
const uint8_t MOTOR_PINS[] = {PIN_IMPELLER_FWD, PIN_IMPELLER_REV, PIN_IMPELLER_PWM,
                              PIN_AUGER_FWD, PIN_AUGER_REV, PIN_AUGER_PWM};

// ---------------------------------------------------------------- settings
const uint16_t PWM_MAX = 1023;                 // web app speed range
// PC817 edges take tens of microseconds behind a pull-up; at 1 kHz they cost a few % of duty.
const uint32_t MOTOR_PWM_HZ = 1000;
const uint8_t MOTOR_PWM_BITS = 10;
const uint16_t PWM_FULL = (1u << MOTOR_PWM_BITS) - 1;                 // 1023 = always on
// Highest driver duty per motor; the app's 0-1023 scales onto 0..this. Hard safety ceilings.
// Impeller: 75 % (191/255 on the bench test). Auger: 98 %, the HC-160A switches itself off above that.
const uint32_t IMPELLER_MAX_PERCENT = 75;
const uint32_t AUGER_MAX_PERCENT = 98;
// Polarity of all six PC817 lines (enables and PWM). See "Opto polarity" in the header for the test.
// false (bench-tested): ESP32 HIGH = driver HIGH. true: every level is inverted.
const bool OPTO_INVERTED = false;
// Time for a speed-up from 0 to full. The RS-775 draws about 30 A stalled; the buck gives 20 A.
const uint32_t MOTOR_RAMP_IMPELLER_MS = 800;
const uint32_t MOTOR_RAMP_AUGER_MS = 300;
const uint32_t MOTOR_RAMP_TICK_MS = 10;
const uint16_t FEED_DEFAULT_AUGER = 512;       // 50 % of the app range, about 49 % duty
const uint16_t FEED_DEFAULT_IMPELLER = 1023;   // full app range = the 75 % impeller cap
// Impeller alone before the auger starts, so its start current settles. Feeds never use less.
const uint32_t FEED_MIN_PRE_MS = 2500;
const uint32_t FEED_DEFAULT_PRE_MS = FEED_MIN_PRE_MS;
const uint32_t FEED_DEFAULT_FEED_MS = 5000;    // Button A feed
const uint32_t FEED_DEFAULT_POST_MS = 500;     // impeller clears the last seeds
const uint32_t FEED_MAX_MS = 60000;            // 1 minute
const uint32_t REST_MAX_MS = 300000;           // 5 minutes, between intermittent feeds
const uint32_t SPIN_MAX_MS = 10000;
const uint16_t JAM_DEFAULT_SPEED = 768;
const uint32_t JAM_DEFAULT_MS = 2000;
const uint32_t JAM_MAX_MS = 10000;
const uint32_t DIRECTION_DEAD_TIME_MS = 500;   // brake time between forward and reverse (bench-tested)
const uint32_t DEBOUNCE_MS = 40;
const uint32_t TELEMETRY_DEFAULT_MS = 2000;
// Deep sleep after this long with no feed running and no app connected. The app says 5 minutes.
const uint32_t SLEEP_IDLE_MS = 5UL * 60UL * 1000UL;
// Wake this long before a scheduled feed, so the feeder is up and advertising when the minute starts.
const uint32_t SLEEP_WAKE_EARLY_S = 60;
// Only one phone can be connected at a time, so one that does not pair must make room for the owner.
const uint32_t UNPAIRED_TIMEOUT_MS = 90000;
const uint32_t WEAK_BOND_SETTLE_MS = 250;      // NimBLE still writes records just after pairing
// Hold Button A while the feeder starts or wakes, and let go in this window, to forget all phones.
// A stuck or wet button is never let go, so it cannot do this by itself.
const uint32_t FORGET_HOLD_MIN_MS = 10000;
const uint32_t FORGET_HOLD_MAX_MS = 30000;
// Used only until the web app sends the browser's UTC offset (minutes east of UTC).
const int16_t TZ_OFFSET_MINUTES_DEFAULT = 0;

const size_t MAX_SCHEDULES = 10;
const size_t SCHEDULE_BUFFER_MAX = 4096;
const size_t SCHEDULE_PAGE_PAYLOAD = 480;
const time_t TIME_VALID_AFTER = 1600000000;    // clock counts as synced after Sep 2020

#define SERVICE_UUID    "4fafc201-1fb5-459e-8fcc-c5c9c331914b"
#define CMD_UUID        "4fafc201-1fb5-459e-8fcc-c5c9c3319141"
#define RESPONSE_UUID   "4fafc201-1fb5-459e-8fcc-c5c9c3319142"
#define TELEMETRY_UUID  "4fafc201-1fb5-459e-8fcc-c5c9c3319143"
#define STATUS_UUID     "4fafc201-1fb5-459e-8fcc-c5c9c3319144"
#define SCHEDULES_UUID  "4fafc201-1fb5-459e-8fcc-c5c9c3319145"
#define TIME_UUID       "4fafc201-1fb5-459e-8fcc-c5c9c3319147"
#define FEEDLOG_UUID    "4fafc201-1fb5-459e-8fcc-c5c9c3319148"

// ---------------------------------------------------------------- motors
bool telemetryDirty = true;  // set when telemetry should be sent on the next loop
Motor impeller = {PIN_IMPELLER_FWD, PIN_IMPELLER_REV, PIN_IMPELLER_PWM, DIR_BRAKE, 0, 0, MOTOR_RAMP_IMPELLER_MS,
                  IMPELLER_MAX_PERCENT};
Motor auger = {PIN_AUGER_FWD, PIN_AUGER_REV, PIN_AUGER_PWM, DIR_BRAKE, 0, 0, MOTOR_RAMP_AUGER_MS,
               AUGER_MAX_PERCENT};

const char* directionName(Direction d) {
  return d == DIR_FORWARD ? "forward" : d == DIR_REVERSE ? "reverse" : "brake";
}

// Maps a 0-1023 speed to the ESP32 pin duty: scaled onto the motor's cap, inverted for the PC817.
uint32_t pinDutyFor(uint16_t speed, uint32_t maxPercent) {
  uint32_t maxDuty = (1u << MOTOR_PWM_BITS) * min<uint32_t>(maxPercent, 98) / 100u;
  uint32_t driverDuty = (uint32_t)min<uint16_t>(speed, PWM_MAX) * maxDuty / PWM_MAX;
  return OPTO_INVERTED ? PWM_FULL - driverDuty : driverDuty;
}

// Sets an enable line to the level the driver must see, through the PC817.
void writeEnable(uint8_t pin, bool driverHigh) {
  digitalWrite(pin, driverHigh != OPTO_INVERTED ? HIGH : LOW);
}

void writeSpeed(Motor& m, uint16_t speed) {
  m.speed = speed;
  ledcWrite(m.pwmPin, pinDutyFor(speed, m.maxPercent));
}

// Never drives both enables HIGH at the driver: both go LOW (brake) before the new one goes HIGH.
// Slow-downs and stops apply at once; speed-ups ramp in updateRamps().
void setMotor(Motor& m, Direction dir, uint16_t speed) {
  if (dir == DIR_BRAKE) speed = 0;
  if (speed > PWM_MAX) speed = PWM_MAX;
  if (dir != m.dir) {
    writeSpeed(m, 0);
    writeEnable(m.fwdPin, false);
    writeEnable(m.revPin, false);
    if (m.dir != DIR_BRAKE) {
      m.lastDir = m.dir;
      m.brakedAt = millis();
    }
    // Forward <-> reverse: brake for the whole dead time, also when a stop came in between.
    if (dir != DIR_BRAKE && m.lastDir != DIR_BRAKE && dir != m.lastDir) {
      uint32_t braked = millis() - m.brakedAt;
      if (braked < DIRECTION_DEAD_TIME_MS) delay(DIRECTION_DEAD_TIME_MS - braked);
    }
    if (dir == DIR_FORWARD) writeEnable(m.fwdPin, true);
    if (dir == DIR_REVERSE) writeEnable(m.revPin, true);
    m.dir = dir;
  }
  m.target = speed;
  if (speed < m.speed) writeSpeed(m, speed);
}

void rampMotor(Motor& m, uint32_t elapsedMs) {
  if (m.speed >= m.target) return;
  uint32_t step = max<uint32_t>(1, (uint32_t)PWM_MAX * elapsedMs / m.rampMs);
  writeSpeed(m, (uint16_t)min<uint32_t>(m.target, (uint32_t)m.speed + step));
  if (m.speed == m.target) telemetryDirty = true;  // report once the ramp settles
}

void updateRamps() {
  static uint32_t lastTick = 0;
  uint32_t now = millis();
  uint32_t elapsed = now - lastTick;
  if (elapsed < MOTOR_RAMP_TICK_MS) return;
  lastTick = now;
  // A stalled loop must not turn into one big jump in speed.
  elapsed = min<uint32_t>(elapsed, MOTOR_RAMP_TICK_MS * 3);
  rampMotor(impeller, elapsed);
  rampMotor(auger, elapsed);
}

void brakeAll() {
  setMotor(auger, DIR_BRAKE, 0);
  setMotor(impeller, DIR_BRAKE, 0);
}

// ---------------------------------------------------------------- feed sequence
Phase phase = PHASE_IDLE;
FeedJob job;
uint32_t phaseStartedAt = 0;
uint32_t jamDurationMs = 0;

const char* phaseName(Phase p) {
  switch (p) {
    case PHASE_PRE_SPIN: return "pre_spin";
    case PHASE_FEEDING: return "feeding";
    case PHASE_POST_SPIN: return "post_spin";
    case PHASE_JAM_CLEAR: return "jam_clear";
    case PHASE_RESTING: return "resting";
    default: return "idle";
  }
}

void applyPhaseOutputs() {
  switch (phase) {
    case PHASE_PRE_SPIN:
    case PHASE_POST_SPIN:
      setMotor(auger, DIR_BRAKE, 0);
      setMotor(impeller, DIR_FORWARD, job.impellerSpeed);
      break;
    case PHASE_FEEDING:
      setMotor(impeller, DIR_FORWARD, job.impellerSpeed);
      setMotor(auger, DIR_FORWARD, job.augerSpeed);
      break;
    case PHASE_JAM_CLEAR:
      setMotor(impeller, DIR_BRAKE, 0);
      setMotor(auger, DIR_REVERSE, job.augerSpeed);
      break;
    default:
      brakeAll();
      break;
  }
}

void enterPhase(Phase next) {
  phase = next;
  applyPhaseOutputs();
  phaseStartedAt = millis();  // after the outputs: a change of direction waits for the dead time
  telemetryDirty = true;
}

// ---------------------------------------------------------------- buttons (state)
Button buttonA = {PIN_BUTTON_A, false, false, 0};

// ---------------------------------------------------------------- BLE state
BLEServer* bleServer = nullptr;
BLECharacteristic* cmdChar = nullptr;
BLECharacteristic* responseChar = nullptr;
BLECharacteristic* telemetryChar = nullptr;
BLECharacteristic* statusChar = nullptr;
BLECharacteristic* schedulesChar = nullptr;
BLECharacteristic* timeChar = nullptr;
BLECharacteristic* feedLogChar = nullptr;

volatile bool bleConnected = false;
volatile bool bleTrusted = false;      // the connected phone has paired with the 6-digit code
volatile uint32_t bleConnectedAt = 0;
volatile bool dropWeakBond = false;    // a phone paired without the code: remove its bond
volatile uint32_t weakBondAt = 0;
ble_addr_t weakBondPeer;
volatile bool restartAdvertising = false;
volatile bool sendStatusSoon = false;
volatile bool commandOverflow = false;

QueueHandle_t commandQueue;

portMUX_TYPE scheduleMux = portMUX_INITIALIZER_UNLOCKED;
// Last accepted schedule JSON, served back page by page on READ.
uint8_t scheduleJson[SCHEDULE_BUFFER_MAX];
size_t scheduleJsonLen = 0;
uint16_t scheduleReadPage = 0;
// Incoming schedule pages, assembled in the BLE task and parsed in loop().
uint8_t scheduleRx[SCHEDULE_BUFFER_MAX];
size_t scheduleRxLen = 0;
uint16_t scheduleRxTotal = 0;
uint16_t scheduleRxNext = 0;
volatile bool scheduleRxReady = false;
volatile bool scheduleRxFailed = false;

volatile int16_t tzOffsetMinutes = TZ_OFFSET_MINUTES_DEFAULT;
volatile bool tzOffsetDirty = false;

Preferences prefs;
uint32_t telemetryIntervalMs = TELEMETRY_DEFAULT_MS;
uint32_t lastTelemetryAt = 0;

// ---------------------------------------------------------------- notifications
void sendJson(BLECharacteristic* characteristic, JsonDocument& doc) {
  char buffer[512];
  size_t length = serializeJson(doc, buffer, sizeof(buffer));
  characteristic->setValue((uint8_t*)buffer, length);
  if (bleTrusted) characteristic->notify();
}

void sendError(const char* message, const char* action = nullptr) {
  JsonDocument doc;
  doc["type"] = "error";
  doc["data"]["message"] = message;
  if (action) doc["data"]["action"] = action;
  sendJson(responseChar, doc);
  Serial.printf("[error] %s\n", message);
}

void sendControlResponse(const char* action, bool success) {
  JsonDocument doc;
  doc["type"] = "control_response";
  JsonObject data = doc["data"].to<JsonObject>();
  data["action"] = action;
  data["success"] = success;
  data["motorState"] = phaseName(phase);
  sendJson(responseChar, doc);
}

uint32_t phaseRemainingMs();  // defined with the feed actions below
bool inIntermittentLoop();    // defined with the buttons below

// Two messages, because a notification longer than the phone's MTU arrives cut off and is lost.
// Keep each one within 182 bytes.
void sendTelemetry() {
  JsonDocument doc;
  doc["type"] = "sensor_data";
  JsonObject data = doc["data"].to<JsonObject>();
  data["augerSpeed"] = auger.speed;
  data["impellerSpeed"] = impeller.speed;
  data["augerDirection"] = directionName(auger.dir);
  data["impellerDirection"] = directionName(impeller.dir);
  sendJson(telemetryChar, doc);

  data = doc["data"].to<JsonObject>();
  data["motorState"] = phaseName(phase);
  data["buttonAPressed"] = buttonA.pressed;
  data["intermittent"] = inIntermittentLoop();
  data["phaseRemainingMs"] = phaseRemainingMs();
  sendJson(telemetryChar, doc);
  lastTelemetryAt = millis();
  telemetryDirty = false;
}

void sendStatus() {
  JsonDocument doc;
  doc["type"] = "status";
  JsonObject data = doc["data"].to<JsonObject>();
  data["connected"] = true;
  data["firmware"] = "hagis-mk1-esp32s3-1.3";
  data["timeSynced"] = time(nullptr) > TIME_VALID_AFTER;
  sendJson(statusChar, doc);
}

void sendFeedComplete(const FeedJob& feed, bool success, const char* errorMessage) {
  JsonDocument doc;
  doc["type"] = "control_response";
  JsonObject data = doc["data"].to<JsonObject>();
  data["action"] = "feed_complete";
  data["success"] = success;
  data["augerSpeed"] = feed.augerSpeed;
  data["impellerSpeed"] = feed.impellerSpeed;
  data["feedMs"] = feed.feedMs;
  if (errorMessage) data["errorMessage"] = errorMessage;
  sendJson(feedLogChar, doc);
}

// ---------------------------------------------------------------- actions
bool isFeedPhase(Phase p) {
  return p == PHASE_PRE_SPIN || p == PHASE_FEEDING || p == PHASE_POST_SPIN;
}

bool startFeed(const FeedJob& next) {
  if (phase != PHASE_IDLE) return false;
  job = next;
  job.augerSpeed = min<uint16_t>(job.augerSpeed, PWM_MAX);
  job.impellerSpeed = min<uint16_t>(job.impellerSpeed, PWM_MAX);
  job.preMs = constrain(job.preMs, FEED_MIN_PRE_MS, SPIN_MAX_MS);
  job.feedMs = min(job.feedMs, FEED_MAX_MS);
  job.postMs = min(job.postMs, SPIN_MAX_MS);
  job.restMs = min(job.restMs, REST_MAX_MS);
  Serial.printf("[feed] start (%s) auger=%u impeller=%u feed=%lums rest=%lums\n", job.source,
                job.augerSpeed, job.impellerSpeed, (unsigned long)job.feedMs, (unsigned long)job.restMs);
  enterPhase(PHASE_PRE_SPIN);
  return true;
}

void startJamClear(uint16_t speed, uint32_t durationMs) {
  bool wasFeeding = isFeedPhase(phase);
  brakeAll();  // before the report: motors first, messages second
  if (wasFeeding) sendFeedComplete(job, false, "Stopped to clear a jam");
  job.augerSpeed = min<uint16_t>(speed, PWM_MAX);
  job.impellerSpeed = 0;
  job.source = "jam";
  jamDurationMs = min(durationMs, JAM_MAX_MS);
  Serial.printf("[jam] reverse auger for %lums\n", (unsigned long)jamDurationMs);
  enterPhase(PHASE_JAM_CLEAR);
}

// Time left in the current timed phase, for the app's countdown. 0 when idle.
uint32_t phaseRemainingMs() {
  uint32_t length = 0;
  switch (phase) {
    case PHASE_PRE_SPIN: length = job.preMs; break;
    case PHASE_FEEDING: length = job.feedMs; break;
    case PHASE_POST_SPIN: length = job.postMs; break;
    case PHASE_RESTING: length = job.restMs; break;
    case PHASE_JAM_CLEAR: length = jamDurationMs; break;
    default: return 0;
  }
  uint32_t elapsed = millis() - phaseStartedAt;
  return elapsed >= length ? 0 : length - elapsed;
}

void stopAll(const char* reason) {
  bool wasFeeding = isFeedPhase(phase);
  enterPhase(PHASE_IDLE);  // before the report: motors first, messages second
  if (wasFeeding) sendFeedComplete(job, false, reason);
  Serial.printf("[stop] %s\n", reason);
}

void updateSequence() {
  uint32_t elapsed = millis() - phaseStartedAt;
  switch (phase) {
    case PHASE_PRE_SPIN:
      if (elapsed >= job.preMs) enterPhase(PHASE_FEEDING);
      break;
    case PHASE_FEEDING:
      if (elapsed >= job.feedMs) enterPhase(PHASE_POST_SPIN);
      break;
    case PHASE_POST_SPIN:
      if (elapsed >= job.postMs) {
        // Intermittent feeds rest, then start the next cycle; other feeds end here.
        enterPhase(job.restMs > 0 ? PHASE_RESTING : PHASE_IDLE);
        sendFeedComplete(job, true, nullptr);
        Serial.println(job.restMs > 0 ? "[feed] cycle complete, resting" : "[feed] complete");
      }
      break;
    case PHASE_RESTING:
      if (elapsed >= job.restMs) enterPhase(PHASE_PRE_SPIN);
      break;
    case PHASE_JAM_CLEAR:
      if (elapsed >= jamDurationMs) {
        enterPhase(PHASE_IDLE);
        sendControlResponse("clear_jam", true);
      }
      break;
    default:
      break;
  }
}

// ---------------------------------------------------------------- buttons
// Returns true once per debounced press (HIGH -> LOW edge).
bool pollButton(Button& b) {
  bool reading = digitalRead(b.pin) == LOW;  // inverted logic: LOW = pressed
  if (reading != b.lastReading) {
    b.lastReading = reading;
    b.changedAt = millis();
  }
  if (reading != b.pressed && millis() - b.changedAt >= DEBOUNCE_MS) {
    b.pressed = reading;
    telemetryDirty = true;
    return b.pressed;
  }
  return false;
}

bool inIntermittentLoop() {
  return phase != PHASE_IDLE && phase != PHASE_JAM_CLEAR && job.restMs > 0;
}

void updateButtons() {
  if (!pollButton(buttonA)) return;
  if (phase == PHASE_IDLE) {
    startFeed({FEED_DEFAULT_AUGER, FEED_DEFAULT_IMPELLER, FEED_DEFAULT_PRE_MS,
               FEED_DEFAULT_FEED_MS, FEED_DEFAULT_POST_MS, "button"});
  } else {  // someone at the feeder can always stop it without the app
    stopAll("Stopped with Button A");
  }
}

// ---------------------------------------------------------------- battery-backed clock (DS3231)
const uint8_t CLOCK_ADDRESS = 0x68;
const uint8_t CLOCK_REG_TIME = 0x00;     // 7 BCD registers: s, min, h, weekday, day, month, year; UTC here
const uint8_t CLOCK_REG_CONTROL = 0x0E;  // then the status register, 0x0F
const uint8_t CLOCK_STOPPED = 0x80;      // status bit: the chip lost power and its time is wrong
// Kept in the unused alarm registers right after the time. A new module can hold any time, often a
// local one; without this mark the feeder would trust it.
const uint8_t CLOCK_MARK[] = {0x48, 0x47};
volatile bool clockBackupDue = false;    // set by the Bluetooth task, written from loop()

uint8_t toBcd(int value) { return (uint8_t)(value / 10 * 16 + value % 10); }
int fromBcd(uint8_t bcd) { return (bcd >> 4) * 10 + (bcd & 0x0F); }

bool readClockChip(uint8_t reg, uint8_t* out, size_t length) {
  Wire.beginTransmission(CLOCK_ADDRESS);
  Wire.write(reg);
  if (Wire.endTransmission() != 0 || Wire.requestFrom(CLOCK_ADDRESS, length) != length) return false;
  for (size_t i = 0; i < length; ++i) out[i] = (uint8_t)Wire.read();
  return true;
}

bool writeClockChip(uint8_t reg, const uint8_t* data, size_t length) {
  Wire.beginTransmission(CLOCK_ADDRESS);
  Wire.write(reg);
  Wire.write(data, length);
  return Wire.endTransmission() == 0;
}

void saveClock() {
  time_t now = time(nullptr);
  struct tm utc;
  gmtime_r(&now, &utc);
  const uint8_t bytes[] = {toBcd(utc.tm_sec), toBcd(utc.tm_min), toBcd(utc.tm_hour), (uint8_t)(utc.tm_wday + 1),
                           toBcd(utc.tm_mday), toBcd(utc.tm_mon + 1), toBcd(utc.tm_year - 100),
                           CLOCK_MARK[0], CLOCK_MARK[1]};
  const uint8_t running[] = {0x00, 0x00};  // runs on the coin cell, no alarms; time is good
  bool saved = writeClockChip(CLOCK_REG_TIME, bytes, sizeof(bytes)) &&
               writeClockChip(CLOCK_REG_CONTROL, running, sizeof(running));
  Serial.println(saved ? "[clock] saved to the DS3231" : "[clock] no DS3231: a power cut will clear the clock");
}

void restoreClock() {
  uint8_t t[9], status;
  if (!readClockChip(CLOCK_REG_TIME, t, sizeof(t)) || !readClockChip(CLOCK_REG_CONTROL + 1, &status, 1)) {
    Serial.println("[clock] no DS3231 found");
    return;
  }
  int year = 2000 + fromBcd(t[6]), month = fromBcd(t[5] & 0x1F), day = fromBcd(t[4]);
  int hour = fromBcd(t[2]), minute = fromBcd(t[1]), second = fromBcd(t[0]);
  if ((status & CLOCK_STOPPED) || memcmp(t + 7, CLOCK_MARK, sizeof(CLOCK_MARK)) != 0 ||
      month < 1 || month > 12 || day < 1 || day > 31 || hour > 23 || minute > 59 || second > 59) {
    Serial.println("[clock] the DS3231 has no usable time: connect the app, and check its coin cell");
    return;
  }
  static const uint16_t daysBefore[] = {0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334};
  int years = year - 1970;
  // Every fourth year is a leap year from 1970 until 2099, which is as far as the chip counts.
  time_t days = years * 365 + (years + 1) / 4 + daysBefore[month - 1] + day - 1 + (month > 2 && year % 4 == 0);
  struct timeval tv = {days * 86400 + hour * 3600 + minute * 60 + second, 0};
  if (tv.tv_sec <= TIME_VALID_AFTER) return;
  settimeofday(&tv, nullptr);
  Serial.println("[clock] restored from the DS3231");
}

// ---------------------------------------------------------------- schedules
Schedule schedules[MAX_SCHEDULES];
size_t scheduleCount = 0;
// Local minutes (since 1970) of the last scheduled feeds, newest first. Kept in flash, so neither a
// restart nor a clock set back can run the same feed twice.
int32_t attemptedMinutes[MAX_SCHEDULES];
int32_t lastCheckedMinute = -1;

bool readSpeed(JsonVariantConst v, uint16_t& out) {
  if (!v.is<float>()) return false;
  float value = v.as<float>();
  if (value < 0 || value > PWM_MAX) return false;
  out = (uint16_t)value;
  return true;
}

bool readMs(JsonVariantConst v, uint32_t& out) {
  if (!v.is<float>()) return false;
  float value = v.as<float>();
  if (value < 0) return false;
  out = (uint32_t)min(value, 3600000.0f);  // startFeed() applies the real limits
  return true;
}

// The auger would push feed into a stopped impeller.
bool feedsWithoutImpeller(const FeedJob& feed) {
  return feed.augerSpeed > 0 && feed.impellerSpeed == 0;
}
const char* const NO_IMPELLER_ERROR = "Impeller speed must be above 0.";

// Parses and validates a schedule list. Fills `out` only when the whole list is valid.
bool parseSchedules(const uint8_t* json, size_t length, Schedule* out, size_t& count, const char*& error) {
  JsonDocument doc;
  if (deserializeJson(doc, json, length)) { error = "Schedule JSON is invalid."; return false; }
  if (!doc.is<JsonArray>()) { error = "Schedules must be a JSON list."; return false; }
  JsonArrayConst list = doc.as<JsonArrayConst>();
  if (list.size() > MAX_SCHEDULES) { error = "The feeder supports at most 10 schedules."; return false; }

  count = 0;
  for (JsonObjectConst item : list) {
    Schedule s = {};
    const char* timeText = item["time"] | "";
    const char* days = item["daysOfWeek"] | "";
    int hour = -1, minute = -1;
    if (strlen(timeText) != 5 || sscanf(timeText, "%d:%d", &hour, &minute) != 2 ||
        hour < 0 || hour > 23 || minute < 0 || minute > 59) {
      error = "Schedule time must be HH:MM."; return false;
    }
    for (const char* p = days; *p; ++p) {
      if (*p >= '0' && *p <= '6') s.daysMask |= 1 << (*p - '0');
    }
    if (!item["enabled"].is<bool>() ||
        !readSpeed(item["augerSpeed"], s.job.augerSpeed) ||
        !readSpeed(item["impellerSpeed"], s.job.impellerSpeed) ||
        !readMs(item["preSpinMs"], s.job.preMs) ||
        !readMs(item["feedMs"], s.job.feedMs) ||
        !readMs(item["postSpinMs"], s.job.postMs)) {
      error = "Schedule has missing or out-of-range fields."; return false;
    }
    s.hour = hour;
    s.minute = minute;
    s.enabled = item["enabled"].as<bool>();
    s.job.source = "schedule";
    out[count++] = s;
  }
  return true;
}

void storeScheduleJson(const uint8_t* json, size_t length) {
  portENTER_CRITICAL(&scheduleMux);
  memcpy(scheduleJson, json, length);
  scheduleJsonLen = length;
  scheduleReadPage = 0;
  portEXIT_CRITICAL(&scheduleMux);
}

void loadSchedulesFromFlash() {
  static uint8_t buffer[SCHEDULE_BUFFER_MAX];
  size_t length = prefs.getBytesLength("sched");
  if (length == 0 || length > sizeof(buffer)) length = 0;
  else length = prefs.getBytes("sched", buffer, sizeof(buffer));

  const char* error = nullptr;
  if (length > 0 && parseSchedules(buffer, length, schedules, scheduleCount, error)) {
    storeScheduleJson(buffer, length);
  } else {
    scheduleCount = 0;
    storeScheduleJson((const uint8_t*)"[]", 2);
  }
  Serial.printf("[schedules] %u loaded\n", (unsigned)scheduleCount);
}

void handleScheduleUpload() {
  if (scheduleRxFailed) {
    scheduleRxFailed = false;
    sendError("Schedule upload failed: pages arrived out of order or exceeded 4096 bytes.", "set_schedules");
  }
  if (!scheduleRxReady) return;

  Schedule parsed[MAX_SCHEDULES];
  size_t count = 0;
  const char* error = nullptr;
  bool valid = parseSchedules(scheduleRx, scheduleRxLen, parsed, count, error);
  // Checked here and not in parseSchedules(): at boot, one such schedule must not drop the others.
  for (size_t i = 0; valid && i < count; ++i) {
    if (feedsWithoutImpeller(parsed[i].job)) { error = NO_IMPELLER_ERROR; valid = false; }
  }
  if (!valid) {
    sendError(error, "set_schedules");
  } else if (prefs.putBytes("sched", scheduleRx, scheduleRxLen) != scheduleRxLen) {
    sendError("The feeder could not save schedules to flash.", "set_schedules");
  } else {
    memcpy(schedules, parsed, sizeof(Schedule) * count);
    scheduleCount = count;
    storeScheduleJson(scheduleRx, scheduleRxLen);
    Serial.printf("[schedules] %u saved\n", (unsigned)count);
    sendControlResponse("set_schedules", true);
  }
  scheduleRxReady = false;
}

void loadAttemptedMinutes() {
  if (prefs.getBytes("attempted", attemptedMinutes, sizeof(attemptedMinutes)) == sizeof(attemptedMinutes)) return;
  for (int32_t& minute : attemptedMinutes) minute = -1;
}

bool wasAttempted(int32_t minuteKey) {
  for (int32_t minute : attemptedMinutes) if (minute == minuteKey) return true;
  return false;
}

void rememberAttempt(int32_t minuteKey) {
  memmove(attemptedMinutes + 1, attemptedMinutes, sizeof(attemptedMinutes) - sizeof(attemptedMinutes[0]));
  attemptedMinutes[0] = minuteKey;
  prefs.putBytes("attempted", attemptedMinutes, sizeof(attemptedMinutes));
}

// The enabled schedule for a local minute, or nullptr.
const Schedule* scheduleAt(int32_t minuteKey) {
  int weekday = (minuteKey / 1440 + 4) % 7;  // 1 Jan 1970 was a Thursday; 0 = Sunday
  for (size_t i = 0; i < scheduleCount; ++i) {
    const Schedule& s = schedules[i];
    if (s.enabled && s.hour * 60 + s.minute == minuteKey % 1440 && (s.daysMask & (1 << weekday))) return &s;
  }
  return nullptr;
}

void runSchedules() {
  time_t now = time(nullptr);
  if (now < TIME_VALID_AFTER) return;  // clock not synced yet
  int32_t minuteKey = (int32_t)((now + (time_t)tzOffsetMinutes * 60) / 60);

  // The clock jumped ahead: report the feeds it jumped over. Never feed late, nobody expects it then.
  if (lastCheckedMinute >= 0 && minuteKey - lastCheckedMinute <= 1440) {
    for (int32_t missed = lastCheckedMinute + 1; missed < minuteKey; ++missed) {
      const Schedule* s = scheduleAt(missed);
      if (s && !wasAttempted(missed)) sendFeedComplete(s->job, false, "Missed: the clock was corrected");
    }
  }
  lastCheckedMinute = minuteKey;

  // The feeder attempts one scheduled feed per minute, including across list edits.
  const Schedule* due = scheduleAt(minuteKey);
  if (!due || wasAttempted(minuteKey)) return;
  // Saved before the motors start: a crash during the feed must not repeat it after the restart.
  rememberAttempt(minuteKey);
  if (startFeed(due->job)) return;
  // No retry: it could start the motors just after someone pressed Stop.
  Serial.println("[schedules] skipped: feeder busy");
  sendFeedComplete(due->job, false, "Skipped: the feeder was busy");
}

// ---------------------------------------------------------------- deep sleep
uint32_t lastActivityAt = 0;

// Seconds until the next enabled schedule, or -1 when there is none or the clock is not synced.
int32_t secondsToNextSchedule() {
  time_t now = time(nullptr);
  if (now < TIME_VALID_AFTER) return -1;
  time_t local = now + (time_t)tzOffsetMinutes * 60;
  time_t dayStart = local - local % 86400;
  int weekday = (int)((dayStart / 86400 + 4) % 7);  // 1 Jan 1970 was a Thursday; 0 = Sunday
  int32_t best = -1;
  for (size_t i = 0; i < scheduleCount; ++i) {
    const Schedule& s = schedules[i];
    if (!s.enabled) continue;
    for (int day = 0; day < 8; ++day) {
      if (!(s.daysMask & (1 << ((weekday + day) % 7)))) continue;
      time_t at = dayStart + (time_t)day * 86400 + s.hour * 3600 + s.minute * 60;
      if (at + 59 < local) continue;
      if (at < local) at = local;  // due in this very minute
      if (best < 0 || at - local < best) best = (int32_t)(at - local);
      break;
    }
  }
  return best;
}

// Returns without sleeping when a scheduled feed is due soon or Button A is held.
void enterDeepSleep() {
  int32_t wait = secondsToNextSchedule();
  if (wait >= 0 && wait <= (int32_t)SLEEP_WAKE_EARLY_S + 30) return;
  if (digitalRead(PIN_BUTTON_A) == LOW) return;  // would wake again at once

  if (wait > 0) Serial.printf("[sleep] sleeping, waking in %lds for the next schedule\n",
                              (long)(wait - SLEEP_WAKE_EARLY_S));
  else Serial.println("[sleep] sleeping until Button A is pressed");
  Serial.flush();

  // Hold every motor line at its off level while the ESP32 sleeps.
  brakeAll();
  ledcDetach(PIN_IMPELLER_PWM);
  ledcDetach(PIN_AUGER_PWM);
  for (uint8_t pin : {PIN_IMPELLER_PWM, PIN_AUGER_PWM}) {
    pinMode(pin, OUTPUT);
    digitalWrite(pin, OPTO_INVERTED ? HIGH : LOW);
  }
  for (uint8_t pin : MOTOR_PINS) gpio_hold_en((gpio_num_t)pin);

  // Button A pulls GPIO8 LOW. The RTC pull-up stands in for INPUT_PULLUP while the chip sleeps.
  rtc_gpio_pullup_en((gpio_num_t)PIN_BUTTON_A);
  rtc_gpio_pulldown_dis((gpio_num_t)PIN_BUTTON_A);
  esp_sleep_enable_ext0_wakeup((gpio_num_t)PIN_BUTTON_A, 0);
  if (wait > 0) esp_sleep_enable_timer_wakeup((uint64_t)(wait - SLEEP_WAKE_EARLY_S) * 1000000ULL);
  esp_deep_sleep_start();
}

void updateSleep() {
  if (bleTrusted || phase != PHASE_IDLE || scheduleRxReady) lastActivityAt = millis();
  if (millis() - lastActivityAt < SLEEP_IDLE_MS) return;
  enterDeepSleep();
  lastActivityAt = millis();  // did not sleep: check again after another idle period
}

// ---------------------------------------------------------------- commands
// A parameter that is left out keeps its default; one that is present must be valid.
bool optionalSpeed(JsonVariantConst v, uint16_t& out) { return v.isNull() || readSpeed(v, out); }
bool optionalMs(JsonVariantConst v, uint32_t& out) { return v.isNull() || readMs(v, out); }

void handleCommand(const char* json) {
  JsonDocument doc;
  if (deserializeJson(doc, json)) { sendError("Command JSON is invalid."); return; }
  const char* action = doc["action"] | "";
  JsonVariantConst params = doc["parameters"];

  if (strcmp(action, "start_feed") == 0) {
    FeedJob next = {FEED_DEFAULT_AUGER, FEED_DEFAULT_IMPELLER, FEED_DEFAULT_PRE_MS,
                    FEED_DEFAULT_FEED_MS, FEED_DEFAULT_POST_MS, "app"};
    if (!optionalSpeed(params["augerSpeed"], next.augerSpeed) ||
        !optionalSpeed(params["impellerSpeed"], next.impellerSpeed) ||
        !optionalMs(params["preSpinMs"], next.preMs) ||
        !optionalMs(params["feedMs"], next.feedMs) ||
        !optionalMs(params["postSpinMs"], next.postMs) ||
        !optionalMs(params["restMs"], next.restMs)) sendError("A feed setting is out of range.");
    else if (feedsWithoutImpeller(next)) sendError(NO_IMPELLER_ERROR);
    else if (startFeed(next)) sendControlResponse(action, true);
    else sendError("The feeder is busy.");
  } else if (strcmp(action, "stop_feed") == 0) {
    stopAll("Stopped from the app");
    sendControlResponse(action, true);
  } else if (strcmp(action, "clear_jam") == 0) {
    uint16_t speed = JAM_DEFAULT_SPEED;
    uint32_t duration = JAM_DEFAULT_MS;
    if (!optionalSpeed(params["speed"], speed) || !optionalMs(params["duration"], duration)) {
      sendError("A jam setting is out of range.");
    } else {
      startJamClear(speed, duration);
      sendControlResponse(action, true);
    }
  } else if (strcmp(action, "get_sensors") == 0) {
    sendTelemetry();
  } else if (strcmp(action, "ping") == 0) {
    sendControlResponse(action, true);
  } else if (strcmp(action, "set_sensor_interval") == 0) {
    long interval = params["interval"] | (long)TELEMETRY_DEFAULT_MS;
    telemetryIntervalMs = constrain(interval, 1000L, 60000L);
    sendControlResponse(action, true);
  } else if (strcmp(action, "get_schedules") == 0) {
    sendControlResponse(action, true);  // the app reads the schedules characteristic
  } else {
    sendError("This command is not supported by the HAGIS feeder firmware.");
  }
}

// ---------------------------------------------------------------- BLE callbacks
class ServerCallbacks : public BLEServerCallbacks {
  void onConnect(BLEServer*) {
    bleTrusted = false;
    bleConnectedAt = millis();
    bleConnected = true;
    sendStatusSoon = true;
    portENTER_CRITICAL(&scheduleMux);
    scheduleReadPage = 0;
    portEXIT_CRITICAL(&scheduleMux);
  }
  void onDisconnect(BLEServer*) {
    bleConnected = false;
    bleTrusted = false;
    restartAdvertising = true;
  }
};

class CommandCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* c) {
    CommandBuffer buffer;
    size_t length = min(c->getLength(), sizeof(buffer.json) - 1);
    memcpy(buffer.json, c->getData(), length);
    buffer.json[length] = '\0';
    if (xQueueSend(commandQueue, &buffer, 0) != pdTRUE) commandOverflow = true;  // it may have been a Stop
  }
};

class TimeCallbacks : public BLECharacteristicCallbacks {
  void onWrite(BLECharacteristic* c) {
    size_t length = c->getLength();
    const uint8_t* d = c->getData();
    if (length < 4) return;
    uint32_t seconds = d[0] | (d[1] << 8) | (d[2] << 16) | ((uint32_t)d[3] << 24);
    if (length >= 6) {  // before the clock: a valid clock must not run with an old offset
      tzOffsetMinutes = (int16_t)(d[4] | (d[5] << 8));
      tzOffsetDirty = true;
    }
    struct timeval tv = {(time_t)seconds, 0};
    settimeofday(&tv, nullptr);
    clockBackupDue = true;
    sendStatusSoon = true;
  }
};

class ScheduleCallbacks : public BLECharacteristicCallbacks {
  // Each READ returns the next page; the cursor wraps after the last page.
  void onRead(BLECharacteristic* c) {
    static uint8_t page[4 + SCHEDULE_PAGE_PAYLOAD];
    portENTER_CRITICAL(&scheduleMux);
    uint16_t total = max<size_t>(1, (scheduleJsonLen + SCHEDULE_PAGE_PAYLOAD - 1) / SCHEDULE_PAGE_PAYLOAD);
    uint16_t index = scheduleReadPage % total;
    size_t offset = (size_t)index * SCHEDULE_PAGE_PAYLOAD;
    size_t length = min(SCHEDULE_PAGE_PAYLOAD, scheduleJsonLen - offset);
    page[0] = index & 0xff;
    page[1] = index >> 8;
    page[2] = total & 0xff;
    page[3] = total >> 8;
    memcpy(page + 4, scheduleJson + offset, length);
    scheduleReadPage = (index + 1) % total;
    portEXIT_CRITICAL(&scheduleMux);
    c->setValue(page, 4 + length);
  }

  void onWrite(BLECharacteristic* c) {
    size_t length = c->getLength();
    const uint8_t* d = c->getData();
    if (scheduleRxReady || length < 4) { scheduleRxFailed = true; return; }
    uint16_t index = d[0] | (d[1] << 8);
    uint16_t total = d[2] | (d[3] << 8);
    size_t payload = length - 4;
    if (index == 0) {
      scheduleRxLen = 0;
      scheduleRxTotal = total;
      scheduleRxNext = 0;
    }
    if (total == 0 || total != scheduleRxTotal || index != scheduleRxNext ||
        scheduleRxLen + payload > SCHEDULE_BUFFER_MAX) {
      scheduleRxTotal = 0;  // drop the rest of this upload
      scheduleRxFailed = true;
      return;
    }
    memcpy(scheduleRx + scheduleRxLen, d + 4, payload);
    scheduleRxLen += payload;
    scheduleRxNext++;
    if (scheduleRxNext == scheduleRxTotal) scheduleRxReady = true;
  }
};

BLECharacteristic* addCharacteristic(BLEService* service, const char* uuid, uint32_t properties) {
  if (properties & BLECharacteristic::PROPERTY_WRITE) {
    properties |= BLECharacteristic::PROPERTY_WRITE_ENC | BLECharacteristic::PROPERTY_WRITE_AUTHEN;
  }
  return service->createCharacteristic(uuid, properties);
}

class OwnerPairingCallbacks : public BLESecurityCallbacks {
  uint32_t onPassKeyRequest() override { return UINT32_MAX; }  // The feeder is display-only.
  bool onConfirmPIN(uint32_t) override { return false; }
  bool onSecurityRequest() override { return true; }
  void onPassKeyNotify(uint32_t passkey) override {
    Serial.printf("[ble] Enter this pairing code on your phone: %06lu\n", (unsigned long)passkey);
  }
  void onAuthenticationComplete(ble_gap_conn_desc* connection, int status) override {
    // Also runs when a phone that paired earlier connects again.
    bool encrypted = status == 0 && connection->sec_state.encrypted;
    bleTrusted = encrypted && connection->sec_state.authenticated;
    Serial.println(bleTrusted ? "[ble] Pairing complete" : "[ble] Pairing failed");
    if (bleTrusted) sendStatusSoon = true;
    if (encrypted && !bleTrusted) {
      weakBondPeer = connection->peer_id_addr;
      weakBondAt = millis();
      dropWeakBond = true;
    }
  }
};

bool hasOwnerBond(const ble_addr_t& peer) {
  struct ble_store_key_sec key = {};
  struct ble_store_value_sec bond;
  key.peer_addr = peer;
  return ble_store_read_our_sec(&key, &bond) == 0 && bond.authenticated;
}

// NimBLE keeps 3 bonds and 8 notification subscriptions. By default it makes room by unpairing the
// oldest phone, even for a stranger that paired without the code. Here only a code makes room.
class OwnerBondStore : public BLEDeviceCallbacks {
  int onStoreStatus(struct ble_store_status_event* event, void* arg) override {
    if (event->event_code != BLE_STORE_EVENT_OVERFLOW) return 0;
    const union ble_store_value* value = event->overflow.value;
    switch (event->overflow.obj_type) {
      case BLE_STORE_OBJ_TYPE_OUR_SEC:
      case BLE_STORE_OBJ_TYPE_PEER_SEC:
        if (!value->sec.authenticated) return BLE_HS_ESTORE_CAP;
        return ble_store_util_status_rr(event, arg);  // a fourth paired phone replaces the oldest
      case BLE_STORE_OBJ_TYPE_CCCD: {
        if (!hasOwnerBond(value->cccd.peer_addr)) return BLE_HS_ESTORE_CAP;
        // Drop one subscription of another phone; the app subscribes again each time it connects.
        struct ble_store_key_cccd key = {};  // zero address and handle match every record
        struct ble_store_value_cccd other;
        for (; ble_store_read_cccd(&key, &other) == 0; ++key.idx) {
          if (ble_addr_cmp(&other.peer_addr, &value->cccd.peer_addr) != 0) return ble_store_delete_cccd(&key);
        }
        return BLE_HS_ESTORE_CAP;
      }
      default:
        return BLE_HS_ESTORE_CAP;  // address map, client features: not worth a paired phone
    }
  }
};

void updateBleTrust() {
  if (dropWeakBond && millis() - weakBondAt >= WEAK_BOND_SETTLE_MS) {
    dropWeakBond = false;
    ble_addr_t peer = weakBondPeer;
    ble_gap_unpair(&peer);
    Serial.println("[ble] removed a phone that paired without the code");
  }
  if (bleConnected && !bleTrusted && millis() - bleConnectedAt >= UNPAIRED_TIMEOUT_MS) {
    bleConnectedAt = millis();
    Serial.println("[ble] disconnecting a phone that did not pair");
    bleServer->disconnect(bleServer->getConnId());
  }
}

void forgetAllPhones() {
  ble_addr_t peers[CONFIG_BT_NIMBLE_MAX_BONDS];
  int count = 0;
  if (ble_store_util_bonded_peers(peers, &count, CONFIG_BT_NIMBLE_MAX_BONDS) == 0) {
    for (int i = 0; i < count; ++i) ble_gap_unpair(&peers[i]);  // also ends its connection
  }
  ble_store_clear();
  Serial.println("[ble] forgot all paired phones");
}

bool forgetHoldPending = false;  // Button A was already held when the feeder started or woke
uint32_t forgetHoldFrom = 0;

void updateForgetHold() {
  if (!forgetHoldPending || digitalRead(PIN_BUTTON_A) == LOW) return;
  forgetHoldPending = false;
  uint32_t held = millis() - forgetHoldFrom;
  if (held >= FORGET_HOLD_MIN_MS && held <= FORGET_HOLD_MAX_MS) forgetAllPhones();
}

void setupBle() {
  char chipId[7];
  snprintf(chipId, sizeof(chipId), "%06llX", (unsigned long long)(ESP.getEfuseMac() & 0xFFFFFF));
  String name = String("HAGIS-") + chipId;

  BLEDevice::setDeviceCallbacks(new OwnerBondStore());
  BLEDevice::init(name.c_str());
  BLEDevice::setSecurityCallbacks(new OwnerPairingCallbacks());
  BLESecurity::setAuthenticationMode(true, true, true);  // Bonding, MITM, Secure Connections.
  ble_hs_cfg.sm_sc_only = 1;
  BLESecurity::setCapability(ESP_IO_CAP_OUT);
  BLESecurity::setInitEncryptionKey();
  BLESecurity::setRespEncryptionKey();
  BLESecurity::setPassKey(false);
  BLESecurity::regenPassKeyOnConnect(true);
  BLESecurity::setForceAuthentication(false);  // Start pairing when the phone tries a protected write.
  BLEDevice::setMTU(517);
  bleServer = BLEDevice::createServer();
  bleServer->setCallbacks(new ServerCallbacks());

  BLEService* service = bleServer->createService(BLEUUID(SERVICE_UUID), 32);
  cmdChar = addCharacteristic(service, CMD_UUID, BLECharacteristic::PROPERTY_WRITE);
  responseChar = addCharacteristic(service, RESPONSE_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  telemetryChar = addCharacteristic(service, TELEMETRY_UUID, BLECharacteristic::PROPERTY_NOTIFY);
  statusChar = addCharacteristic(service, STATUS_UUID,
                                 BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_NOTIFY);
  schedulesChar = addCharacteristic(service, SCHEDULES_UUID,
                                    BLECharacteristic::PROPERTY_READ | BLECharacteristic::PROPERTY_READ_ENC |
                                    BLECharacteristic::PROPERTY_READ_AUTHEN | BLECharacteristic::PROPERTY_WRITE);
  timeChar = addCharacteristic(service, TIME_UUID, BLECharacteristic::PROPERTY_WRITE);
  feedLogChar = addCharacteristic(service, FEEDLOG_UUID, BLECharacteristic::PROPERTY_NOTIFY);

  cmdChar->setCallbacks(new CommandCallbacks());
  timeChar->setCallbacks(new TimeCallbacks());
  schedulesChar->setCallbacks(new ScheduleCallbacks());
  service->start();
  sendStatus();

  // A 128-bit UUID and the name do not fit together in 31 bytes:
  // service UUID goes in the advertisement, the name in the scan response.
  BLEAdvertising* advertising = BLEDevice::getAdvertising();
  BLEAdvertisementData advData;
  advData.setFlags(0x06);  // general discoverable, BLE only
  advData.setCompleteServices(BLEUUID(SERVICE_UUID));
  BLEAdvertisementData scanData;
  scanData.setName(name.c_str());
  advertising->setAdvertisementData(advData);
  advertising->setScanResponseData(scanData);
  BLEDevice::startAdvertising();
  Serial.printf("[ble] advertising as %s\n", name.c_str());
}

// ---------------------------------------------------------------- setup / loop
// Firmware from before the rename to HAGIS kept schedules and the UTC offset under "floyd".
// Copy them to "hagis" once, so a reflash keeps the feeder's schedules.
void migrateLegacyPrefs() {
  Preferences legacy;
  if (!legacy.begin("floyd", true)) return;  // read-only open fails when nothing was stored there
  bool hasSched = legacy.isKey("sched");
  bool hasTz = legacy.isKey("tz");
  bool copied = true;
  if (hasSched || hasTz) {
    Preferences current;
    copied = current.begin("hagis", false);
    if (hasSched && !current.isKey("sched")) {
      static uint8_t buffer[SCHEDULE_BUFFER_MAX];
      size_t length = legacy.getBytes("sched", buffer, sizeof(buffer));
      copied = length > 0 && current.putBytes("sched", buffer, length) == length && copied;
    }
    if (hasTz && !current.isKey("tz")) copied = current.putShort("tz", legacy.getShort("tz")) > 0 && copied;
    current.end();
  }
  legacy.end();
  if (!hasSched && !hasTz) return;
  if (!copied) return;  // keep the old copy and try again at the next start
  legacy.begin("floyd", false);
  legacy.clear();
  legacy.end();
  Serial.println("[prefs] moved saved schedules from the old Floyd storage");
}

// Runs in the watchdog interrupt when loop() hangs. The restart that follows does not reset the GPIOs,
// so without this the motors would run on until setup(). Registers only: flash may be unavailable here.
extern "C" void IRAM_ATTR esp_task_wdt_isr_user_handler(void) {
  const uint32_t enables = (1u << PIN_IMPELLER_FWD) | (1u << PIN_IMPELLER_REV) |
                           (1u << PIN_AUGER_FWD) | (1u << PIN_AUGER_REV);
  REG_WRITE(OPTO_INVERTED ? GPIO_OUT_W1TS_REG : GPIO_OUT_W1TC_REG, enables);
}

void setup() {
  // Motors off before anything else: driver enables LOW (brake) and driver PWM 0,
  // which is ESP32 pin HIGH on every line when the PC817s invert.
  const uint8_t enables[] = {PIN_IMPELLER_FWD, PIN_IMPELLER_REV, PIN_AUGER_FWD, PIN_AUGER_REV};
  for (uint8_t pin : enables) {
    pinMode(pin, OUTPUT);
    writeEnable(pin, false);
  }
  const uint8_t pwms[] = {PIN_IMPELLER_PWM, PIN_AUGER_PWM};
  for (uint8_t pin : pwms) {
    pinMode(pin, OUTPUT);
    digitalWrite(pin, OPTO_INVERTED ? HIGH : LOW);
  }
  // After deep sleep the lines are still held at their off level: release them now they are set.
  for (uint8_t pin : MOTOR_PINS) gpio_hold_dis((gpio_num_t)pin);
  Serial.begin(115200);
#if ARDUINO_USB_CDC_ON_BOOT
  Serial.setTxTimeoutMs(10);  // an open but unread serial monitor must not hold up loop()
#endif
  if (!ledcAttach(PIN_IMPELLER_PWM, MOTOR_PWM_HZ, MOTOR_PWM_BITS) ||
      !ledcAttach(PIN_AUGER_PWM, MOTOR_PWM_HZ, MOTOR_PWM_BITS) ||
      !ledcWrite(PIN_IMPELLER_PWM, pinDutyFor(0, IMPELLER_MAX_PERCENT)) ||
      !ledcWrite(PIN_AUGER_PWM, pinDutyFor(0, AUGER_MAX_PERCENT))) {
    for (;;) {
      Serial.println("[motor] Could not initialize PWM. Motors remain braked.");
      delay(1000);
    }
  }
  rtc_gpio_deinit((gpio_num_t)PIN_BUTTON_A);  // back to a normal GPIO after a Button A wake
  pinMode(PIN_BUTTON_A, INPUT_PULLUP);

  delay(200);
  Serial.println("\nFeedFrendz HAGIS Mk. I (ESP32-S3 SuperMini)");
  // A button that is already LOW at start (held, stuck or wet) must be released before it can feed.
  buttonA.pressed = buttonA.lastReading = digitalRead(PIN_BUTTON_A) == LOW;
  forgetHoldPending = buttonA.pressed;
  forgetHoldFrom = millis();
  esp_sleep_wakeup_cause_t wake = esp_sleep_get_wakeup_cause();
  if (wake == ESP_SLEEP_WAKEUP_EXT0) {
    // The press that woke the feeder only wakes it: treat it as already seen so it does not feed.
    buttonA.pressed = true;
    buttonA.lastReading = true;
    Serial.println("[sleep] woken by Button A");
  } else if (wake == ESP_SLEEP_WAKEUP_TIMER) {
    Serial.println("[sleep] woken for a scheduled feed");
  }
  Serial.printf("Impeller cap %lu%%, auger cap %lu%%, opto %s\n", (unsigned long)IMPELLER_MAX_PERCENT,
                (unsigned long)AUGER_MAX_PERCENT, OPTO_INVERTED ? "inverted" : "direct");

  commandQueue = xQueueCreate(4, sizeof(CommandBuffer));
  migrateLegacyPrefs();
  prefs.begin("hagis", false);
  tzOffsetMinutes = prefs.getShort("tz", TZ_OFFSET_MINUTES_DEFAULT);
  Wire.begin(PIN_CLOCK_SDA, PIN_CLOCK_SCL);
  restoreClock();
  loadSchedulesFromFlash();
  loadAttemptedMinutes();
  setupBle();
  enableLoopWDT();
}

void loop() {
  CommandBuffer command;
  while (xQueueReceive(commandQueue, &command, 0) == pdTRUE) handleCommand(command.json);
  if (commandOverflow) {  // after the queue, so a waiting start cannot run after this stop
    commandOverflow = false;
    stopAll("Stopped: too many commands at once");
    sendError("Too many commands at once. The feeder stopped.");
  }

  updateForgetHold();
  updateBleTrust();
  updateButtons();
  updateSequence();
  updateRamps();
  handleScheduleUpload();
  updateSleep();

  static uint32_t lastScheduleCheck = 0;
  if (millis() - lastScheduleCheck >= 1000) {
    lastScheduleCheck = millis();
    runSchedules();
  }

  if (tzOffsetDirty) {
    tzOffsetDirty = false;
    prefs.putShort("tz", tzOffsetMinutes);
  }
  if (clockBackupDue) {
    clockBackupDue = false;
    saveClock();
  }
  if (sendStatusSoon) {
    sendStatusSoon = false;
    sendStatus();
  }
  if (restartAdvertising) {
    restartAdvertising = false;
    delay(100);
    BLEDevice::startAdvertising();
    Serial.println("[ble] disconnected, advertising again");
  }
  if (telemetryDirty || (bleTrusted && millis() - lastTelemetryAt >= telemetryIntervalMs)) {
    sendTelemetry();
  }
}
