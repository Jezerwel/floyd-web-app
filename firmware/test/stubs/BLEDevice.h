#pragma once
#include <Arduino.h>
struct ble_addr_t { uint8_t type, val[6]; };
inline int ble_addr_cmp(const ble_addr_t* a, const ble_addr_t* b) { return memcmp(a, b, sizeof(*a)); }
struct ble_gap_conn_desc { struct { unsigned encrypted : 1, authenticated : 1, bonded : 1; } sec_state; ble_addr_t peer_id_addr; };
struct ble_store_key_sec { ble_addr_t peer_addr; uint8_t idx; };
struct ble_store_value_sec { ble_addr_t peer_addr; unsigned authenticated : 1; };
struct ble_store_key_cccd { ble_addr_t peer_addr; uint16_t chr_val_handle; uint8_t idx; };
struct ble_store_value_cccd { ble_addr_t peer_addr; uint16_t chr_val_handle; };
union ble_store_value { ble_store_value_sec sec; ble_store_value_cccd cccd; };
struct ble_store_status_event { int event_code; struct { int obj_type; const union ble_store_value* value; } overflow; };
enum { BLE_STORE_EVENT_OVERFLOW = 1, BLE_STORE_EVENT_FULL };
enum { BLE_STORE_OBJ_TYPE_OUR_SEC = 1, BLE_STORE_OBJ_TYPE_PEER_SEC, BLE_STORE_OBJ_TYPE_CCCD, BLE_STORE_OBJ_TYPE_CSFC, BLE_STORE_OBJ_TYPE_PEER_ADDR };
enum { BLE_HS_ENOENT = 5, BLE_HS_ESTORE_CAP = 27 };

inline std::vector<ble_store_value_sec> bonds;
inline std::vector<ble_store_value_cccd> cccds;
inline int ownersEvicted = 0;
inline bool isZero(const ble_addr_t& a) { static const ble_addr_t zero = {}; return ble_addr_cmp(&a, &zero) == 0; }
inline int ble_store_read_our_sec(const ble_store_key_sec* key, ble_store_value_sec* out) {
  for (auto& b : bonds) if (ble_addr_cmp(&b.peer_addr, &key->peer_addr) == 0) { *out = b; return 0; }
  return BLE_HS_ENOENT;
}
inline int ble_store_read_cccd(const ble_store_key_cccd* key, ble_store_value_cccd* out) {
  int skip = key->idx;
  for (auto& c : cccds) if ((isZero(key->peer_addr) || ble_addr_cmp(&c.peer_addr, &key->peer_addr) == 0) && skip-- == 0) { *out = c; return 0; }
  return BLE_HS_ENOENT;
}
inline int ble_store_delete_cccd(const ble_store_key_cccd* key) {
  if (key->idx >= cccds.size()) return BLE_HS_ENOENT;
  cccds.erase(cccds.begin() + key->idx);
  return 0;
}
inline int ble_gap_unpair(const ble_addr_t* peer) {
  bonds.erase(std::remove_if(bonds.begin(), bonds.end(), [&](auto& b) { return ble_addr_cmp(&b.peer_addr, peer) == 0; }), bonds.end());
  return 0;
}
inline int ble_store_util_status_rr(ble_store_status_event*, void*) {
  if (!bonds.empty()) { ble_addr_t oldest = bonds.front().peer_addr; ble_gap_unpair(&oldest); }
  ++ownersEvicted;
  return 0;
}
inline int ble_store_util_bonded_peers(ble_addr_t* out, int* count, int room) {
  *count = 0;
  for (auto& b : bonds) if (*count < room) out[(*count)++] = b.peer_addr;
  return 0;
}
inline int ble_store_clear() { bonds.clear(); cccds.clear(); return 0; }
struct FakeHsCfg { int sm_sc_only; };
inline FakeHsCfg ble_hs_cfg;

struct BLEUUID { std::string id; BLEUUID(const char* s) : id(s) {} };
struct BLECharacteristic;
struct BLECharacteristicCallbacks {
  virtual ~BLECharacteristicCallbacks() {}
  virtual void onWrite(BLECharacteristic*) {}
  virtual void onRead(BLECharacteristic*) {}
};
struct BLECharacteristic {
  enum : uint32_t { PROPERTY_READ = 1, PROPERTY_WRITE = 2, PROPERTY_NOTIFY = 4, PROPERTY_READ_ENC = 8, PROPERTY_READ_AUTHEN = 16, PROPERTY_WRITE_ENC = 32, PROPERTY_WRITE_AUTHEN = 64 };
  uint32_t properties = 0;
  std::vector<uint8_t> value;
  std::vector<std::string> notified;
  BLECharacteristicCallbacks* callbacks = nullptr;
  void setCallbacks(BLECharacteristicCallbacks* c) { callbacks = c; }
  void setValue(const uint8_t* data, size_t length) { value.assign(data, data + length); }
  size_t getLength() { return value.size(); }
  uint8_t* getData() { return value.data(); }
  void notify() { notified.emplace_back(value.begin(), value.end()); events.push_back("notify " + notified.back()); }
};
struct BLEService {
  std::vector<BLECharacteristic*> all;
  BLECharacteristic* createCharacteristic(const char*, uint32_t properties) { auto* c = new BLECharacteristic; c->properties = properties; all.push_back(c); return c; }
  void start() {}
};
struct BLEServer;
struct BLEServerCallbacks { virtual ~BLEServerCallbacks() {} virtual void onConnect(BLEServer*) {} virtual void onDisconnect(BLEServer*) {} };
struct BLEServer {
  BLEServerCallbacks* callbacks = nullptr;
  int disconnects = 0;
  void setCallbacks(BLEServerCallbacks* c) { callbacks = c; }
  BLEService* createService(BLEUUID, int) { return new BLEService; }
  int getConnId() { return 0; }
  void disconnect(int) { ++disconnects; callbacks->onDisconnect(this); }
};
struct BLESecurityCallbacks {
  virtual ~BLESecurityCallbacks() {}
  virtual uint32_t onPassKeyRequest() = 0;
  virtual bool onConfirmPIN(uint32_t) = 0;
  virtual bool onSecurityRequest() = 0;
  virtual void onPassKeyNotify(uint32_t) = 0;
  virtual void onAuthenticationComplete(ble_gap_conn_desc*, int) = 0;
};
struct BLEDeviceCallbacks { virtual ~BLEDeviceCallbacks() {} virtual int onStoreStatus(ble_store_status_event*, void*) { return 0; } };
struct BLEAdvertisementData { void setFlags(int) {} void setCompleteServices(BLEUUID) {} void setName(const char*) {} };
struct BLEAdvertising { void setAdvertisementData(BLEAdvertisementData) {} void setScanResponseData(BLEAdvertisementData) {} };
struct BLEDevice {
  static inline BLESecurityCallbacks* security = nullptr;
  static inline BLEDeviceCallbacks* store = nullptr;
  static void init(const char*) {}
  static void setSecurityCallbacks(BLESecurityCallbacks* c) { security = c; }
  static void setDeviceCallbacks(BLEDeviceCallbacks* c) { store = c; }
  static void setMTU(int) {}
  static BLEServer* createServer() { return new BLEServer; }
  static BLEAdvertising* getAdvertising() { static BLEAdvertising a; return &a; }
  static void startAdvertising() {}
};
#define ESP_IO_CAP_OUT 0
struct BLESecurity {
  static void setAuthenticationMode(bool, bool, bool) {}
  static void setCapability(int) {}
  static void setInitEncryptionKey() {}
  static void setRespEncryptionKey() {}
  static void setPassKey(bool) {}
  static void regenPassKeyOnConnect(bool) {}
  static void setForceAuthentication(bool) {}
};
