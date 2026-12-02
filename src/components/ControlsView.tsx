import { useState } from "react";
import { useFeederSnapshot, useFeederStore } from "@/state/feeder-context";
import { DurationWheel } from "./DurationWheel";
import { SpeedDial } from "./SpeedDial";
import { StatusBanner } from "./StatusBanner";

const PWM_SCALE = 10.23;
// The auger has no speed control in the UI; send the firmware default (75 %).
const AUGER_SPEED_PWM = 768;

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
  const [confirmClearJam, setConfirmClearJam] = useState(false);
  const isFeeding = snapshot.deviceData.motorState !== undefined && snapshot.deviceData.motorState !== "idle";
  const disabled = !snapshot.isConnected || isFeeding;

  function sendFeed(): void {
    if (!snapshot.isConnected || isFeeding) return;
    void store.startFeed({
      augerSpeed: AUGER_SPEED_PWM,
      impellerSpeed: Math.round(feedSpeed * PWM_SCALE),
      preSpinMs: 1500,
      feedMs: feedDuration * 1000,
      postSpinMs: 1500,
    });
  }

  function sendClearJam(): void {
    setConfirmClearJam(false);
    void store.clearJam();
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

      <section className="action-row" aria-label="Feed actions">
        {!confirmClearJam ? (
          <button
            type="button"
            className="button button--warning button--large"
            onClick={() => setConfirmClearJam(true)}
            disabled={!snapshot.isConnected}
          >
            Clear jam
          </button>
        ) : (
          <div className="confirm-box" role="group" aria-label="Confirm clear jam">
            <span>Run the auger in reverse to clear the jam?</span>
            <div className="confirm-actions">
              <button type="button" className="button button--quiet" onClick={() => setConfirmClearJam(false)}>Cancel</button>
              <button type="button" className="button button--warning" onClick={sendClearJam}>Confirm clear jam</button>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
