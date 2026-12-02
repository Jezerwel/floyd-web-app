interface MetricCardProps {
  label: string;
  value: string;
  detail?: string;
  tone?: "active" | "warning" | "neutral";
  ariaLabel?: string;
}

export function MetricCard({ label, value, detail, tone = "neutral", ariaLabel }: MetricCardProps) {
  return (
    <article className={`metric-card metric-card--${tone}`} aria-label={ariaLabel}>
      <p className="metric-label">{label}</p>
      <p className="metric-value">{value}</p>
      {detail ? <p className="metric-detail">{detail}</p> : null}
    </article>
  );
}
