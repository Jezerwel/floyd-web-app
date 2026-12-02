import { WheelPicker, WheelPickerWrapper, type WheelPickerOption } from "@ncdai/react-wheel-picker";
import "@ncdai/react-wheel-picker/style.css";
import { DURATION_MAX_S, DURATION_MIN_S } from "./feed-duration";

const OPTIONS: WheelPickerOption<number>[] = Array.from(
  { length: DURATION_MAX_S - DURATION_MIN_S + 1 },
  (_, index) => {
    const seconds = DURATION_MIN_S + index;
    return { value: seconds, label: String(seconds).padStart(2, "0"), textValue: String(seconds) };
  },
);

interface DurationWheelProps {
  value: number;
  /** id of the visible label element; each wheel on a page needs its own. */
  labelId: string;
  disabled: boolean;
  onChange: (seconds: number) => void;
}

/** Looping wheel of whole seconds, 1–30. Scroll, drag, or use the arrow keys. */
export function DurationWheel({ value, labelId, disabled, onChange }: DurationWheelProps) {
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
          options={OPTIONS}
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
      <span className="duration-wheel-unit" aria-hidden="true">sec</span>
      {/* The library has no ARIA of its own; announce the value here. */}
      <output className="sr-only" aria-live="polite">{value === 1 ? "1 second" : `${value} seconds`}</output>
    </div>
  );
}
