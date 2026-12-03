import { useState } from "react";
import { useFeederSnapshot, useFeederStore } from "@/state/feeder-context";
import { DurationWheel } from "./DurationWheel";
import { FEED_AUGER_SPEED, FEED_POST_SPIN_MS, FEED_PRE_SPIN_MS } from "./feed-duration";
import { SpeedDial } from "./SpeedDial";
import { StatusBanner } from "./StatusBanner";

const PWM_SCALE = 10.23;

function motorLabel(motorState: string | undefined): string {
  const labels: Record<string, string> = {
    pre_spin: "Getting ready…",
    feeding: "Feeding…",
    post_spin: "Finishing up…",
    jam_clear: "Unclogging…",
  };
  return labels[motorState ?? ""] ?? "Idle";
}

export function ControlsView() {
  const snapshot = useFeederSnapshot();
  const store = useFeederStore();
  const [feedSpeed, setFeedSpeed] = useState(100);
  const [feedDuration, setFeedDuration] = useState(3);
  const isFeeding = snapshot.deviceData.motorState !== undefined && snapshot.deviceData.motorState !== "idle";
  const disabled = !snapshot.isConnected || isFeeding;

  function sendFeed(): void {
    if (!snapshot.isConnected || isFeeding) return;
    void store.startFeed({
      augerSpeed: FEED_AUGER_SPEED,
      impellerSpeed: Math.round(feedSpeed * PWM_SCALE),
      preSpinMs: FEED_PRE_SPIN_MS,
      feedMs: feedDuration * 1000,
      postSpinMs: FEED_POST_SPIN_MS,
    });
  }

  return (
    <div className="view-stack">
      {isFeeding ? <StatusBanner tone="info">{motorLabel(snapshot.deviceData.motorState)}</StatusBanner> : null}

      <section className="panel control-panel" aria-labelledby="speed-heading">
        <div className="panel-heading">
          <h2 id="speed-heading">Feed settings</h2>
        </div>
        <div className="control-grid">
          <div className="field field--dial">
            <span>Feed speed</span>
            <SpeedDial
              value={feedSpeed}
              disabled={disabled}
              onChange={setFeedSpeed}
              center={
                <button
                  type="button"
                  className={isFeeding ? "feed-button feed-button--stop" : "feed-button"}
                  onClick={isFeeding ? () => void store.stopFeed() : sendFeed}
                  disabled={!snapshot.isConnected}
                >
                  <span className="feed-button-value" aria-hidden="true">
                    {feedSpeed}<span className="feed-button-unit">%</span>
                  </span>
                  <span className="feed-button-label">{isFeeding ? "Stop" : "Feed"}</span>
                </button>
              }
            />
          </div>
          <div className="field field--wheel">
            <span id="duration-label">Feed duration</span>
            <DurationWheel labelId="duration-label" value={feedDuration} disabled={disabled} onChange={setFeedDuration} />
          </div>
        </div>
      </section>
    </div>
  );
}
