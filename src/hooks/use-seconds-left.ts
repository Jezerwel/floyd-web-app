import { useSyncExternalStore } from "react";

// One shared clock that ticks only while a component listens. It ticks 4x a second so the
// shown value turns over within 250 ms of each real second; React re-renders only on change.
const TICK_MS = 250;
const listeners = new Set<() => void>();
let timer: ReturnType<typeof setInterval> | null = null;

function subscribeToClock(listener: () => void): () => void {
  listeners.add(listener);
  timer ??= setInterval(() => listeners.forEach((notify) => notify()), TICK_MS);
  return () => {
    listeners.delete(listener);
    if (listeners.size === 0 && timer !== null) {
      clearInterval(timer);
      timer = null;
    }
  };
}

const subscribeToNothing = (): (() => void) => () => undefined;
const readNull = (): null => null;

/** Whole seconds until `endsAt` (an app-clock ms time), kept current; null without one. */
export function useSecondsLeft(endsAt: number | undefined): number | null {
  return useSyncExternalStore(
    endsAt === undefined ? subscribeToNothing : subscribeToClock,
    endsAt === undefined ? readNull : () => Math.max(0, Math.ceil((endsAt - Date.now()) / 1000)),
    readNull,
  );
}
