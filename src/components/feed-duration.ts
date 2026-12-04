export const DURATION_MIN_S = 1;
export const DURATION_MAX_S = 30;

// Feed sequence the firmware runs: impeller spins up alone, then impeller + auger for the feed
// duration, then the impeller alone clears the last seeds. The firmware never pre-spins under 2.5 s.
export const FEED_AUGER_SPEED = 1023; // full; the auger has no speed control in the UI and stalls at half
export const FEED_PRE_SPIN_MS = 2500;
export const FEED_POST_SPIN_MS = 500;

/** Whole seconds for a stored millisecond duration, clamped to the wheel's range. */
export function msToWheelSeconds(ms: number): number {
  return Math.min(DURATION_MAX_S, Math.max(DURATION_MIN_S, Math.round(ms / 1000)));
}
