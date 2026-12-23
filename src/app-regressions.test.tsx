// Bugs found in review, checked through the real store, transport and screens.
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { App } from "./App";
import { HAGIS_BLE_COMMAND, parseDeviceMessage, type CommandEnvelope, type DeviceMessage, type Schedule } from "./protocol";
import { findScheduleConflict } from "./protocol/schedules";
import { FeederStoreProvider } from "./state/feeder-context";
import { FeederStore } from "./state/feeder-store";
import type { BluetoothApiLike, FeederTransport, TransportSupport } from "./transport/transport";
import { WebBluetoothTransport } from "./transport/web-bluetooth";

// The wheel needs real layout; its keyboard and ARIA are covered in tests/accessibility.spec.ts.
vi.mock("@ncdai/react-wheel-picker", () => ({ WheelPickerWrapper: () => null, WheelPicker: () => null }));

class FakeTransport implements FeederTransport {
  readonly kind = "bluetooth" as const;
  support: TransportSupport = { available: true };
  deviceName = "HAGIS-AAAAAA";
  chipId = "AAAAAA";
  commands: string[] = [];
  times: number[] = [];
  schedules: Schedule[] = [];
  connectImpl = async (): Promise<void> => {};
  timeImpl = async (): Promise<void> => {};
  commandImpl = async (): Promise<void> => {};
  private messages = new Set<(message: DeviceMessage) => void>();
  private disconnects = new Set<(reason: string | null) => void>();
  connect() { return this.connectImpl(); }
  async disconnect() {}
  onMessage(listener: (message: DeviceMessage) => void) { this.messages.add(listener); return () => this.messages.delete(listener); }
  onDisconnect(listener: (reason: string | null) => void) { this.disconnects.add(listener); return () => this.disconnects.delete(listener); }
  async sendCommand(payload: CommandEnvelope) { this.commands.push(payload.action); await this.commandImpl(); }
  async syncTime(seconds: number) { this.times.push(seconds); await this.timeImpl(); }
  async readSchedules() { return this.schedules; }
  async writeSchedules(schedules: Schedule[]) { this.schedules = schedules; }
  emit(type: string, data: Record<string, unknown>) {
    act(() => this.messages.forEach((listener) => listener({ type, data, timestamp: 1 })));
  }
  drop() { act(() => this.disconnects.forEach((listener) => listener(null))); }
}

function memoryStorage() {
  const values = new Map<string, string>();
  return {
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => void values.set(key, value),
    removeItem: (key: string) => void values.delete(key),
  };
}

const stores: FeederStore[] = [];
async function connected(transport: FakeTransport, now = () => Date.now()): Promise<FeederStore> {
  const store = new FeederStore({ transport, storage: memoryStorage(), now });
  stores.push(store);
  await act(async () => { await store.startConnection(); });
  return store;
}

function open(store: FeederStore, route: string) {
  window.location.hash = route;
  return render(<FeederStoreProvider store={store}><App /></FeederStoreProvider>);
}

const schedule = (id: string, time: string, feedMs = 3_000, daysOfWeek = "1"): Schedule => ({
  id, label: id, time, daysOfWeek, augerSpeed: 512, impellerSpeed: 1023, preSpinMs: 2_500, feedMs, postSpinMs: 500, enabled: true,
});

afterEach(() => {
  cleanup();
  stores.splice(0).forEach((store) => store.dispose());
  vi.useRealTimers();
  window.location.hash = "";
});

describe("connection", () => {
  it("sends Stop after a poll that is still in flight, instead of losing it", async () => {
    const written: string[] = [];
    let release: (() => void) | undefined;
    let hold = false;
    const characteristic = (uuid: string) => {
      let busy = false;
      const self = Object.assign(new EventTarget(), {
        value: null,
        async startNotifications() { return self; },
        async readValue() { return new DataView(new TextEncoder().encode("[]").buffer); },
        async writeValueWithResponse(bytes: BufferSource) {
          if (busy) throw new Error("GATT operation already in progress."); // as Chrome does
          busy = true;
          if (hold && uuid === HAGIS_BLE_COMMAND) await new Promise<void>((resolve) => { release = resolve; });
          busy = false;
          if (uuid === HAGIS_BLE_COMMAND) {
            written.push(JSON.parse(new TextDecoder().decode(new Uint8Array(bytes as ArrayBuffer))).action);
          }
        },
      });
      return self;
    };
    const characteristics = new Map<string, ReturnType<typeof characteristic>>();
    const gatt = {
      connected: true,
      async getPrimaryService() {
        return {
          async getCharacteristic(uuid: string) {
            if (!characteristics.has(uuid)) characteristics.set(uuid, characteristic(uuid));
            return characteristics.get(uuid)!;
          },
        };
      },
    };
    const bluetooth = {
      requestDevice: async () => Object.assign(new EventTarget(), { name: "HAGIS-AAAAAA", gatt }),
    } as unknown as BluetoothApiLike;
    const store = new FeederStore({ transport: new WebBluetoothTransport({ bluetooth, secureContext: true }), storage: memoryStorage() });
    stores.push(store);
    await store.startConnection();
    hold = true;
    const poll = store.requestSensorData();
    await vi.waitFor(() => expect(release).toBeDefined());
    hold = false;
    const stop = store.stopFeed();
    release?.();
    expect([await poll, await stop]).toEqual([true, true]);
    expect(written).toEqual(["get_sensors", "stop_feed"]);
  });

  it("gives up on a connect that never answers, and drops one that answers late", async () => {
    vi.useFakeTimers();
    let answer: (() => void) | undefined;
    const disconnect = vi.fn();
    const gatt = {
      connected: false,
      connect: () => new Promise((resolve) => { answer = () => resolve(gatt); }),
      disconnect,
      getPrimaryService: vi.fn(),
    };
    const bluetooth = {
      requestDevice: async () => Object.assign(new EventTarget(), { name: "HAGIS-AAAAAA", gatt }),
    } as unknown as BluetoothApiLike;
    const store = new FeederStore({ transport: new WebBluetoothTransport({ bluetooth, secureContext: true }), storage: memoryStorage() });
    stores.push(store);
    void store.startConnection();
    await vi.advanceTimersByTimeAsync(16_000);
    expect(store.getSnapshot().connectionState).toBe("error");
    expect(store.getSnapshot().connectionError?.message).toMatch(/did not answer/);
    disconnect.mockClear();
    answer?.();
    await vi.advanceTimersByTimeAsync(10);
    expect(disconnect).toHaveBeenCalled();
    expect(gatt.getPrimaryService).not.toHaveBeenCalled();
  });

  it("says it is reconnecting, and that a running feed may still be going", async () => {
    const transport = new FakeTransport();
    const store = await connected(transport);
    transport.emit("sensor_data", { motorState: "resting", intermittent: true, phaseRemainingMs: 60_000 });
    transport.connectImpl = () => new Promise(() => {});
    open(store, "#logs");
    transport.drop();
    expect(screen.getByText(/Reconnecting/)).toBeInTheDocument();
    expect(screen.queryByText(/browser dialog/)).toBeNull();
    expect(screen.getByText(/may still be/)).toBeInTheDocument();
  });

  it("does not give a second feeder the state of the first", async () => {
    const transport = new FakeTransport();
    const store = await connected(transport);
    transport.emit("sensor_data", { motorState: "feeding" });
    store.disconnectBle();
    transport.chipId = "BBBBBB";
    await store.startConnection();
    expect(store.getSnapshot().deviceData.motorState).toBeUndefined();
  });

  it("works when the browser blocks storage", () => {
    const original = Object.getOwnPropertyDescriptor(globalThis, "localStorage")!;
    Object.defineProperty(globalThis, "localStorage", { configurable: true, get() { throw new DOMException("Denied", "SecurityError"); } });
    try {
      expect(() => new FeederStore({ transport: new FakeTransport() }).dispose()).not.toThrow();
    } finally {
      Object.defineProperty(globalThis, "localStorage", original);
    }
  });
});

describe("feeding", () => {
  it("keeps the feed's error when the automatic poll succeeds or fails", async () => {
    vi.useFakeTimers();
    const transport = new FakeTransport();
    const store = await connected(transport);
    transport.emit("error", { message: "The feeder is busy." });
    transport.commandImpl = async () => { throw new Error("poll failed"); };
    await vi.advanceTimersByTimeAsync(10_000);
    transport.commandImpl = async () => {};
    await vi.advanceTimersByTimeAsync(10_000);
    expect(transport.commands).toContain("get_sensors");
    expect(store.getSnapshot().lastCommandError).toBe("The feeder is busy.");
  });

  it("combines the firmware's two telemetry messages", async () => {
    const transport = new FakeTransport();
    const store = await connected(transport);
    const deliver = (message: unknown) => {
      const parsed = parseDeviceMessage(new TextEncoder().encode(JSON.stringify(message)));
      transport.emit(parsed!.type, parsed!.data as Record<string, unknown>);
    };
    deliver({ type: "sensor_data", data: { motorState: "feeding", buttonAPressed: false, intermittent: true, phaseRemainingMs: 9_000 } });
    const { phaseEndsAt } = store.getSnapshot().deviceData;
    deliver({ type: "sensor_data", data: { augerSpeed: 512, impellerSpeed: 1023, augerDirection: "forward", impellerDirection: "forward" } });
    expect(store.getSnapshot().deviceData).toMatchObject({ motorState: "feeding", intermittent: true, phaseEndsAt, augerSpeed: 512 });
  });

  it("does not start a new feed when a tap meant for Stop lands just after the feed ended", async () => {
    let now = 1_000_000;
    const transport = new FakeTransport();
    const store = await connected(transport, () => now);
    open(store, "#controls");
    transport.emit("sensor_data", { motorState: "feeding" });
    expect(screen.getByRole("button", { name: "Stop" })).toBeEnabled();
    transport.emit("sensor_data", { motorState: "idle" });
    now += 300;
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Feed" })); });
    expect(transport.commands).not.toContain("start_feed");
    now += 1_000;
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Feed" })); });
    expect(transport.commands).toContain("start_feed");
  });

  it("never delays Stop, and ignores a held key only for Feed", async () => {
    const transport = new FakeTransport();
    const store = await connected(transport);
    open(store, "#controls");
    expect(fireEvent.keyDown(screen.getByRole("button", { name: "Feed" }), { key: "Enter", repeat: true })).toBe(false);
    transport.emit("sensor_data", { motorState: "pre_spin" });
    const stop = screen.getByRole("button", { name: "Stop" });
    expect(fireEvent.keyDown(stop, { key: "Enter", repeat: true })).toBe(true);
    await act(async () => { fireEvent.click(stop); });
    expect(transport.commands).toContain("stop_feed");
  });

  it("shows a failed Stop beside the dial, with Stop still usable", async () => {
    const transport = new FakeTransport();
    const store = await connected(transport);
    open(store, "#controls");
    transport.emit("sensor_data", { motorState: "feeding", phaseRemainingMs: 9_000 });
    transport.commandImpl = async () => { throw new Error("GATT error"); };
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Stop" })); });
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Stop failed. Press it again, or press the button on the feeder.");
    expect(alert.closest(".control-panel")).not.toBeNull();
    expect(screen.getByRole("button", { name: "Stop" })).toBeEnabled();
  });

  it("offers Stop on the other tabs only while the feeder runs", async () => {
    const transport = new FakeTransport();
    const store = await connected(transport);
    open(store, "#logs");
    expect(screen.queryByRole("button", { name: "Stop" })).toBeNull();
    transport.emit("sensor_data", { motorState: "resting", intermittent: true });
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Stop" })); });
    expect(transport.commands).toContain("stop_feed");
    transport.emit("sensor_data", { motorState: "idle" });
    expect(screen.queryByRole("region", { name: "Running feed" })).toBeNull();
  });

  it("announces each change once and stays quiet at first", async () => {
    const transport = new FakeTransport();
    const store = await connected(transport);
    const { container } = open(store, "#controls");
    const status = container.querySelector(".sr-only[role=status]")!;
    transport.emit("sensor_data", { motorState: "idle" });
    expect(status).toHaveTextContent(/^$/);
    for (const motorState of ["pre_spin", "feeding", "post_spin"]) {
      transport.emit("sensor_data", { motorState, phaseRemainingMs: 9_000 });
      expect(status).toHaveTextContent(/^Feeding$/);
    }
    expect(screen.getByText(/left/).closest("[role]")?.getAttribute("role")).not.toBe("status"); // the countdown
    transport.emit("sensor_data", { motorState: "idle" });
    expect(status).toHaveTextContent(/^Feeding stopped$/);
  });
});

describe("schedules", () => {
  it("finds feeds that would collide, across midnight and the week's end too", () => {
    const long = 60_000;
    expect(findScheduleConflict(schedule("a", "08:00"), [schedule("b", "08:00")])?.id).toBe("b");
    expect(findScheduleConflict(schedule("a", "08:01"), [schedule("b", "08:00", long)])?.id).toBe("b");
    expect(findScheduleConflict(schedule("a", "00:00", 3_000, "0"), [schedule("b", "23:59", long, "6")])?.id).toBe("b");
    expect(findScheduleConflict(schedule("a", "08:01"), [schedule("b", "08:00")])).toBeUndefined();
    expect(findScheduleConflict(schedule("a", "08:00"), [schedule("b", "08:00", 3_000, "2")])).toBeUndefined();
    expect(findScheduleConflict(schedule("a", "08:00"), [{ ...schedule("b", "08:00"), enabled: false }])).toBeUndefined();
    expect(findScheduleConflict(schedule("a", "08:00"), [schedule("a", "08:00")])).toBeUndefined();
  });

  it("refuses to save or switch on a colliding schedule, and says why", async () => {
    const transport = new FakeTransport();
    transport.schedules = [schedule("Breakfast", "08:00"), { ...schedule("Snack", "08:00"), enabled: false }];
    open(await connected(transport), "#schedule");
    await act(async () => { fireEvent.click(screen.getByRole("checkbox", { name: "Enabled, Snack" })); });
    expect(screen.getByRole("alert")).toHaveTextContent("Time overlaps with “Breakfast”.");
    fireEvent.click(screen.getByRole("button", { name: "Add schedule" }));
    const editor = screen.getByRole("dialog");
    fireEvent.change(within(editor).getByLabelText("Label"), { target: { value: "Dinner" } });
    fireEvent.click(within(editor).getByLabelText("Monday"));
    await act(async () => { fireEvent.click(within(editor).getByRole("button", { name: "Save schedule" })); });
    expect(within(editor).getByRole("alert")).toHaveTextContent("Time overlaps with “Breakfast”.");
    expect(within(editor).getByLabelText("Time")).toHaveFocus();
    expect(transport.schedules.filter((item) => item.enabled)).toHaveLength(1);
  });

  it("ties each error to its field and moves to the first one", async () => {
    open(await connected(new FakeTransport()), "#schedule");
    fireEvent.click(screen.getByRole("button", { name: "Add schedule" }));
    const editor = screen.getByRole("dialog");
    fireEvent.change(within(editor).getByLabelText("Label"), { target: { value: "Dinner" } });
    await act(async () => { fireEvent.click(within(editor).getByRole("button", { name: "Save schedule" })); });
    expect(within(editor).getByRole("group", { name: /Days/ })).toHaveAccessibleDescription(/Select at least/);
    expect(within(editor).getByLabelText("Sunday")).toHaveFocus();
    expect(within(editor).getByLabelText("Label")).not.toHaveAccessibleDescription();
  });

  it("clears the list's error when the editor closes", async () => {
    const transport = new FakeTransport();
    transport.schedules = Array.from({ length: 10 }, (_, index) => schedule(`s${index}`, `0${index}:00`));
    open(await connected(transport), "#schedule");
    fireEvent.click(screen.getByRole("button", { name: "Add schedule" }));
    const editor = screen.getByRole("dialog");
    fireEvent.change(within(editor).getByLabelText("Label"), { target: { value: "Extra" } });
    fireEvent.change(within(editor).getByLabelText("Time"), { target: { value: "20:00" } });
    fireEvent.click(within(editor).getByLabelText("Monday"));
    await act(async () => { fireEvent.click(within(editor).getByRole("button", { name: "Save schedule" })); });
    expect(screen.getAllByText(/at most 10/).length).toBeGreaterThan(0);
    fireEvent.click(within(editor).getByRole("button", { name: "Cancel" }));
    expect(screen.queryByText(/at most 10/)).toBeNull();
  });

  it("keeps a sensible focus through deleting", async () => {
    const transport = new FakeTransport();
    transport.schedules = [schedule("Breakfast", "08:00")];
    open(await connected(transport), "#schedule");
    fireEvent.click(screen.getByRole("button", { name: /Delete/ }));
    expect(screen.getByRole("button", { name: "Cancel" })).toHaveFocus();
    await act(async () => { fireEvent.click(screen.getByRole("button", { name: "Confirm delete Breakfast" })); });
    expect(transport.schedules).toEqual([]);
    expect(document.activeElement?.id).toBe("schedule-list-heading");
  });

  it("sends the clock again when pairing held up the first write", async () => {
    let now = 1_700_000_000_000;
    const transport = new FakeTransport();
    transport.timeImpl = async () => { if (transport.times.length === 1) now += 45_000; };
    await connected(transport, () => now);
    expect(transport.times.at(-1)).toBe(Math.floor(now / 1000));
  });

  it("shows a failed clock update although the feeder has an older time", async () => {
    const transport = new FakeTransport();
    transport.timeImpl = async () => { transport.emit("status", { timeSynced: true }); throw new Error("Clock write failed"); };
    open(await connected(transport), "#schedule");
    expect(screen.getAllByText(/Clock write failed|could not be updated/).length).toBeGreaterThan(0);
  });
});
