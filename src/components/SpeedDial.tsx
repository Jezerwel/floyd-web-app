import CircularSlider from "@fiojs/react-circular-slider";
import type { ReactNode } from "react";
import { FEED_SPEED_MAX, FEED_SPEED_MIN } from "./feed-duration";

interface SpeedDialProps {
  value: number;
  disabled: boolean;
  onChange: (value: number) => void;
  /** Rendered in the dial's centre, above the arc (the Feed button). */
  center: ReactNode;
}

const SIZE = 216;
const NAVY = "#1b1464";
const NAVY_MID = "#1053a4";
const CYAN = "#00b7ff";

/** Gauge-style dial for feed speed (impeller), 10–100 %, over a 270° arc, with a control in its centre. */
export function SpeedDial({ value, disabled, onChange, center }: SpeedDialProps) {
  return (
    <div className="speed-dial">
      {/* Only the arc locks; the centre control stays usable (it becomes Stop during a feed). */}
      <div className="speed-dial-arc" inert={disabled} aria-disabled={disabled || undefined}>
      <CircularSlider
        width={SIZE}
        min={FEED_SPEED_MIN}
        max={FEED_SPEED_MAX}
        dataIndex={value - FEED_SPEED_MIN} // a position counted from min, not a value
        arcStart={225}
        arcEnd={135}
        trackDraggable
        // Touch laptops and tablets with a mouse: accept both input types.
        useMouseAdditionalToTouch
        ariaLabel="Feed speed"
        label="Feed speed"
        appendToValue="%"
        knobColor={NAVY}
        knobSize={26}
        hideKnobRing
        trackColor="#e1e8f3"
        trackSize={14}
        progressSize={14}
        progressGradient={[NAVY, NAVY_MID, CYAN]}
        // The centre control shows the value; hide the library's own label.
        renderLabelValue={<span hidden />}
        // An empty child replaces the library's default drag icon on the knob.
        children={<span />}
        onChange={(next) => {
          const parsed = Number(next);
          if (Number.isFinite(parsed)) onChange(parsed);
        }}
      />
      </div>
      {center}
    </div>
  );
}
