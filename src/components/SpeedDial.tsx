import CircularSlider from "@fiojs/react-circular-slider";

interface SpeedDialProps {
  value: number;
  disabled: boolean;
  onChange: (value: number) => void;
}

const SIZE = 216;
const NAVY = "#1b1464";
const NAVY_MID = "#1053a4";
const CYAN = "#00b7ff";

/** Gauge-style dial for feed speed (impeller), 0–100 %, over a 270° arc. */
export function SpeedDial({ value, disabled, onChange }: SpeedDialProps) {
  return (
    <div className="speed-dial" inert={disabled} aria-disabled={disabled || undefined}>
      <CircularSlider
        width={SIZE}
        min={0}
        max={100}
        dataIndex={value}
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
        renderLabelValue={
          <div className="speed-dial-face" aria-hidden="true">
            <span className="speed-dial-value">{value}</span>
            <span className="speed-dial-unit">%</span>
          </div>
        }
        // An empty child replaces the library's default drag icon on the knob.
        children={<span />}
        onChange={(next) => {
          const parsed = Number(next);
          if (Number.isFinite(parsed)) onChange(parsed);
        }}
      />
    </div>
  );
}
