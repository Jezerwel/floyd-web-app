// Runs the real sketch (setup() and loop()) against the fake hardware in stubs/.
// Each test gets a fresh "power-on": see the TEST macro and run.sh.
#include "../HAGIS/HAGIS.ino"
#include <cstdlib>
#include <functional>

static int failures = 0;
#define CHECK(condition) do { if (!(condition)) { ++failures; printf("    line %d: %s\n", __LINE__, #condition); } } while (0)

const time_t MONDAY = 1767571200;  // Mon 5 Jan 2026, 00:00 UTC
const time_t HOUR = 3600;
const int BUTTON = PIN_BUTTON_A;

void run(double seconds) {  // 10 ms per loop() pass
  static uint32_t clockMs = 0;
  for (uint32_t end = fakeMs + (uint32_t)(seconds * 1000); (int32_t)(end - fakeMs) > 0;) {
    uint32_t before = fakeMs;
    loop();
    fakeMs += 10;
    for (clockMs += fakeMs - before; clockMs >= 1000; clockMs -= 1000) { ++fakeClock; ++clockChip.now; }
  }
}
void write(BLECharacteristic* c, const std::string& bytes) { c->value.assign(bytes.begin(), bytes.end()); c->callbacks->onWrite(c); }
void command(const std::string& json) { write(cmdChar, json); }
void syncClock(time_t now, int16_t offset = 0) {
  std::string b(6, 0);
  uint32_t s = (uint32_t)now;
  memcpy(&b[0], &s, 4); memcpy(&b[4], &offset, 2);
  write(timeChar, b);
}
ble_addr_t phone(uint8_t id) { return ble_addr_t{0, {id, 1, 1, 1, 1, 1}}; }
void connectPhone(uint8_t id = 1) { bleServer->callbacks->onConnect(bleServer); (void)id; }
void authenticate(uint8_t id, bool withCode) {
  ble_gap_conn_desc d = {};
  d.sec_state.encrypted = 1; d.sec_state.authenticated = withCode; d.peer_id_addr = phone(id);
  BLEDevice::security->onAuthenticationComplete(&d, 0);
}
void connectOwner() { connectPhone(1); authenticate(1, true); run(0.05); }
void boot() { pins[BUTTON] = pins[BUTTON] == LOW && fakeMs ? LOW : HIGH; setup(); }
void forgetRam() {  // what a crash or reset loses; the clock and the flash stay
  for (int32_t& m : attemptedMinutes) m = -1;
  lastCheckedMinute = -1; phase = PHASE_IDLE; brakeAll(); scheduleCount = 0; buttonA = {PIN_BUTTON_A, false, false, 0};
}
std::string scheduleJsonFor(const char* time, int feedMs = 5000, int impellerSpeed = 1023) {
  return std::string("{\"id\":\"x\",\"label\":\"x\",\"time\":\"") + time + "\",\"daysOfWeek\":\"0,1,2,3,4,5,6\",\"augerSpeed\":512,\"impellerSpeed\":" +
    std::to_string(impellerSpeed) + ",\"preSpinMs\":2500,\"feedMs\":" + std::to_string(feedMs) + ",\"postSpinMs\":500,\"enabled\":true}";
}
void upload(const std::string& list) { write(schedulesChar, std::string("\0\0\1\0", 4) + list); run(0.05); }
int count(BLECharacteristic* c, const std::string& text) { int n = 0; for (auto& m : c->notified) n += m.find(text) != std::string::npos; return n; }
int errors(const std::string& text = "") { int n = 0; for (auto& m : responseChar->notified) n += m.find("\"error\"") != std::string::npos && m.find(text) != std::string::npos; return n; }
int feeds() { return count(feedLogChar, "\"success\":true"); }
bool motorsBraked() { return !pins[PIN_IMPELLER_FWD] && !pins[PIN_IMPELLER_REV] && !pins[PIN_AUGER_FWD] && !pins[PIN_AUGER_REV]; }
int eventIndex(const std::string& start) { for (size_t i = 0; i < events.size(); ++i) if (events[i].compare(0, start.size(), start) == 0) return (int)i; return -1; }
long eventTime(const std::string& start) { int i = eventIndex(start); return i < 0 ? -1 : atol(events[i].c_str() + events[i].find('@') + 1); }

std::map<std::string, std::function<void()>> tests;
struct Register { Register(const char* name, std::function<void()> body) { tests[name] = body; } };
#define JOIN2(a, b) a##b
#define JOIN(a, b) JOIN2(a, b)
#define TEST(name) static void JOIN(test, __LINE__)(); static Register JOIN(reg, __LINE__)(name, JOIN(test, __LINE__)); static void JOIN(test, __LINE__)()

TEST("a normal feed runs all phases and reports success") {
  boot(); connectOwner();
  command("{\"action\":\"start_feed\",\"parameters\":{\"feedMs\":3000}}"); run(1);
  CHECK(pins[PIN_IMPELLER_FWD] == HIGH && pins[PIN_AUGER_FWD] == LOW);
  run(2.5); CHECK(pins[PIN_AUGER_FWD] == HIGH);
  run(4); CHECK(motorsBraked()); CHECK(feeds() == 1);
}
TEST("FW-1 a crash during a scheduled feed does not repeat it after the restart") {
  boot(); connectOwner(); syncClock(MONDAY + 8 * HOUR - 3); upload("[" + scheduleJsonFor("08:00") + "]");
  run(8); CHECK(phase == PHASE_FEEDING);
  forgetRam(); setup(); connectOwner(); run(20);
  CHECK(phase == PHASE_IDLE && motorsBraked()); CHECK(feeds() == 0);
}
TEST("FW-2 a button that is LOW at power-on does not feed until it is released and pressed") {
  fakeMs = 1; pins[BUTTON] = LOW; boot(); run(2); CHECK(phase == PHASE_IDLE);
  pins[BUTTON] = HIGH; run(1); CHECK(phase == PHASE_IDLE);
  pins[BUTTON] = LOW; run(1); CHECK(phase == PHASE_PRE_SPIN);
}
TEST("FW-3 a hung loop() brakes the motors and restarts") {
  boot(); CHECK(loopWatchdog);
  connectOwner(); command("{\"action\":\"start_feed\"}"); run(4); CHECK(!motorsBraked());
  esp_task_wdt_isr_user_handler(); CHECK(motorsBraked());
}
TEST("FW-4 a clock set back does not repeat feeds that already ran") {
  boot(); connectOwner(); syncClock(MONDAY + 17 * HOUR - 5); upload("[" + scheduleJsonFor("17:00") + "," + scheduleJsonFor("17:30") + "]");
  run(31 * 60); CHECK(feeds() == 2);
  syncClock(MONDAY + 17 * HOUR - 5); run(31 * 60); CHECK(feeds() == 2);
  syncClock(MONDAY + 41 * HOUR - 5); run(60); CHECK(feeds() == 3);  // tomorrow still feeds
}
TEST("FW-5 out-of-range command values are refused, missing ones keep their defaults") {
  boot(); connectOwner();
  for (const char* p : {"\"augerSpeed\":-1", "\"feedMs\":-1", "\"impellerSpeed\":65536", "\"feedMs\":\"0\"", "\"restMs\":true", "\"impellerSpeed\":0"}) {
    command(std::string("{\"action\":\"start_feed\",\"parameters\":{") + p + "}}"); run(0.1); CHECK(phase == PHASE_IDLE);
  }
  CHECK(errors() == 6);
  command("{\"action\":\"clear_jam\",\"parameters\":{\"speed\":-1}}"); run(0.1); CHECK(phase == PHASE_IDLE); CHECK(errors() == 7);
  command("{\"action\":\"start_feed\",\"parameters\":{\"feedMs\":1e30}}"); run(0.1);
  CHECK(phase == PHASE_PRE_SPIN && job.feedMs == FEED_MAX_MS && job.augerSpeed == FEED_DEFAULT_AUGER);
}
TEST("FW-5 a schedule without the impeller is refused at upload but does not drop the others at boot") {
  boot(); connectOwner(); upload("[" + scheduleJsonFor("08:00", 5000, 0) + "]"); CHECK(errors("Impeller") == 1); CHECK(scheduleCount == 0);
  std::string stored = "[" + scheduleJsonFor("08:00", 5000, 0) + "," + scheduleJsonFor("09:00") + "]";
  flash["hagis/sched"].assign(stored.begin(), stored.end()); setup(); CHECK(scheduleCount == 2);
}
TEST("FW-6 a schedule that comes due during another feed is reported, not started later") {
  boot(); connectOwner(); syncClock(MONDAY + 17 * HOUR - 10); upload("[" + scheduleJsonFor("17:00", 7000) + "]");
  command("{\"action\":\"start_feed\",\"parameters\":{\"feedMs\":2000,\"restMs\":60000}}"); run(20);
  CHECK(count(feedLogChar, "Skipped: the feeder was busy") == 1); CHECK(count(feedLogChar, "7000") == 1);
  command("{\"action\":\"stop_feed\"}"); run(30); CHECK(phase == PHASE_IDLE);
}
TEST("FW-7 Stop and Clear jam brake before they report") {
  for (const char* action : {"stop_feed", "clear_jam"}) {
    boot(); connectOwner(); command("{\"action\":\"start_feed\"}"); run(4); events.clear();
    command(std::string("{\"action\":\"") + action + "\"}"); run(0.05);
    int brake = eventIndex("pin" + std::to_string(PIN_IMPELLER_FWD) + "=0"), report = eventIndex("notify");
    CHECK(brake >= 0 && report > brake);
    command("{\"action\":\"stop_feed\"}"); run(1);
  }
}
TEST("FW-7 a full command queue stops the feeder") {
  boot(); connectOwner(); command("{\"action\":\"start_feed\"}"); run(4);
  for (int i = 0; i < 4; ++i) command("{\"action\":\"ping\"}");
  command("{\"action\":\"stop_feed\"}");  // does not fit
  run(0.05); CHECK(phase == PHASE_IDLE && motorsBraked()); CHECK(errors("Too many commands") == 1);
}
TEST("FW-8 a reversal waits for the dead time even with a stop in between, and runs its full time") {
  boot(); connectOwner(); command("{\"action\":\"start_feed\"}"); run(4); events.clear();
  command("{\"action\":\"stop_feed\"}"); command("{\"action\":\"clear_jam\",\"parameters\":{\"duration\":1000}}"); run(3);
  std::string fwd = "pin" + std::to_string(PIN_AUGER_FWD) + "=0", rev = "pin" + std::to_string(PIN_AUGER_REV);
  CHECK(eventTime(rev + "=1") - eventTime(fwd) >= (long)DIRECTION_DEAD_TIME_MS);
  CHECK(eventTime(rev + "=0") - eventTime(rev + "=1") >= 1000);
}
TEST("FW-9 the feeder does not fall asleep in the minute a feed is due") {
  for (int second = 0; second < 59; ++second) {
    boot(); flash.clear(); sleeps = 0; connectOwner(); syncClock(MONDAY + 7 * HOUR); upload("[" + scheduleJsonFor("08:00") + "]");
    fakeClock = MONDAY + 8 * HOUR + second; enterDeepSleep(); CHECK(sleeps == 0);
  }
  fakeClock = MONDAY + 8 * HOUR + 120; enterDeepSleep(); CHECK(sleeps == 1);
}
TEST("FW-10 a feed the clock jumped over is reported, not run late") {
  boot(); connectOwner(); syncClock(MONDAY + 7 * HOUR + 59 * 60); upload("[" + scheduleJsonFor("08:00") + "]"); run(5);
  syncClock(MONDAY + 8 * HOUR + 90); run(10);
  CHECK(count(feedLogChar, "Missed") == 1); CHECK(phase == PHASE_IDLE); CHECK(feeds() == 0);
  syncClock(MONDAY + 30 * 24 * HOUR); run(5); CHECK(count(feedLogChar, "Missed") == 1);  // a first sync is no jump
}
TEST("FW-11 old storage is kept until its copy is saved") {
  std::string stored = "[" + scheduleJsonFor("08:00") + "]";
  flash["floyd/sched"].assign(stored.begin(), stored.end());
  flashFails = true; boot(); CHECK(flash.count("floyd/sched") == 1);
  flashFails = false; setup(); CHECK(flash.count("floyd/sched") == 0); CHECK(scheduleCount == 1);
}
TEST("BT-1 every notification fits a phone with MTU 185") {
  boot(); connectOwner(); syncClock(MONDAY + 8 * HOUR - 3); upload("[" + scheduleJsonFor("08:00", 60000) + "]"); run(3);
  command("{\"action\":\"start_feed\",\"parameters\":{\"feedMs\":60000,\"restMs\":300000}}"); run(90);
  command("{\"action\":\"stop_feed\"}"); run(0.1);
  command("{\"action\":\"start_feed\",\"parameters\":{\"feedMs\":60000,\"restMs\":300000}}"); run(90);
  command("{\"action\":\"clear_jam\"}"); run(0.1); command("{\"action\":\"nope\"}"); run(5);
  size_t longest = 0, seen = 0;
  for (auto* c : {responseChar, telemetryChar, statusChar, feedLogChar}) for (auto& m : c->notified) { longest = max(longest, m.size()); ++seen; }
  CHECK(seen > 50); CHECK(longest <= 182); CHECK(count(telemetryChar, "\"motorState\":\"resting\"") > 0); CHECK(count(telemetryChar, "\"augerDirection\"") > 0);
}
void press() { pins[BUTTON] = LOW; run(0.2); pins[BUTTON] = HIGH; run(0.2); }
TEST("Button A stops a single feed, a scheduled feed, an intermittent feed and a jam clear") {
  boot(); connectOwner(); syncClock(MONDAY + 8 * HOUR - 3); upload("[" + scheduleJsonFor("08:00", 30000) + "]");
  run(8); CHECK(phase == PHASE_FEEDING); press(); CHECK(phase == PHASE_IDLE && motorsBraked());
  CHECK(count(feedLogChar, "Stopped with Button A") == 1);
  run(70); CHECK(phase == PHASE_IDLE);  // and it does not start again
  for (const char* c : {"{\"action\":\"start_feed\"}", "{\"action\":\"start_feed\",\"parameters\":{\"restMs\":60000}}", "{\"action\":\"clear_jam\"}"}) {
    command(c); run(1); CHECK(phase != PHASE_IDLE); press(); CHECK(phase == PHASE_IDLE && motorsBraked());
  }
  press(); CHECK(phase == PHASE_PRE_SPIN); run(4); CHECK(phase == PHASE_FEEDING); press(); CHECK(phase == PHASE_IDLE && motorsBraked());
}
void powerCut(time_t seconds) { forgetRam(); fakeClock = 0; clockChip.now += seconds; }
TEST("a DS3231 keeps the clock, the time zone and the schedules through a power cut") {
  clockChip.present = true;
  for (time_t start : {MONDAY + 7 * HOUR, (time_t)1835395200 /* 29 Feb 2028 */, (time_t)1861919990 /* end of 2028 */}) {
    boot(); connectOwner(); syncClock(start, 60); run(0.1); time_t before = fakeClock;
    powerCut(90000); setup(); CHECK(fakeClock == before + 90000); CHECK(tzOffsetMinutes == 60);
  }
  syncClock(MONDAY + 7 * HOUR, 60); upload("[" + scheduleJsonFor("10:00") + "]");  // 10:00 at UTC+1 is 09:00 UTC
  powerCut(2 * HOUR - 5); setup(); CHECK(phase == PHASE_IDLE); run(20); CHECK(phase == PHASE_IDLE && pins[PIN_AUGER_FWD] == LOW);
  bool impellerRan = eventIndex("pin" + std::to_string(PIN_IMPELLER_FWD) + "=1") >= 0; CHECK(impellerRan);
}
TEST("without a DS3231 the feeder waits for the app after a power cut") {
  boot(); connectOwner(); syncClock(MONDAY + 7 * HOUR); upload("[" + scheduleJsonFor("08:00") + "]");
  powerCut(HOUR); setup(); CHECK(fakeClock == 0); run(120); CHECK(phase == PHASE_IDLE);
}
TEST("a DS3231 that is new, lost its battery or holds nonsense is not trusted until the app syncs") {
  clockChip.present = true; clockChip.now = MONDAY;
  clockChip.stopped = false; boot(); CHECK(fakeClock == 0);  // running, but never set by this feeder
  connectOwner(); syncClock(MONDAY); run(0.1); CHECK(clockChip.control == 0);
  clockChip.stopped = true; powerCut(5); setup(); CHECK(fakeClock == 0);
  clockChip.stopped = false; clockChip.garbage = true; powerCut(5); setup(); CHECK(fakeClock == 0);
  clockChip.garbage = false; connectOwner(); syncClock(MONDAY); run(0.1); powerCut(5); setup(); CHECK(fakeClock > MONDAY);
}
int storeEvent(int type, const union ble_store_value& value) {
  ble_store_status_event e = {BLE_STORE_EVENT_OVERFLOW, {type, &value}};
  return BLEDevice::store->onStoreStatus(&e, nullptr);
}
TEST("BT-2 a phone that pairs without the code cannot push out an owner") {
  boot(); for (uint8_t i = 1; i <= 3; ++i) bonds.push_back({phone(i), 1});
  union ble_store_value weak = {}; weak.sec = {phone(9), 0};
  for (int type : {BLE_STORE_OBJ_TYPE_OUR_SEC, BLE_STORE_OBJ_TYPE_PEER_SEC, BLE_STORE_OBJ_TYPE_PEER_ADDR, BLE_STORE_OBJ_TYPE_CSFC}) CHECK(storeEvent(type, weak) != 0);
  weak = {}; weak.cccd = {phone(9), 5}; CHECK(storeEvent(BLE_STORE_OBJ_TYPE_CCCD, weak) != 0);
  CHECK(bonds.size() == 3 && ownersEvicted == 0);
  union ble_store_value fourth = {}; fourth.sec = {phone(4), 1}; CHECK(storeEvent(BLE_STORE_OBJ_TYPE_OUR_SEC, fourth) == 0); CHECK(ownersEvicted == 1);
}
TEST("BT-2 the bond of a phone that paired without the code is removed") {
  boot(); connectPhone(9); bonds.push_back({phone(1), 1}); bonds.push_back({phone(9), 0}); authenticate(9, false); run(1);
  CHECK(bonds.size() == 1 && bonds[0].authenticated);
}
TEST("BT-3 an unpaired phone is disconnected and does not keep the feeder awake; an owner stays") {
  boot(); connectPhone(9); run(80); CHECK(bleServer->disconnects == 0); run(15); CHECK(bleServer->disconnects == 1);
  for (int i = 0; i < 4; ++i) { connectPhone(9); run(95); }
  CHECK(sleeps > 0);
  sleeps = 0; bleServer->disconnects = 0; connectOwner(); run(400); CHECK(bleServer->disconnects == 0 && sleeps == 0);
}
TEST("BT-4 a new owner's subscriptions replace another phone's, never a pairing") {
  boot(); for (uint8_t i = 1; i <= 3; ++i) bonds.push_back({phone(i), 1});
  for (uint16_t h = 0; h < 4; ++h) { cccds.push_back({phone(3), h}); cccds.push_back({phone(1), h}); }
  union ble_store_value value = {}; value.cccd = {phone(3), 9};
  CHECK(storeEvent(BLE_STORE_OBJ_TYPE_CCCD, value) == 0); CHECK(cccds.size() == 7);
  int own = 0; for (auto& c : cccds) own += c.peer_addr.val[0] == 3; CHECK(own == 4); CHECK(bonds.size() == 3);
}
TEST("BT-5 holding Button A 10 to 30 s from the start forgets all phones; shorter, longer or stuck does not") {
  for (int held : {5, 15, 40}) {
    fakeMs = max<uint32_t>(fakeMs, 1); pins[BUTTON] = LOW; boot(); bonds.assign(1, {phone(1), 1});
    run(held); CHECK(bonds.size() == 1);
    pins[BUTTON] = HIGH; run(1); CHECK(bonds.size() == (held == 15 ? 0u : 1u)); CHECK(phase == PHASE_IDLE);
  }
}
TEST("BT-6 schedules need a paired phone, and an unpaired one gets no notifications") {
  boot(); uint32_t needed = BLECharacteristic::PROPERTY_READ_ENC | BLECharacteristic::PROPERTY_READ_AUTHEN;
  CHECK((schedulesChar->properties & needed) == needed);
  connectPhone(9); run(10);
  for (auto* c : {responseChar, telemetryChar, statusChar, feedLogChar}) CHECK(c->notified.empty());
  authenticate(1, true); run(5); CHECK(count(statusChar, "timeSynced") > 0); CHECK(!telemetryChar->notified.empty());
}

int main(int argc, char** argv) {
  if (argc < 2) { for (auto& t : tests) puts(t.first.c_str()); return 0; }
  tests.at(argv[1])();
  printf("%s %s\n", failures ? "FAIL" : "  ok", argv[1]);
  return failures ? 1 : 0;
}
