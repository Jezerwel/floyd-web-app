import { expect, test, type Page } from "@playwright/test";

// Layout, keyboard and offline behaviour that only a real browser can show, with a fake feeder.
async function connect(page: Page, route: string) {
  await page.addInitScript(() => {
    const notifications = new Map<string, (value: unknown) => void>();
    let schedules: unknown[] = [];
    let commandsFail = false;
    let holdSave = false;
    let finishSave: (() => void) | undefined;
    const commands: string[] = [];
    const encode = (value: unknown) => new DataView(new TextEncoder().encode(JSON.stringify(value)).buffer);
    const send = (type: string, data: object, suffix = "9143") => notifications.get(suffix)?.({ type, data });
    Object.defineProperty(window, "feeder", { value: {
      commands,
      motor: (motorState: string) => send("sensor_data", { motorState, intermittent: motorState !== "idle", phaseRemainingMs: 45_000 }),
      failCommands: () => { commandsFail = true; },
      holdSave: () => { holdSave = true; },
      finishSave: () => finishSave?.(),
      setSchedules: (value: unknown[]) => { schedules = value; },
    } });
    const gatt = {
      connected: true,
      disconnect: () => { gatt.connected = false; },
      async getPrimaryService() {
        return {
          async getCharacteristic(uuid: string) {
            const suffix = uuid.slice(-4);
            const api = Object.assign(new EventTarget(), {
              value: null as DataView | null,
              async startNotifications() { return api; },
              async readValue() { return encode(schedules); },
              async writeValueWithResponse(buffer: ArrayBuffer) {
                if (suffix === "9147") send("status", { timeSynced: true }, "9144");
                if (suffix === "9145") {
                  schedules = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4)));
                  finishSave = () => send("control_response", { action: "set_schedules", success: true }, "9142");
                  if (!holdSave) finishSave();
                }
                if (suffix === "9141") {
                  if (commandsFail) throw new Error("GATT error");
                  commands.push(JSON.parse(new TextDecoder().decode(buffer)).action);
                }
              },
            });
            notifications.set(suffix, (value) => {
              api.value = encode(value);
              api.dispatchEvent(new Event("characteristicvaluechanged"));
            });
            return api;
          },
        };
      },
    };
    Object.defineProperty(navigator, "bluetooth", { value: {
      requestDevice: async () => Object.assign(new EventTarget(), { name: "HAGIS-AAAAAA", gatt }),
    } });
  });
  await page.goto(`/${route}`);
}

type Feeder = {
  commands: string[]; motor(state: string): void; failCommands(): void;
  holdSave(): void; finishSave(): void; setSchedules(value: unknown[]): void;
};
const feeder = (page: Page, action: keyof Omit<Feeder, "commands">, value?: unknown) =>
  page.evaluate(([name, argument]) => {
    const api = (window as unknown as { feeder: Record<string, (value?: unknown) => void> }).feeder;
    api[name as string](argument);
  }, [action, value] as const);
const connectButton = (page: Page) => page.getByRole("button", { name: "Connect feeder" });
const breakfast = {
  id: "b", label: "Breakfast", time: "08:00", daysOfWeek: "1", augerSpeed: 512, impellerSpeed: 1023,
  preSpinMs: 2500, feedMs: 3000, postSpinMs: 500, enabled: true,
};

for (const viewport of [{ width: 390, height: 844 }, { width: 390, height: 664 }, { width: 1280, height: 800 }]) {
  test.describe(`${viewport.width}×${viewport.height}`, () => {
    test.use({ viewport });

    test("a failed Stop is shown on screen and does not move the Stop button", async ({ page }, testInfo) => {
      await connect(page, "#controls");
      await connectButton(page).click();
      const feed = page.getByRole("button", { name: "Feed", exact: true });
      await feed.scrollIntoViewIfNeeded();
      const before = await feed.boundingBox();
      await feeder(page, "motor", "feeding");
      const stop = page.getByRole("button", { name: "Stop", exact: true });
      await expect(stop).toBeVisible();
      expect((await stop.boundingBox())!.y).toBeCloseTo(before!.y, 0);
      await feeder(page, "failCommands");
      await stop.click();
      const alert = page.getByRole("alert");
      await expect(alert).toContainText("Press Stop again");
      expect((await stop.boundingBox())!.y).toBeCloseTo(before!.y, 0);
      await expect(alert).toBeInViewport({ ratio: 1 });
      await expect(stop).toBeInViewport({ ratio: 1 });
      await page.screenshot({ path: testInfo.outputPath("stop-failed.png") });
    });

    test("other tabs show a Stop that nothing covers", async ({ page }, testInfo) => {
      await connect(page, "#dashboard");
      await connectButton(page).click();
      await feeder(page, "motor", "resting");
      const stop = page.getByRole("button", { name: "Stop", exact: true });
      await expect(stop).toBeInViewport({ ratio: 1 });
      await page.screenshot({ path: testInfo.outputPath("stop-bar.png") });
      await stop.click(); // fails if the bottom navigation covers it
      expect(await page.evaluate(() => (window as unknown as { feeder: Feeder }).feeder.commands)).toContain("stop_feed");
      await feeder(page, "motor", "idle");
      await expect(stop).toHaveCount(0);
    });
  });
}

test("focused controls are not hidden behind the bottom navigation", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 664 });
  await connect(page, "#controls");
  await connectButton(page).click();
  await expect(page.getByRole("button", { name: "Feed", exact: true })).toBeEnabled();
  const navTop = await page.locator(".sidebar").evaluate((element) => element.getBoundingClientRect().top);
  let checked = 0;
  for (let step = 0; step < 25; step += 1) {
    await page.keyboard.press("Tab");
    const bottom = await page.evaluate(() => {
      const active = document.activeElement;
      return active?.closest("main") && !active.matches("main") ? active.getBoundingClientRect().bottom : null;
    });
    if (bottom === null) continue;
    checked += 1;
    expect(bottom).toBeLessThanOrEqual(navTop);
  }
  expect(checked).toBeGreaterThan(4);
});

test("the time wheels are spinbuttons whose Up arrow adds", async ({ page }) => {
  await connect(page, "#controls");
  await connectButton(page).click();
  const wheel = page.getByRole("spinbutton").first();
  await expect(wheel).toHaveAccessibleName(/Feed/);
  const now = async () => Number(await wheel.getAttribute("aria-valuenow"));
  const [start, min, max] = [await now(), Number(await wheel.getAttribute("aria-valuemin")), Number(await wheel.getAttribute("aria-valuemax"))];
  await wheel.focus();
  await wheel.press("ArrowUp");
  await expect.poll(now).toBeGreaterThan(start);
  await wheel.press("ArrowDown");
  await expect.poll(now).toBe(start);
  await wheel.press("End");
  await expect.poll(now).toBe(max);
  await wheel.press("ArrowUp");
  await expect.poll(now).toBe(max);
  await wheel.press("Home");
  await expect.poll(now).toBe(min);
});

test("the feed speed cannot go down to a stopped impeller", async ({ page }) => {
  await connect(page, "#controls");
  await connectButton(page).click();
  const dial = page.getByRole("slider", { name: "Feed speed" });
  const shown = page.locator(".feed-button-value");
  await expect(dial).toHaveAttribute("aria-valuenow", "100");
  await expect(shown).toHaveText(/^100/);
  await dial.focus();
  await expect(async () => { // the dial ignores input for its first 100 ms
    await dial.press("Home");
    await expect(shown).toHaveText(/^10(?!0)/, { timeout: 250 });
  }).toPass({ timeout: 5_000 });
  await dial.press("ArrowUp");
  await expect(shown).toHaveText(/^11/);
  await expect(dial).toHaveAttribute("aria-valuenow", "11");
});

test("the schedule editor starts on Label, and saving keeps the focus", async ({ page }) => {
  await connect(page, "#schedule");
  await feeder(page, "setSchedules", [breakfast]);
  await connectButton(page).click();
  await page.getByRole("button", { name: "Add schedule" }).click();
  await expect(page.getByLabel("Label", { exact: true })).toBeFocused();
  await page.keyboard.press("Escape");
  const toggle = page.getByRole("checkbox", { name: "Enabled, Breakfast" });
  await feeder(page, "holdSave");
  await toggle.focus();
  await page.keyboard.press("Space");
  await expect(toggle).toHaveAttribute("aria-disabled", "true");
  await expect(toggle).toBeFocused();
  await feeder(page, "finishSave");
  await expect(toggle).not.toBeChecked();
  await expect(toggle).toBeFocused();
});

test("selections stay visible in high-contrast mode", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await connect(page, "#controls");
  const background = (name: string) => page.getByRole("button", { name, exact: true })
    .evaluate((element) => getComputedStyle(element).backgroundColor);
  expect(await background("Intermittent")).not.toBe(await background("Manual"));
});

test("text fields and the Feed button's focus ring have at least 3:1 contrast", async ({ page }) => {
  await connect(page, "#schedule");
  await connectButton(page).click();
  await page.getByRole("button", { name: "Add schedule" }).click();
  const border = await page.getByLabel("Time", { exact: true }).evaluate((element) => getComputedStyle(element).borderTopColor);
  await page.keyboard.press("Escape");
  await page.getByRole("link", { name: "Controls" }).click();
  const feed = page.getByRole("button", { name: "Feed", exact: true });
  await page.keyboard.press("Tab"); // keyboard mode, so that focus shows its ring
  await feed.focus();
  const ring = await feed.evaluate((element) => getComputedStyle(element).outlineColor);
  for (const color of [border, ring]) {
    const [red, green, blue] = color.match(/\d+/g)!.map(Number)
      .map((value) => value / 255).map((value) => (value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4));
    expect(1.05 / (0.2126 * red + 0.7152 * green + 0.0722 * blue + 0.05)).toBeGreaterThanOrEqual(3);
  }
});

test("opens from the saved copy when the network hangs or the server fails", async ({ page, context }) => {
  await page.goto("/#dashboard");
  await page.evaluate(() => navigator.serviceWorker.ready);
  await expect.poll(() => page.evaluate(() => Boolean(navigator.serviceWorker.controller))).toBe(true);
  let mode: "hang" | "fail" = "fail";
  await context.route((url) => url.pathname === "/", async (route) => {
    if (route.request().serviceWorker() === null) return route.fallback();
    if (mode === "fail") return route.fulfill({ status: 503, body: "down" });
    // hang: never answered
  });
  await page.reload();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  mode = "hang";
  await page.reload({ timeout: 10_000 });
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
});
