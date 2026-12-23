import type { FeedLogEntry } from "@/protocol";
import {
  clampSeconds,
  DURATION_MAX_S,
  DURATION_MIN_S,
  FEED_SPEED_MAX,
  FEED_SPEED_MIN,
  REST_MAX_S,
  REST_MIN_S,
  REST_STEP_S,
} from "@/components/feed-duration";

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

// New with HAGIS, so it has no legacy key.
const INTERMITTENT_PRESETS_KEY = "hagis-intermittent-presets";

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

/** A saved intermittent setting. Seconds and speed percent, as the Controls screen shows them. */
export interface IntermittentPreset {
  id: string;
  feedSeconds: number;
  restSeconds: number;
  /** Feed speed, 10–100 %. */
  speed: number;
}

export const MAX_INTERMITTENT_PRESETS = 6;

const emptyStorage: StorageLike = {
  getItem: () => null,
  setItem: () => undefined,
  removeItem: () => undefined,
};

export function getBrowserStorage(): StorageLike {
  try {
    // Reading `localStorage` itself throws when the browser blocks site data.
    if (typeof localStorage === "undefined") return emptyStorage;
    return localStorage;
  } catch {
    return emptyStorage;
  }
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

/** Clamps a stored preset to today's limits, so an old save can never exceed them. */
function toPreset(value: unknown): IntermittentPreset | null {
  if (!value || typeof value !== "object") return null;
  const entry = value as Record<string, unknown>;
  if (
    typeof entry.id !== "string" ||
    typeof entry.feedSeconds !== "number" ||
    typeof entry.restSeconds !== "number" ||
    typeof entry.speed !== "number"
  ) {
    return null;
  }
  return {
    id: entry.id,
    feedSeconds: clampSeconds(entry.feedSeconds, DURATION_MIN_S, DURATION_MAX_S),
    restSeconds: clampSeconds(entry.restSeconds, REST_MIN_S, REST_MAX_S, REST_STEP_S),
    speed: clampSeconds(entry.speed, FEED_SPEED_MIN, FEED_SPEED_MAX),
  };
}

export function loadIntermittentPresets(storage: StorageLike): IntermittentPreset[] {
  try {
    const raw = storage.getItem(INTERMITTENT_PRESETS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as unknown;
    if (!Array.isArray(parsed)) return [];
    return parsed
      .map(toPreset)
      .filter((preset): preset is IntermittentPreset => preset !== null)
      .slice(0, MAX_INTERMITTENT_PRESETS);
  } catch {
    return [];
  }
}

export function saveIntermittentPresets(storage: StorageLike, presets: IntermittentPreset[]): void {
  try {
    storage.setItem(INTERMITTENT_PRESETS_KEY, JSON.stringify(presets.slice(0, MAX_INTERMITTENT_PRESETS)));
  } catch {
    // Storage can be blocked by privacy mode; presets then last for this session only.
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
