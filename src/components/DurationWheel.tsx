import { useMemo, type KeyboardEvent } from "react";
import { WheelPicker, WheelPickerWrapper, type WheelPickerOption } from "@ncdai/react-wheel-picker";
import "@ncdai/react-wheel-picker/style.css";
import { DURATION_MAX_S, DURATION_MIN_S, formatMmSs, spokenDuration } from "./feed-duration";

interface DurationWheelProps {
  value: number;
  /** id of the visible label element; each wheel on a page needs its own. */
  labelId: string;
  disabled: boolean;
  onChange: (seconds: number) => void;
  /** Seconds. Defaults: the feed range, 1–60 in steps of 1. */
  min?: number;
  max?: number;
  step?: number;
}

function buildOptions(min: number, max: number, step: number): WheelPickerOption<number>[] {
  const options: WheelPickerOption<number>[] = [];
  for (let seconds = min; seconds <= max; seconds += step) {
    options.push({ value: seconds, label: formatMmSs(seconds), textValue: String(seconds) });
  }
  return options;
}

/** Looping wheel of durations shown as mm:ss; label it with the unit. Scroll, drag, or use the arrow keys. */
export function DurationWheel({
  value,
  labelId,
  disabled,
  onChange,
  min = DURATION_MIN_S,
  max = DURATION_MAX_S,
  step = 1,
}: DurationWheelProps) {
  const options = useMemo(() => buildOptions(min, max, step), [min, max, step]);

  // The library's focusable element has no role, name or value, so give it a spinbutton's.
  function describeWheel(root: HTMLDivElement | null): void {
    const wheel = root?.querySelector("[data-rwp]");
    if (!wheel) return;
    const attributes = {
      role: "spinbutton",
      "aria-labelledby": labelId,
      "aria-valuemin": String(min),
      "aria-valuemax": String(max),
      "aria-valuenow": String(value),
      "aria-valuetext": spokenDuration(value),
    };
    for (const [name, text] of Object.entries(attributes)) wheel.setAttribute(name, text);
    for (const list of wheel.children) list.setAttribute("aria-hidden", "true");
  }

  // A spinbutton's Up arrow adds; the library's goes to the option above, which is smaller.
  function handleKey(event: KeyboardEvent): void {
    const next = { ArrowUp: value + step, ArrowDown: value - step, Home: min, End: max }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    event.stopPropagation();
    onChange(Math.min(max, Math.max(min, next)));
  }

  return (
    <div
      className="duration-wheel"
      ref={describeWheel}
      onKeyDownCapture={handleKey}
      role="group"
      aria-labelledby={labelId}
      inert={disabled}
      aria-disabled={disabled || undefined}
    >
      <WheelPickerWrapper className="duration-wheel-picker">
        <WheelPicker
          options={options}
          value={value}
          onValueChange={onChange}
          infinite
          visibleCount={16}
          optionItemHeight={36}
          classNames={{
            optionItem: "duration-wheel-option",
            highlightWrapper: "duration-wheel-highlight",
            highlightItem: "duration-wheel-highlight-item",
          }}
        />
      </WheelPickerWrapper>
    </div>
  );
}
