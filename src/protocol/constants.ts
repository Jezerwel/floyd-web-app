export const HAGIS_BLE_SERVICE = "4fafc201-1fb5-459e-8fcc-c5c9c331914b";
export const HAGIS_BLE_COMMAND = "4fafc201-1fb5-459e-8fcc-c5c9c3319141";
export const HAGIS_BLE_RESPONSE = "4fafc201-1fb5-459e-8fcc-c5c9c3319142";
export const HAGIS_BLE_TELEMETRY = "4fafc201-1fb5-459e-8fcc-c5c9c3319143";
export const HAGIS_BLE_STATUS = "4fafc201-1fb5-459e-8fcc-c5c9c3319144";
export const HAGIS_BLE_SCHEDULES = "4fafc201-1fb5-459e-8fcc-c5c9c3319145";
export const HAGIS_BLE_CONFIG = "4fafc201-1fb5-459e-8fcc-c5c9c3319146";
export const HAGIS_BLE_TIME = "4fafc201-1fb5-459e-8fcc-c5c9c3319147";
export const HAGIS_BLE_FEEDLOG = "4fafc201-1fb5-459e-8fcc-c5c9c3319148";

export const HAGIS_DEVICE_NAME_PREFIX = "HAGIS-";
export const CHUNK_PAYLOAD_MAX = 480;
export const MAX_SCHEDULES = 10;
export const MAX_SCHEDULE_BUFFER_BYTES = 4096;
// The feeder deep-sleeps after this long with no app connected (SLEEP_IDLE_MS in the firmware).
export const FEEDER_SLEEP_MINUTES = 5;

export const HAGIS_BLE_NOTIFICATION_CHARACTERISTICS = [
  HAGIS_BLE_RESPONSE,
  HAGIS_BLE_TELEMETRY,
  HAGIS_BLE_STATUS,
  HAGIS_BLE_FEEDLOG,
] as const;

export function chipIdFromDeviceName(
  name: string | null | undefined,
): string | null {
  if (!name || !name.startsWith(HAGIS_DEVICE_NAME_PREFIX)) return null;
  const id = name.slice(HAGIS_DEVICE_NAME_PREFIX.length).trim();
  return id.length > 0 ? id : null;
}
