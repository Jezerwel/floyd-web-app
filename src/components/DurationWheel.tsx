import { useMemo } from "react";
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
  return (
    <div
      className="duration-wheel"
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
      {/* The library has no ARIA of its own; announce the value here. */}
      <output className="sr-only" aria-live="polite">{spokenDuration(value)}</output>
    </div>
  );
}
