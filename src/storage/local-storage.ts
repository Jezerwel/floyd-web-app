import type { FeedLogEntry } from "@/protocol";

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export const STORAGE_KEYS = {
  chipId: "hagisChipId",
  feedLogs: "hagis-feedlogs",
} as const;

// Keys from before the rename to HAGIS. A value found there moves to the new key on first read.
const LEGACY_STORAGE_KEYS: Record<keyof typeof STORAGE_KEYS, string> = {
  chipId: "floydChipId",
  feedLogs: "floyd-feedlogs",
};

function readItem(storage: StorageLike, name: keyof typeof STORAGE_KEYS): string | null {
  const value = storage.getItem(STORAGE_KEYS[name]);
  if (value !== null) return value;
  const legacy = storage.getItem(LEGACY_STORAGE_KEYS[name]);
  if (legacy !== null) {
    storage.setItem(STORAGE_KEYS[name], legacy);
    storage.removeItem(LEGACY_STORAGE_KEYS[name]);
  }
  return legacy;
}

const emptyStorage: StorageLike = {
  getItem: () => null,
  setItem: () => undefined,
  removeItem: () => undefined,
};

export function getBrowserStorage(): StorageLike {
  if (typeof localStorage === "undefined") return emptyStorage;
  return localStorage;
}

function isFeedLogEntry(value: unknown): value is FeedLogEntry {
  if (!value || typeof value !== "object") return false;
  const entry = value as Record<string, unknown>;
  return (
    typeof entry.id === "string" &&
    typeof entry.timestamp === "string" &&
    typeof entry.augerSpeed === "number" &&
    typeof entry.impellerSpeed === "number" &&
    typeof entry.feedMs === "number" &&
    typeof entry.success === "boolean" &&
    (entry.errorMessage === undefined || typeof entry.errorMessage === "string")
  );
}

export function loadFeedLogs(storage: StorageLike): FeedLogEntry[] {
  try {
    const raw = readItem(storage, "feedLogs");
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed.filter(isFeedLogEntry).slice(0, 100);
  } catch {
    return [];
  }
}

export function saveFeedLogs(storage: StorageLike, logs: FeedLogEntry[]): void {
  try {
    storage.setItem(STORAGE_KEYS.feedLogs, JSON.stringify(logs.slice(0, 100)));
  } catch {
    // Storage can be blocked by privacy mode; in-memory behavior remains usable.
  }
}

export function loadChipId(storage: StorageLike): string | null {
  try {
    const value = readItem(storage, "chipId")?.trim();
    return value || null;
  } catch {
    return null;
  }
}

export function saveChipId(storage: StorageLike, chipId: string): void {
  try {
    storage.setItem(STORAGE_KEYS.chipId, chipId);
  } catch {
    // Storage can be blocked by privacy mode; reconnect still works this session.
  }
}

export function removeChipId(storage: StorageLike): void {
  try {
    storage.removeItem(STORAGE_KEYS.chipId);
    storage.removeItem(LEGACY_STORAGE_KEYS.chipId);
  } catch {
    // Storage can be blocked by privacy mode; the active connection is still cleared.
  }
}
