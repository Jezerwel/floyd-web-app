import { useState, type ReactNode } from "react";
import { useSecondsLeft } from "@/hooks/use-seconds-left";
import { useFeederSnapshot, useFeederStore } from "@/state/feeder-context";
import {
  getBrowserStorage,
  loadIntermittentPresets,
  MAX_INTERMITTENT_PRESETS,
  saveIntermittentPresets,
  type IntermittentPreset,
} from "@/storage/local-storage";
import { DurationWheel } from "./DurationWheel";
import {
  FEED_AUGER_SPEED,
  FEED_POST_SPIN_MS,
  FEED_PRE_SPIN_MS,
  formatDuration,
  formatMmSs,
  REST_MAX_S,
  REST_MIN_S,
  REST_STEP_S,
} from "./feed-duration";
import { SpeedDial } from "./SpeedDial";
import { StatusBanner } from "./StatusBanner";

const PWM_SCALE = 10.23;

type FeedMode = "intermittent" | "manual";

function motorLabel(motorState: string | undefined): string {
  const labels: Record<string, string> = {
    pre_spin: "Getting ready",
    feeding: "Feeding",
    post_spin: "Finishing up",
    resting: "Resting",
    jam_clear: "Unclogging",
  };
  return labels[motorState ?? ""] ?? "Idle";
}

function presetLabel(preset: IntermittentPreset): string {
  return `${formatDuration(preset.feedSeconds)} feed · ${formatDuration(preset.restSeconds)} rest · ${preset.speed}%`;
}

export function ControlsView() {
  const snapshot = useFeederSnapshot();
  const store = useFeederStore();
  const [selectedMode, setSelectedMode] = useState<FeedMode>("intermittent");
  const [feedSpeed, setFeedSpeed] = useState(100);
  const [feedSeconds, setFeedSeconds] = useState(3);
  const [restSeconds, setRestSeconds] = useState(60);
  const [presets, setPresets] = useState(() => loadIntermittentPresets(getBrowserStorage()));
  const { motorState, intermittent, phaseEndsAt } = snapshot.deviceData;
  // Once disconnected the motor state is unknown (an intermittent loop may still run on the feeder).
  const isFeeding = snapshot.isConnected && motorState !== undefined && motorState !== "idle";
  // A loop that is already running (for example after a reconnect) always shows its own tab.
  const mode: FeedMode = isFeeding && intermittent ? "intermittent" : selectedMode;
  const disabled = !snapshot.isConnected || isFeeding;
  const secondsLeft = useSecondsLeft(isFeeding ? phaseEndsAt : undefined);

  function sendFeed(): void {
    if (!snapshot.isConnected || isFeeding) return;
    void store.startFeed({
      augerSpeed: FEED_AUGER_SPEED,
      impellerSpeed: Math.round(feedSpeed * PWM_SCALE),
      preSpinMs: FEED_PRE_SPIN_MS,
      feedMs: feedSeconds * 1000,
      postSpinMs: FEED_POST_SPIN_MS,
      // restMs > 0 makes the feeder loop feed -> rest until Stop.
      ...(mode === "intermittent" ? { restMs: restSeconds * 1000 } : {}),
    });
  }

  function updatePresets(next: IntermittentPreset[]): void {
    setPresets(next);
    saveIntermittentPresets(getBrowserStorage(), next);
  }

  const currentIsSaved = presets.some(
    (preset) => preset.feedSeconds === feedSeconds && preset.restSeconds === restSeconds && preset.speed === feedSpeed,
  );

  function savePreset(): void {
    if (currentIsSaved) return;
    const preset: IntermittentPreset = { id: `${Date.now()}`, feedSeconds, restSeconds, speed: feedSpeed };
    updatePresets([preset, ...presets].slice(0, MAX_INTERMITTENT_PRESETS));
  }

  function applyPreset(preset: IntermittentPreset): void {
    setFeedSeconds(preset.feedSeconds);
    setRestSeconds(preset.restSeconds);
    setFeedSpeed(preset.speed);
  }

  let status: ReactNode = null;
  if (isFeeding) {
    const label = motorLabel(motorState);
    const countdown = secondsLeft === null ? "…" : motorState === "resting"
      ? ` · next feed in ${formatMmSs(secondsLeft)}`
      : ` · ${formatMmSs(secondsLeft)} left`;
    status = <StatusBanner tone="info">{label}{countdown}</StatusBanner>;
  }

  const dial = (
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
  );

  const feedTimeWheel = (
    <div className="field field--wheel">
      <span id="feed-time-label">Feed time <span className="field-unit">(min:sec)</span></span>
      <DurationWheel labelId="feed-time-label" value={feedSeconds} disabled={disabled} onChange={setFeedSeconds} />
    </div>
  );

  return (
    <div className="view-stack">
      {status}

      <div className="mode-switch" role="group" aria-label="Feeding mode">
        {(["intermittent", "manual"] as const).map((option) => (
          <button
            key={option}
            type="button"
            className="mode-switch-option"
            aria-pressed={mode === option}
            disabled={isFeeding}
            onClick={() => setSelectedMode(option)}
          >
            {option === "intermittent" ? "Intermittent" : "Manual"}
          </button>
        ))}
      </div>

      {mode === "intermittent" ? (
        <section className="panel control-panel" aria-labelledby="intermittent-heading">
          <h2 id="intermittent-heading" className="sr-only">Intermittent</h2>
          <p className="muted-copy">Feeds, rests, and repeats until you press Stop here or the button on the feeder.</p>
          <div className="control-grid">
            {dial}
            <div className="wheel-pair">
              {feedTimeWheel}
              <div className="field field--wheel">
                <span id="rest-time-label">Rest time <span className="field-unit">(min:sec)</span></span>
                <DurationWheel
                  labelId="rest-time-label"
                  value={restSeconds}
                  disabled={disabled}
                  onChange={setRestSeconds}
                  min={REST_MIN_S}
                  max={REST_MAX_S}
                  step={REST_STEP_S}
                />
              </div>
            </div>
          </div>

          <div className="presets" aria-labelledby="presets-heading">
            <div className="presets-heading">
              <h3 id="presets-heading">Saved settings</h3>
              <button
                type="button"
                className="button button--quiet button--small"
                onClick={savePreset}
                disabled={currentIsSaved}
              >
                {currentIsSaved ? "Saved" : "Save current"}
              </button>
            </div>
            {presets.length === 0 ? (
              <p className="muted-copy">Save a feed time, rest time, and speed to use again.</p>
            ) : (
              <ul className="preset-list">
                {presets.map((preset) => (
                  <li key={preset.id} className="preset">
                    <button
                      type="button"
                      className="preset-apply"
                      onClick={() => applyPreset(preset)}
                      disabled={isFeeding}
                    >
                      {presetLabel(preset)}
                    </button>
                    <button
                      type="button"
                      className="preset-delete"
                      aria-label={`Delete ${presetLabel(preset)}`}
                      onClick={() => updatePresets(presets.filter((item) => item.id !== preset.id))}
                    >
                      ×
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </section>
      ) : (
        <section className="panel control-panel" aria-labelledby="manual-heading">
          <h2 id="manual-heading" className="sr-only">Manual</h2>
          <p className="muted-copy">Feeds once for the set time.</p>
          <div className="control-grid">
            {dial}
            {feedTimeWheel}
          </div>
        </section>
      )}
    </div>
  );
}
