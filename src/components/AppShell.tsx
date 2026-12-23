import type { PropsWithChildren } from "react";
import { navigate, useHashRoute, type AppRoute } from "@/hooks/use-hash-route";
import { useFeederSnapshot, useFeederStore } from "@/state/feeder-context";
import { ConnectionPanel } from "./ConnectionPanel";
import { feedAnnouncement, isRunning, motorLabel } from "./feed-status";
import { NavIcon } from "./NavIcon";

const NAV_ITEMS: readonly { route: AppRoute; label: string }[] = [
  { route: "dashboard", label: "Dashboard" },
  { route: "controls", label: "Controls" },
  { route: "schedule", label: "Schedule" },
  { route: "logs", label: "Logs" },
];

export function AppShell({ children }: PropsWithChildren) {
  const route = useHashRoute();
  const snapshot = useFeederSnapshot();
  const store = useFeederStore();
  // Controls has its own Stop button and error text beside it.
  const showFeedBar = route !== "controls" && isRunning(snapshot);
  const label = NAV_ITEMS.find((item) => item.route === route)?.label ?? "Dashboard";

  return (
    <div className="app-shell">
      <a
        className="skip-link"
        href="#main-content"
        onClick={(event) => {
          event.preventDefault();
          document.getElementById("main-content")?.focus();
        }}
      >
        Skip to content
      </a>
      <aside className="sidebar" aria-label="Primary navigation">
        <a className="brand" href="#dashboard" aria-label="HAGIS dashboard">
          <img className="brand-mark" src="/icon-192.svg" alt="" width="32" height="32" />
          <span>HAGIS</span>
        </a>
        <nav className="nav-list">
          {NAV_ITEMS.map((item) => (
            <a
              key={item.route}
              className={`nav-link ${route === item.route ? "nav-link--active" : ""}`}
              href={`#${item.route}`}
              onClick={() => {
                navigate(item.route);
                // Each tab is a new screen: start it at the top, like a native tab bar.
                window.scrollTo(0, 0);
              }}
              aria-current={route === item.route ? "page" : undefined}
            >
              <NavIcon route={item.route} />
              <span>{item.label}</span>
            </a>
          ))}
        </nav>
      </aside>

      <main className="main-content">
        <div className="page-header">
          <img className="page-logo" src="/icon-192.svg" alt="" width="36" height="36" />
          <h1 id="main-content" className="page-title" tabIndex={-1}>{label}</h1>
        </div>
        <p className="sr-only" role="status">{feedAnnouncement(snapshot)}</p>
        <ConnectionPanel showCommandError={route !== "controls" && !showFeedBar} />
        {children}
        {showFeedBar ? (
          <section className="feed-bar" aria-label="Running feed">
            <span role={snapshot.lastCommandError ? "alert" : undefined}>
              {snapshot.lastCommandError ?? motorLabel(snapshot.deviceData.motorState)}
            </span>
            {/* Only ever stops: it goes away when the feeder is idle, it never turns into Feed. */}
            <button type="button" className="button button--danger" onClick={() => void store.stopFeed()}>Stop</button>
          </section>
        ) : null}
      </main>
    </div>
  );
}
