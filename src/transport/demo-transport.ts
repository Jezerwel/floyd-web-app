import type { CommandEnvelope, DeviceMessage, MotorDirection, MotorState, Schedule } from "@/protocol";
import type { FeederTransport, TransportSupport } from "./transport";

/**
 * Dev-only simulated feeder, enabled with `?demo` in `npm run dev`.
 * Lets you exercise the connected UI without hardware. Never bundled into production.
 */
export class DemoTransport implements FeederTransport {
  readonly kind = "bluetooth" as const;
  readonly support: TransportSupport = { available: true };
  readonly deviceName = "HAGIS-DEMO01";
  readonly chipId = "DEMO01";
  private readonly messages = new Set<(message: DeviceMessage) => void>();
  private readonly disconnects = new Set<(reason: string | null) => void>();
  private schedules: Schedule[] = [
    { id: "demo-morning", label: "Morning", time: "07:30", daysOfWeek: "1,2,3,4,5", augerSpeed: 768, impellerSpeed: 1023, preSpinMs: 1500, feedMs: 3000, postSpinMs: 1500, enabled: true },
    { id: "demo-evening", label: "Evening", time: "18:00", daysOfWeek: "0,6", augerSpeed: 768, impellerSpeed: 1023, preSpinMs: 1500, feedMs: 3000, postSpinMs: 1500, enabled: false },
  ];
  private state: { motorState: MotorState; auger: MotorDirection; impeller: MotorDirection; augerSpeed: number; impellerSpeed: number } = {
    motorState: "idle", auger: "brake", impeller: "brake", augerSpeed: 0, impellerSpeed: 0,
  };
  private timers: ReturnType<typeof setTimeout>[] = [];
  /** Like the firmware: restMs > 0 while an intermittent loop runs. */
  private restMs = 0;
  private phaseEndsAt = 0;

  async connect(): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve, 400));
    setTimeout(() => {
      this.emit({ type: "status", data: { connected: true, timeSynced: true }, timestamp: Date.now() });
      this.telemetry();
    }, 50);
  }

  async disconnect(): Promise<void> {
    this.clearTimers();
  }

  onMessage(listener: (message: DeviceMessage) => void): () => void {
    this.messages.add(listener);
    return () => this.messages.delete(listener);
  }

  onDisconnect(listener: (reason: string | null) => void): () => void {
    this.disconnects.add(listener);
    return () => this.disconnects.delete(listener);
  }

  async sendCommand(payload: CommandEnvelope): Promise<void> {
    const params = payload.parameters ?? {};
    if (payload.action === "start_feed") {
      const auger = Number(params.augerSpeed ?? 768);
      const impeller = Number(params.impellerSpeed ?? 1023);
      const feedMs = Math.min(Number(params.feedMs ?? 3000), 60_000);
      this.restMs = Math.min(Number(params.restMs ?? 0), 300_000);
      this.feedCycle(auger, impeller, feedMs);
    } else if (payload.action === "clear_jam") {
      this.restMs = 0;
      const duration = Number(params.duration ?? 2000);
      this.run([
        [0, { motorState: "jam_clear", auger: "reverse", impeller: "brake", augerSpeed: Number(params.speed ?? 768), impellerSpeed: 0 }],
        [duration, { motorState: "idle", auger: "brake", impeller: "brake", augerSpeed: 0, impellerSpeed: 0 }],
      ]);
    } else if (payload.action === "stop_feed") {
      this.restMs = 0;
      this.run([[0, { motorState: "idle", auger: "brake", impeller: "brake", augerSpeed: 0, impellerSpeed: 0 }]]);
    } else if (payload.action === "get_sensors") {
      this.telemetry();
    }
  }

  async syncTime(): Promise<void> {
    this.emit({ type: "status", data: { connected: true, timeSynced: true }, timestamp: Date.now() });
  }

  async readSchedules(): Promise<Schedule[]> {
    return this.schedules;
  }

  async writeSchedules(schedules: Schedule[]): Promise<void> {
    await new Promise((resolve) => setTimeout(resolve, 300));
    this.schedules = schedules;
  }

  /** One pre-spin -> feed -> post-spin cycle; with restMs, rests and runs the next one. */
  private feedCycle(auger: number, impeller: number, feedMs: number): void {
    const resting = this.restMs > 0;
    this.run([
      [0, { motorState: "pre_spin", auger: "brake", impeller: "forward", augerSpeed: 0, impellerSpeed: impeller }],
      [1500, { motorState: "feeding", auger: "forward", impeller: "forward", augerSpeed: auger, impellerSpeed: impeller }],
      [1500 + feedMs, { motorState: "post_spin", auger: "brake", impeller: "forward", augerSpeed: 0, impellerSpeed: impeller }],
      [3000 + feedMs, { motorState: resting ? "resting" : "idle", auger: "brake", impeller: "brake", augerSpeed: 0, impellerSpeed: 0 }],
    ], () => {
      this.emit({ type: "control_response", data: { action: "feed_complete", success: true, augerSpeed: auger, impellerSpeed: impeller, feedMs }, timestamp: Date.now() });
      if (resting) this.timers.push(setTimeout(() => this.feedCycle(auger, impeller, feedMs), this.restMs));
    }, [1500, feedMs, 1500, this.restMs]);
  }

  private run(steps: [number, DemoTransport["state"]][], done?: () => void, phaseLengths: number[] = []): void {
    this.clearTimers();
    steps.forEach(([delay, next], index) => {
      this.timers.push(setTimeout(() => {
        this.state = next;
        this.phaseEndsAt = Date.now() + (phaseLengths[index] ?? 0);
        this.telemetry();
        if (index === steps.length - 1) done?.();
      }, delay));
    });
  }

  private clearTimers(): void {
    this.timers.forEach(clearTimeout);
    this.timers = [];
  }

  private telemetry(): void {
    this.emit({
      type: "sensor_data",
      timestamp: Date.now(),
      data: {
        motorState: this.state.motorState,
        augerSpeed: this.state.augerSpeed,
        impellerSpeed: this.state.impellerSpeed,
        augerDirection: this.state.auger,
        impellerDirection: this.state.impeller,
        buttonAPressed: false,
        intermittent: this.state.motorState !== "idle" && this.restMs > 0,
        phaseRemainingMs: this.state.motorState === "idle" ? 0 : Math.max(0, this.phaseEndsAt - Date.now()),
      },
    });
  }

  private emit(message: DeviceMessage): void {
    for (const listener of this.messages) listener(message);
  }
}
