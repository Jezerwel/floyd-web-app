import { Capacitor } from "@capacitor/core";
import { FEEDER_SLEEP_MINUTES } from "@/protocol";
import { useFeederSnapshot, useFeederStore } from "@/state/feeder-context";
import { StatusBanner } from "./StatusBanner";

function connectionLabel(state: string, isNative: boolean): string {
  if (state === "connected") return "Connected";
  if (state === "scanning") return isNative ? "Looking for feeders…" : "Choose your feeder in the browser dialog";
  if (state === "connecting") return "Connecting…";
  if (state === "error") return "Connection failed";
  return "Not connected";
}

export function ConnectionPanel() {
  const snapshot = useFeederSnapshot();
  const store = useFeederStore();
  const isNative = Capacitor.isNativePlatform();
  const busy = snapshot.connectionState === "scanning" || snapshot.connectionState === "connecting";
  const unavailable = !snapshot.transportSupport.available;
  const dot = snapshot.isConnected ? "online" : busy ? "busy" : "offline";

  return (
    <section className="panel connection-panel" aria-labelledby="connection-heading">
      <div className="connection-row">
        <div className="connection-summary">
          <span className={`status-dot status-dot--${dot}`} aria-hidden="true" />
          <div>
            <h2 id="connection-heading">{snapshot.deviceName ?? "Feeder"}</h2>
            <p className="panel-subtitle" role="status" aria-live="polite">
              {connectionLabel(snapshot.connectionState, isNative)}
            </p>
          </div>
        </div>
        <div className="connection-actions">
          {snapshot.chipId ? (
            <button type="button" className="button button--quiet" onClick={() => store.forgetFeeder()} disabled={busy}>
              Forget
            </button>
          ) : null}
          {!snapshot.isConnected ? (
            <button
              type="button"
              className="button button--primary"
              onClick={() => void (snapshot.connectionState === "error" ? store.retryConnection() : store.startConnection())}
              disabled={busy || unavailable}
              aria-busy={busy}
            >
              {busy ? "Connecting…" : snapshot.connectionState === "error" ? "Retry connection" : "Connect feeder"}
            </button>
          ) : (
            <button type="button" className="button button--secondary" onClick={() => store.disconnectBle()}>
              Disconnect
            </button>
          )}
        </div>
      </div>

      {snapshot.connectionError ? (
        <StatusBanner tone="error">{snapshot.connectionError.message}</StatusBanner>
      ) : null}
      {snapshot.lastCommandError ? (
        <StatusBanner tone="error" onDismiss={() => store.clearCommandError()}>
          {snapshot.lastCommandError}
        </StatusBanner>
      ) : null}
      {unavailable ? (
        <StatusBanner tone="warning">
          {snapshot.transportSupport.reason ?? "Web Bluetooth is unavailable in this browser."}
        </StatusBanner>
      ) : null}

      <p className="connection-note">
        {snapshot.isConnected
          ? `The feeder stays awake while connected and sleeps ${FEEDER_SLEEP_MINUTES} minutes after you disconnect. Scheduled feeds still run while it sleeps.`
          : `Feeder not showing up? It may be asleep: it sleeps after ${FEEDER_SLEEP_MINUTES} minutes without the app. Press its button once to wake it (that press doesn’t feed), then connect.`}
      </p>
      {!snapshot.isConnected || snapshot.clockSyncPending ? (
        <p className="connection-note">
          Asked for a pairing code? It is printed in the feeder’s serial monitor at 115200 baud.
        </p>
      ) : null}
    </section>
  );
}
