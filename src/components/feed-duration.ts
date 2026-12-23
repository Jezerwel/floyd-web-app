/** Feed time, in whole seconds. One minute at most, for every feed (manual, intermittent, schedule). */
export const DURATION_MIN_S = 1;
export const DURATION_MAX_S = 60;

/** Rest between intermittent feeds, in seconds. Five minutes at most, in 10-second steps. */
export const REST_MIN_S = 10;
export const REST_MAX_S = 300;
export const REST_STEP_S = 10;

/** Feed speed, in percent of the impeller's range. At 0 the auger would push feed into a stopped impeller. */
export const FEED_SPEED_MIN = 10;
export const FEED_SPEED_MAX = 100;

// Feed sequence the firmware runs: impeller spins up alone, then impeller + auger for the feed
// duration, then the impeller alone clears the last seeds. The firmware never pre-spins under 2.5 s.
export const FEED_AUGER_SPEED = 512; // 50 %; the auger has no speed control in the UI
export const FEED_PRE_SPIN_MS = 2500;
export const FEED_POST_SPIN_MS = 500;

/** Whole seconds for a stored millisecond duration, clamped to the feed range. */
export function msToWheelSeconds(ms: number): number {
  return clampSeconds(Math.round(ms / 1000), DURATION_MIN_S, DURATION_MAX_S);
}

/** Clamps to [min, max] and snaps to the step, counted from min. */
export function clampSeconds(seconds: number, min: number, max: number, step = 1): number {
  if (!Number.isFinite(seconds)) return min;
  const snapped = min + Math.round((seconds - min) / step) * step;
  return Math.min(max, Math.max(min, snapped));
}

/** Duration with units, for the wheels and saved settings: 45 -> "45 sec", 60 -> "1 min", 75 -> "1 min 15 sec". */
export function formatDuration(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  const minutes = Math.floor(whole / 60);
  const rest = whole % 60;
  if (minutes === 0) return `${rest} sec`;
  return rest === 0 ? `${minutes} min` : `${minutes} min ${rest} sec`;
}

/** 75 -> "01:15", for the running countdown. */
export function formatMmSs(seconds: number): string {
  const whole = Math.max(0, Math.round(seconds));
  return `${String(Math.floor(whole / 60)).padStart(2, "0")}:${String(whole % 60).padStart(2, "0")}`;
}

/** Spoken form for screen readers: 75 -> "1 minute 15 seconds". */
export function spokenDuration(seconds: number): string {
  const minutes = Math.floor(seconds / 60);
  const rest = seconds % 60;
  const parts: string[] = [];
  if (minutes > 0) parts.push(minutes === 1 ? "1 minute" : `${minutes} minutes`);
  if (rest > 0 || minutes === 0) parts.push(rest === 1 ? "1 second" : `${rest} seconds`);
  return parts.join(" ");
}
