import type { FeederSnapshot } from "@/state/feeder-store";

const MOTOR_LABELS: Record<string, string> = {
  pre_spin: "Getting ready",
  feeding: "Feeding",
  post_spin: "Finishing up",
  resting: "Resting",
  jam_clear: "Unclogging",
};

export function motorLabel(motorState: string | undefined): string {
  return MOTOR_LABELS[motorState ?? ""] ?? "Idle";
}

/** The feeder last reported that it was running. Says nothing about now once disconnected. */
export function lastSeenRunning(snapshot: FeederSnapshot): boolean {
  const { motorState } = snapshot.deviceData;
  return motorState !== undefined && motorState !== "idle";
}

export function isRunning(snapshot: FeederSnapshot): boolean {
  return snapshot.isConnected && lastSeenRunning(snapshot);
}

/** For screen readers: one message per real change, not one per second or per short phase. */
export function feedAnnouncement(snapshot: FeederSnapshot): string {
  if (!snapshot.isConnected) return "";
  if (!lastSeenRunning(snapshot)) return snapshot.feedEndedAt === null ? "" : "Feeding stopped";
  const { motorState } = snapshot.deviceData;
  if (motorState === "resting") return "Resting until the next feed";
  return motorState === "jam_clear" ? "Unclogging" : "Feeding";
}
