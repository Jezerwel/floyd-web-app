export const DURATION_MIN_S = 1;
export const DURATION_MAX_S = 30;

/** Whole seconds for a stored millisecond duration, clamped to the wheel's range. */
export function msToWheelSeconds(ms: number): number {
  return Math.min(DURATION_MAX_S, Math.max(DURATION_MIN_S, Math.round(ms / 1000)));
}
