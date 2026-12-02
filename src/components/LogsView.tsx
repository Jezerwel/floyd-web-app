import { useFeederSnapshot } from "@/state/feeder-context";

const PWM_MAX = 1023;

function percent(pwm: number): number {
  return Math.round((pwm / PWM_MAX) * 100);
}

function formatFeedDate(timestamp: string): string {
  return new Date(timestamp).toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
}

export function LogsView() {
  const snapshot = useFeederSnapshot();

  return (
    <div className="view-stack">
      <section className="panel" aria-labelledby="feed-history-heading">
        <div className="panel-heading">
          <div>
            <h2 id="feed-history-heading">Feed history</h2>
            <p className="panel-subtitle">Saved in this browser</p>
          </div>
          <span className="count">{snapshot.feedLogs.length}</span>
        </div>
        {snapshot.feedLogs.length === 0 ? (
          <div className="empty-state"><strong>No feed history</strong><span>Feeds from the app, schedules and Button A appear here.</span></div>
        ) : (
          <ul className="row-list">
            {snapshot.feedLogs.map((feed) => (
              <li className="row row--stacked" key={feed.id}>
                <div className="row-line">
                  <time dateTime={feed.timestamp}>{formatFeedDate(feed.timestamp)}</time>
                  <span className={feed.success ? "result" : "result result--danger"}>{feed.success ? "Done" : "Failed"}</span>
                </div>
                <div className="log-values">
                  <span>{Math.round(feed.feedMs / 1000)}s</span>
                  <span>Auger {percent(feed.augerSpeed)}%</span>
                  <span>Spread {percent(feed.impellerSpeed)}%</span>
                </div>
                {feed.errorMessage ? <p className="error-copy">{feed.errorMessage}</p> : null}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
