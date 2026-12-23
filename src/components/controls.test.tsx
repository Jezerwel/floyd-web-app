import { afterEach, describe, expect, it, vi } from "vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { CommandEnvelope, DeviceMessage, Schedule } from "@/protocol";
import type { FeederTransport, TransportSupport } from "@/transport/transport";
import { FeederStore } from "@/state/feeder-store";
import { FeederStoreProvider } from "@/state/feeder-context";
import { ControlsView } from "./ControlsView";

// The wheel animates with real layout too; stub it to its value contract: options + value in, onValueChange out.
vi.mock("@ncdai/react-wheel-picker", () => ({
  WheelPickerWrapper: ({ children }: { children: React.ReactNode }) => <>{children}</>,
  WheelPicker: ({ options, value, onValueChange }: { options: { value: number }[]; value: number; onValueChange: (value: number) => void }) => (
    <select value={value} onChange={(event) => onValueChange(Number(event.target.value))}>
      {options.map((option) => <option key={option.value} value={option.value}>{option.value}</option>)}
    </select>
  ),
}));

// The dial needs real layout to mount, which jsdom lacks; the browser run covers it.
// This stub keeps the props contract: dataIndex (a position counted from min) in, onChange (a value) out.
vi.mock("@fiojs/react-circular-slider", () => ({
  default: ({ ariaLabel, min, dataIndex, onChange }: { ariaLabel: string; min: number; dataIndex: number; onChange: (value: number) => void }) => (
    <input type="range" aria-label={ariaLabel} value={min + dataIndex} onChange={(event) => onChange(Number(event.target.value))} />
  ),
}));

class ViewTransport implements FeederTransport {
  readonly kind = "bluetooth" as const;
  readonly support: TransportSupport = { available: true };
  readonly deviceName = "HAGIS-VIEW";
  readonly chipId = "VIEW";
  readonly commands: CommandEnvelope[] = [];
  readonly scheduleWrites: Schedule[][] = [];
  private readonly messages = new Set<(message: DeviceMessage) => void>();
  private readonly disconnects = new Set<(reason: string | null) => void>();

  async connect(): Promise<void> {}
  async disconnect(): Promise<void> {}
  onMessage(listener: (message: DeviceMessage) => void): () => void {
    this.messages.add(listener);
    return () => this.messages.delete(listener);
  }
  onDisconnect(listener: (reason: string | null) => void): () => void {
    this.disconnects.add(listener);
    return () => this.disconnects.delete(listener);
  }
  async sendCommand(payload: CommandEnvelope): Promise<void> {
    this.commands.push(payload);
  }
  async syncTime(): Promise<void> {}
  async readSchedules(): Promise<Schedule[]> {
    return [];
  }
  async writeSchedules(schedules: Schedule[]): Promise<void> {
    this.scheduleWrites.push(schedules);
  }
  emit(message: DeviceMessage): void {
    for (const listener of this.messages) listener(message);
  }
}

const FEED_TIME = "Feed time (min:sec)";
const REST_TIME = "Rest time (min:sec)";

/** The wheel inside the labelled group. */
function wheel(name: string): HTMLSelectElement {
  return within(screen.getByRole("group", { name })).getByRole("combobox") as HTMLSelectElement;
}

function optionValues(select: HTMLSelectElement): number[] {
  return Array.from(select.options, (option) => Number(option.value));
}

async function connect(store: FeederStore): Promise<void> {
  await act(async () => {
    await store.startConnection();
  });
}

function renderControls(transport: ViewTransport, now: () => number = () => 1234): FeederStore {
  const store = new FeederStore({ transport, now });
  render(
    <FeederStoreProvider store={store}>
      <ControlsView />
    </FeederStoreProvider>,
  );
  return store;
}

afterEach(() => {
  document.body.innerHTML = "";
  localStorage.clear();
});

describe("ControlsView", () => {
  it("keeps FEED unavailable while disconnected", () => {
    const store = renderControls(new ViewTransport());
    expect(screen.getByRole("button", { name: "Feed" })).toBeDisabled();
    store.dispose();
  });

  it("opens on Intermittent and sends feed time, rest time and speed for a looping feed", async () => {
    const transport = new ViewTransport();
    const store = renderControls(transport);
    await connect(store);
    expect(screen.getByRole("button", { name: "Intermittent" })).toHaveAttribute("aria-pressed", "true");

    fireEvent.change(screen.getByRole("slider", { name: "Feed speed" }), { target: { value: "80" } });
    fireEvent.change(wheel(FEED_TIME), { target: { value: "45" } });
    fireEvent.change(wheel(REST_TIME), { target: { value: "120" } });
    fireEvent.click(screen.getByRole("button", { name: "Feed" }));

    await waitFor(() => expect(transport.commands).toHaveLength(1));
    expect(transport.commands[0]).toMatchObject({
      action: "start_feed",
      parameters: {
        augerSpeed: 512,
        impellerSpeed: Math.round(80 * 10.23),
        preSpinMs: 2500,
        feedMs: 45000,
        postSpinMs: 500,
        restMs: 120000,
      },
    });
    store.dispose();
  });

  it("limits feed time to 1 minute and rest time to 5 minutes", async () => {
    const store = renderControls(new ViewTransport());
    const feed = optionValues(wheel(FEED_TIME));
    const rest = optionValues(wheel(REST_TIME));
    expect([Math.min(...feed), Math.max(...feed)]).toEqual([1, 60]);
    // Rest moves in 10-second steps: 0:10, 0:20, ... 5:00.
    expect(rest).toEqual(Array.from({ length: 30 }, (_, index) => (index + 1) * 10));
    fireEvent.click(screen.getByRole("button", { name: "Manual" }));
    expect(Math.max(...optionValues(wheel(FEED_TIME)))).toBe(60);
    store.dispose();
  });

  it("sends a one-time feed without a rest time in Manual", async () => {
    const transport = new ViewTransport();
    const store = renderControls(transport);
    await connect(store);
    fireEvent.click(screen.getByRole("button", { name: "Manual" }));
    expect(screen.queryByRole("group", { name: REST_TIME })).not.toBeInTheDocument();
    fireEvent.change(wheel(FEED_TIME), { target: { value: "12" } });
    fireEvent.click(screen.getByRole("button", { name: "Feed" }));

    await waitFor(() => expect(transport.commands).toHaveLength(1));
    expect(transport.commands[0].parameters).toMatchObject({ feedMs: 12000 });
    expect(transport.commands[0].parameters).not.toHaveProperty("restMs");
    store.dispose();
  });

  it("shows Stop and the time to the next feed while the loop rests", async () => {
    const transport = new ViewTransport();
    // The countdown compares against the real clock, so the store uses it too.
    const store = renderControls(transport, Date.now);
    await connect(store);
    fireEvent.click(screen.getByRole("button", { name: "Manual" }));
    act(() => {
      transport.emit({
        type: "sensor_data",
        timestamp: 1234,
        data: { motorState: "resting", intermittent: true, phaseRemainingMs: 95_000 },
      });
    });

    // A running loop brings its own tab back, and the mode can't change until it stops.
    expect(screen.getByRole("button", { name: "Intermittent" })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("button", { name: "Manual" })).toBeDisabled();
    expect(screen.getByText(/^Resting · next feed in 01:3[45]$/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Stop" }));
    await waitFor(() => expect(transport.commands.at(-1)?.action).toBe("stop_feed"));
    store.dispose();
  });

  it("saves, applies and deletes intermittent settings, and keeps them after a reload", async () => {
    const transport = new ViewTransport();
    const store = renderControls(transport);
    fireEvent.change(wheel(FEED_TIME), { target: { value: "20" } });
    fireEvent.change(wheel(REST_TIME), { target: { value: "90" } });
    fireEvent.change(screen.getByRole("slider", { name: "Feed speed" }), { target: { value: "60" } });
    fireEvent.click(screen.getByRole("button", { name: "Save current" }));
    expect(screen.getByRole("button", { name: "Saved" })).toHaveAttribute("aria-disabled", "true");
    store.dispose();

    // A fresh screen reads the saved setting back.
    document.body.innerHTML = "";
    const reloaded = renderControls(new ViewTransport());
    const preset = screen.getByRole("button", { name: "20 sec feed · 1 min 30 sec rest · 60%" });
    expect(wheel(FEED_TIME).value).toBe("3");
    fireEvent.click(preset);
    expect(wheel(FEED_TIME).value).toBe("20");
    expect(wheel(REST_TIME).value).toBe("90");
    expect(screen.getByRole("slider", { name: "Feed speed" })).toHaveValue("60");

    fireEvent.click(screen.getByRole("button", { name: "Delete 20 sec feed · 1 min 30 sec rest · 60%" }));
    expect(document.activeElement?.id).toBe("presets-heading");
    expect(screen.queryByRole("button", { name: "20 sec feed · 1 min 30 sec rest · 60%" })).not.toBeInTheDocument();
    expect(JSON.parse(localStorage.getItem("floyd-intermittent-presets") ?? "[]")).toEqual([]);
    reloaded.dispose();
  });

  it("hides Clear jam until the feeder supports it", async () => {
    const transport = new ViewTransport();
    const store = renderControls(transport);
    await act(async () => {
      await store.startConnection();
    });
    expect(screen.queryByRole("button", { name: /clear jam/i })).not.toBeInTheDocument();
    store.dispose();
  });
});
