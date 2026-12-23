import { useRef, useState, type FormEvent } from "react";
import {
  daysStringToFlags,
  findScheduleConflict,
  flagsToDaysString,
  formatTimeDisplay,
  validateSchedule,
  type Schedule,
} from "@/protocol";
import { useFeederSnapshot, useFeederStore } from "@/state/feeder-context";
import type { FeederSnapshot } from "@/state/feeder-store";
import { DurationWheel } from "./DurationWheel";
import { FEED_AUGER_SPEED, FEED_POST_SPIN_MS, FEED_PRE_SPIN_MS, msToWheelSeconds } from "./feed-duration";
import { StatusBanner } from "./StatusBanner";

const DAY_LABELS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"] as const;

interface ScheduleForm {
  label: string;
  time: string;
  daysOfWeek: string;
  feedSeconds: number;
  enabled: boolean;
}

const ERROR_FIELDS = [
  { field: "label", inputId: "schedule-label", matches: (error: string) => error.startsWith("Label") },
  { field: "time", inputId: "schedule-time", matches: (error: string) => error.startsWith("Time") },
  { field: "days", inputId: "schedule-day-0", matches: (error: string) => error.startsWith("Select at least") },
] as const;

type ErrorField = (typeof ERROR_FIELDS)[number]["field"];

function errorField(error: string): (typeof ERROR_FIELDS)[number] | undefined {
  return ERROR_FIELDS.find((item) => item.matches(error));
}

function conflictMessage(conflict: Schedule): string {
  return `Time overlaps with “${conflict.label}”. The feeder runs one feed at a time and would skip one of them.`;
}

const emptyForm: ScheduleForm = {
  label: "",
  time: "08:00",
  daysOfWeek: "",
  feedSeconds: 3,
  enabled: true,
};

export function ScheduleView() {
  const snapshot = useFeederSnapshot();
  return <ScheduleEditor key={snapshot.isConnected ? snapshot.chipId : "disconnected"} snapshot={snapshot} />;
}

function ScheduleEditor({ snapshot }: { snapshot: FeederSnapshot }) {
  const store = useFeederStore();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [draft, setDraft] = useState<{ id: string; isNew: boolean } | null>(null);
  const [form, setForm] = useState<ScheduleForm>(emptyForm);
  const [errors, setErrors] = useState<string[]>([]);
  const [conflictError, setConflictError] = useState<string | null>(null);
  const listHeadingRef = useRef<HTMLHeadingElement>(null);
  const [deleteId, setDeleteId] = useState<string | null>(null);
  const saving = snapshot.scheduleState === "saving";
  const loading = snapshot.scheduleState === "loading" || snapshot.scheduleState === "unloaded";
  const canEdit = snapshot.isConnected && snapshot.scheduleState === "ready" && !snapshot.clockSyncPending;

  function describedBy(field: ErrorField): string | undefined {
    return errors.some((error) => errorField(error)?.field === field) ? `schedule-error-${field}` : undefined;
  }

  function showErrors(next: string[]): void {
    setErrors(next);
    const first = ERROR_FIELDS.find((item) => next.some(item.matches));
    if (first) document.getElementById(first.inputId)?.focus();
  }

  function clearListErrors(): void {
    setConflictError(null);
    store.clearScheduleError();
  }

  function openAdd(): void {
    clearListErrors();
    setDraft({ id: `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 9)}`, isNew: true });
    setForm(emptyForm);
    setErrors([]);
  }

  function openEdit(schedule: Schedule): void {
    clearListErrors();
    setDraft({ id: schedule.id, isNew: false });
    setForm({
      label: schedule.label,
      time: schedule.time,
      daysOfWeek: schedule.daysOfWeek,
      feedSeconds: msToWheelSeconds(schedule.feedMs),
      enabled: schedule.enabled,
    });
    setErrors([]);
  }

  function closeDialog(): void {
    if (saving) return;
    dialogRef.current?.close?.();
    setDraft(null);
    setErrors([]);
    store.clearScheduleError();
  }

  function toggleDay(index: number): void {
    const days = daysStringToFlags(form.daysOfWeek);
    days[index] = !days[index];
    setForm((current) => ({ ...current, daysOfWeek: flagsToDaysString(days) }));
  }

  async function saveSchedule(event: FormEvent<HTMLFormElement>): Promise<void> {
    event.preventDefault();
    if (!canEdit || !draft) return;
    const existing = snapshot.schedules.find((item) => item.id === draft.id);
    if (!draft.isNew && !existing) {
      setErrors(["This schedule was removed. Close the editor and reload the list."]);
      return;
    }
    const schedule: Schedule = {
      id: draft.id,
      label: form.label.trim(),
      time: form.time,
      daysOfWeek: form.daysOfWeek,
      augerSpeed: FEED_AUGER_SPEED,
      impellerSpeed: existing?.impellerSpeed ?? 1023,
      preSpinMs: FEED_PRE_SPIN_MS,
      feedMs: form.feedSeconds * 1000,
      postSpinMs: FEED_POST_SPIN_MS,
      enabled: form.enabled,
    };
    const validationErrors = validateSchedule(schedule);
    if (validationErrors.length > 0) {
      showErrors(validationErrors);
      return;
    }
    const conflict = findScheduleConflict(schedule, snapshot.schedules);
    if (conflict) {
      showErrors([conflictMessage(conflict)]);
      return;
    }

    const updated = existing
      ? snapshot.schedules.map((item) => (item.id === draft.id ? schedule : item))
      : [...snapshot.schedules, schedule];
    const ok = await store.publishScheduleSync(updated);
    if (ok) closeDialog();
  }

  async function toggleEnabled(schedule: Schedule): Promise<void> {
    if (!canEdit) return;
    const toggled = { ...schedule, enabled: !schedule.enabled };
    const conflict = findScheduleConflict(toggled, snapshot.schedules);
    setConflictError(conflict ? conflictMessage(conflict) : null);
    if (conflict) return;
    await store.publishScheduleSync(snapshot.schedules.map((item) => (item.id === schedule.id ? toggled : item)));
  }

  async function deleteSchedule(schedule: Schedule): Promise<void> {
    const ok = await store.publishScheduleSync(snapshot.schedules.filter((item) => item.id !== schedule.id));
    if (!ok) return;
    setDeleteId(null);
    listHeadingRef.current?.focus(); // the row and its buttons are gone
  }

  return (
    <div className="view-stack">
      {snapshot.isConnected && (!snapshot.clockSynced || snapshot.clockError) ? (
        <StatusBanner tone="warning">
          {snapshot.clockSyncPending
            ? "Syncing the feeder clock…"
            : snapshot.clockSynced
              ? "The feeder clock could not be updated. Scheduled feeds may run at the wrong time."
              : "The feeder clock is not confirmed. Scheduled feeds may not run."}
          {snapshot.clockError ? <p>{snapshot.clockError}</p> : null}
          <button
            type="button"
            className="button button--quiet"
            disabled={loading || saving || snapshot.clockSyncPending}
            onClick={() => void store.syncClock()}
          >
            Retry clock sync
          </button>
        </StatusBanner>
      ) : null}
      {snapshot.scheduleError && !draft ? (
        <StatusBanner tone="error">
          {snapshot.scheduleError}
          {snapshot.scheduleState === "error" ? (
            <button type="button" className="button button--quiet" disabled={snapshot.clockSyncPending} onClick={() => void store.reloadSchedules()}>
              Reload schedules
            </button>
          ) : null}
        </StatusBanner>
      ) : null}
      {conflictError ? (
        <StatusBanner tone="error" onDismiss={() => setConflictError(null)}>{conflictError}</StatusBanner>
      ) : null}
      <section className="panel" aria-labelledby="schedule-list-heading">
        <div className="panel-heading">
          <div>
            <h2 id="schedule-list-heading" ref={listHeadingRef} tabIndex={-1}>Feeding schedule</h2>
            <p className="panel-subtitle">Stored on the feeder, up to 10</p>
          </div>
          <button type="button" className="button button--primary" onClick={openAdd} disabled={!canEdit}>Add schedule</button>
        </div>

        {saving ? <p className="empty-inline" role="status">Saving schedules…</p> : null}
        {!snapshot.isConnected ? (
          <p className="empty-inline">Connect to a feeder to see its schedules.</p>
        ) : loading ? (
          <p className="empty-inline" role="status">Loading schedules…</p>
        ) : snapshot.scheduleState === "error" && snapshot.schedules.length === 0 ? null : snapshot.schedules.length === 0 ? (
          <div className="empty-state">
            <strong>No schedules</strong>
            <span>Add a time and at least one day.</span>
          </div>
        ) : (
          <div className="schedule-list">
            {snapshot.schedules.map((schedule) => {
              const days = daysStringToFlags(schedule.daysOfWeek);
              return (
                <article className="schedule-row" key={schedule.id}>
                  <div className="schedule-main">
                    <div>
                      <h3>{schedule.label}</h3>
                      <p className="schedule-time">
                        {formatTimeDisplay(schedule.time)}
                        <span className="schedule-duration">{msToWheelSeconds(schedule.feedMs)} s feed</span>
                      </p>
                    </div>
                    <div className="weekday-list" role="img" aria-label={`Runs on ${DAY_LABELS.filter((_, index) => days[index]).join(", ") || "no days"}`}>
                      {days.map((selected, index) => (
                        <span className={selected ? "weekday weekday--selected" : "weekday"} key={DAY_LABELS[index]}>
                          {DAY_LABELS[index].slice(0, 2)}
                        </span>
                      ))}
                    </div>
                  </div>
                  <div className="schedule-actions">
                    <label className="switch-label">
                      <input
                        type="checkbox"
                        checked={schedule.enabled}
                        aria-label={`Enabled, ${schedule.label}`}
                        disabled={!canEdit && !saving}
                        aria-disabled={saving || undefined} // keeps the focus here while it saves
                        onChange={() => void toggleEnabled(schedule)}
                      />
                      <span>Enabled</span>
                    </label>
                    <button type="button" className="button button--quiet" onClick={() => openEdit(schedule)} aria-label={`Edit ${schedule.label}`} disabled={!canEdit}>
                      Edit
                    </button>
                    {deleteId === schedule.id ? (
                      <>
                        <button type="button" className="button button--danger" onClick={() => void deleteSchedule(schedule)} aria-label={`Confirm delete ${schedule.label}`} disabled={!canEdit}>Confirm delete</button>
                        {/* Focus Cancel, not Confirm: a held Enter key must not delete. */}
                        <button
                          type="button"
                          className="button button--quiet"
                          autoFocus
                          onClick={(event) => {
                            event.currentTarget.parentElement?.querySelector("button")?.focus(); // Edit
                            setDeleteId(null);
                          }}
                        >
                          Cancel
                        </button>
                      </>
                    ) : (
                      <button type="button" className="button button--quiet button--danger-text" onClick={() => setDeleteId(schedule.id)} aria-label={`Delete ${schedule.label}`} disabled={!canEdit}>
                        Delete
                      </button>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        )}
      </section>

      {draft ? (
        <dialog
          className="modal"
          ref={(dialog) => {
            dialogRef.current = dialog;
            if (!dialog || dialog.open) return;
            if (dialog.showModal) dialog.showModal();
            else dialog.setAttribute("open", "");
            document.getElementById("schedule-label")?.focus(); // showModal() picks the Close button
          }}
          aria-labelledby="schedule-dialog-title"
          onCancel={(event) => { event.preventDefault(); closeDialog(); }}
        >
          <form className="modal-form" onSubmit={(event) => void saveSchedule(event)}>
            <div className="modal-heading">
              <h2 id="schedule-dialog-title">{draft.isNew ? "New schedule" : "Edit schedule"}</h2>
              <button type="button" className="icon-button" onClick={closeDialog} aria-label="Close schedule dialog" disabled={saving}>×</button>
            </div>
            {snapshot.scheduleError ? (
              <StatusBanner tone="error">
                {snapshot.scheduleError}
                {snapshot.scheduleState === "error" ? (
                  <button type="button" className="button button--quiet" disabled={snapshot.clockSyncPending} onClick={() => void store.reloadSchedules()}>
                    Reload schedules
                  </button>
                ) : null}
              </StatusBanner>
            ) : null}
            {errors.length > 0 ? (
              <div className="form-errors" role="alert">
                {errors.map((error) => {
                  const field = errorField(error)?.field;
                  return <p key={error} id={field && `schedule-error-${field}`}>{error}</p>;
                })}
              </div>
            ) : null}
            <label className="field" htmlFor="schedule-label">
              <span>Label</span>
              <input
                id="schedule-label"
                name="label"
                type="text"
                disabled={saving}
                value={form.label}
                onChange={(event) => setForm((current) => ({ ...current, label: event.target.value }))}
                aria-invalid={errors.some((error) => error === "Label is required.")}
                aria-describedby={describedBy("label")}
              />
            </label>
            <label className="field" htmlFor="schedule-time">
              <span>Time</span>
              <input
                id="schedule-time"
                name="time"
                type="time"
                disabled={saving}
                value={form.time}
                onChange={(event) => setForm((current) => ({ ...current, time: event.target.value }))}
                aria-invalid={errors.some((error) => error.startsWith("Time"))}
                aria-describedby={describedBy("time")}
              />
            </label>
            <fieldset className="field weekday-fieldset" disabled={saving} aria-describedby={describedBy("days")}>
              <legend>Days</legend>
              <div className="day-checkboxes">
                {DAY_LABELS.map((day, index) => (
                  <label className="day-chip" key={day}>
                    <input
                      id={`schedule-day-${index}`}
                      type="checkbox"
                      aria-label={day}
                      checked={daysStringToFlags(form.daysOfWeek)[index]}
                      onChange={() => toggleDay(index)}
                    />
                    <span aria-hidden="true">{day.slice(0, 3)}</span>
                  </label>
                ))}
              </div>
            </fieldset>
            <div className="field field--wheel">
              <span id="schedule-duration-label">Feed duration <span className="field-unit">(min:sec)</span></span>
              <DurationWheel
                labelId="schedule-duration-label"
                value={form.feedSeconds}
                disabled={saving}
                onChange={(feedSeconds) => setForm((current) => ({ ...current, feedSeconds }))}
              />
            </div>
            <label className="switch-label switch-label--form">
              <input type="checkbox" checked={form.enabled} disabled={saving} onChange={(event) => setForm((current) => ({ ...current, enabled: event.target.checked }))} />
              <span>Enabled</span>
            </label>
            <div className="modal-actions">
              <button type="button" className="button button--quiet" onClick={closeDialog} disabled={saving}>Cancel</button>
              <button type="submit" className="button button--primary" disabled={!canEdit}>{saving ? "Saving…" : "Save schedule"}</button>
            </div>
          </form>
        </dialog>
      ) : null}
    </div>
  );
}
