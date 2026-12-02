import type { MotorDirection } from "@/protocol";
import { useFeederSnapshot, useFeederStore } from "@/state/feeder-context";
import { MetricCard } from "./MetricCard";
import { StatusBanner } from "./StatusBanner";

const PWM_MAX = 1023;

function motorLabel(state: string | undefined): string {
  const labels: Record<string, string> = {
    idle: "Idle",
    pre_spin: "Getting ready",
    feeding: "Feeding",
    post_spin: "Finishing up",
    jam_clear: "Unclogging",
  };
  return labels[state ?? "idle"] ?? "Idle";
}

const DIRECTION_LABELS: Record<MotorDirection, string> = {
  forward: "Forward",
  reverse: "Reverse",
  brake: "Brake",
};

function speedPercent(pwm: number | undefined): string {
  return pwm === undefined ? "--" : `${Math.round((pwm / PWM_MAX) * 100)}%`;
}

function formatFeedDate(timestamp: string): string {
  return new Date(timestamp).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

export function DashboardView() {
  const snapshot = useFeederSnapshot();
  const store = useFeederStore();
  const data = snapshot.isConnected ? snapshot.deviceData : {};
  const activeMotor = data.motorState !== undefined && data.motorState !== "idle";
  const motors = [
    { name: "Auger", direction: data.augerDirection, speed: data.augerSpeed },
    { name: "Impeller", direction: data.impellerDirection, speed: data.impellerSpeed },
  ];
  const buttons = [
    { name: "Button A", role: "feed", pressed: data.buttonAPressed },
    { name: "Button B", role: "clear jam", pressed: data.buttonBPressed },
  ];

  return (
    <div className="view-stack">
      {snapshot.wasConnected && !snapshot.isConnected ? (
        <StatusBanner tone={snapshot.connectionState === "error" ? "error" : "warning"}>
          {snapshot.connectionState === "scanning" ? "Connection lost. Reconnecting…" : "Connection lost."}
        </StatusBanner>
      ) : null}

      <section className="panel" aria-labelledby="status-heading">
        <div className="panel-heading">
          <h2 id="status-heading">Live status</h2>
          <button type="button" className="button button--quiet button--small" onClick={() => void store.requestSensorData()} disabled={!snapshot.isConnected}>
            Refresh
          </button>
        </div>
        <div className="metric-grid">
          <MetricCard
            label="Motors"
            value={snapshot.isConnected ? motorLabel(data.motorState) : "--"}
            tone={activeMotor ? "active" : "neutral"}
          />
          {motors.map((motor) => (
            <MetricCard
              key={motor.name}
              ariaLabel={`${motor.name} motor`}
              label={motor.name}
              value={motor.direction ? DIRECTION_LABELS[motor.direction] : "--"}
              detail={speedPercent(motor.speed)}
              tone={motor.direction === "reverse" ? "warning" : motor.direction === "forward" ? "active" : "neutral"}
            />
          ))}
        </div>
        <div className="button-states">
          {buttons.map((button) => (
            <div className="button-state" role="group" aria-label={`${button.name} (${button.role})`} key={button.name}>
              <span>
                <strong>{button.name}</strong>
                <span className="muted-copy">{button.role}</span>
              </span>
              <span className={button.pressed ? "state-pill state-pill--on" : "state-pill"}>
                {button.pressed === undefined ? "--" : button.pressed ? "Pressed" : "Released"}
              </span>
            </div>
          ))}
        </div>
      </section>

      <section className="panel" aria-labelledby="recent-feed-heading">
        <div className="panel-heading">
          <h2 id="recent-feed-heading">Recent feeds</h2>
          {snapshot.feedLogs.length > 3 ? <a className="inline-link" href="#logs">All feeds</a> : null}
        </div>
        {snapshot.feedLogs.length === 0 ? (
          <div className="empty-state"><strong>No feeds yet</strong><span>Completed feeds appear here.</span></div>
        ) : (
          <ul className="row-list">
            {snapshot.feedLogs.slice(0, 3).map((feed) => (
              <li className="row" key={feed.id}>
                <time dateTime={feed.timestamp}>{formatFeedDate(feed.timestamp)}</time>
                <span className={feed.success ? "result" : "result result--danger"}>{feed.success ? "Done" : "Failed"}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
