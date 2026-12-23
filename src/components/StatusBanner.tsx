import type { ReactNode } from "react";

interface StatusBannerProps {
  tone: "error" | "warning" | "info" | "success";
  children: ReactNode;
  onDismiss?: () => void;
  /** Not announced, for text that changes all the time. */
  quiet?: boolean;
}

export function StatusBanner({ tone, children, onDismiss, quiet = false }: StatusBannerProps) {
  return (
    <div className={`status-banner status-banner--${tone}`} role={quiet ? undefined : tone === "error" ? "alert" : "status"}>
      <div>{children}</div>
      {onDismiss ? (
        <button type="button" className="icon-button" onClick={onDismiss} aria-label="Dismiss message">
          ×
        </button>
      ) : null}
    </div>
  );
}
