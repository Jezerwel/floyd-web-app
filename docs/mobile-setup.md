# HAGIS on Android and iPhone

Use Chrome on Android to open the HAGIS web app over HTTPS. You can install it from the Chrome menu. Use the native HAGIS build on iPhone for Bluetooth access.

## Pair a feeder

1. In Arduino IDE, select **ESP32S3 Dev Module** from the **esp32** package by Espressif Systems. Use version 3.3.13 and ArduinoJson 7. Set **USB CDC On Boot** to Enabled and **Flash Size** to 4MB, then compile and flash `firmware/HAGIS`.
2. For initial pairing, connect the SuperMini by USB and open a serial monitor at 115200 baud. Disconnect the 5 V buck from the SuperMini while USB is plugged in.
3. Select **Connect feeder** and choose your HAGIS feeder.
4. If your phone asks for a Bluetooth pairing code, enter the six digits printed in the serial monitor. Pair only with a feeder you can identify.

The feeder requires authenticated Bluetooth writes for motor commands, schedules, and clock sync. If a phone had a previous Bluetooth bond and pairing fails after flashing, remove the old pairing in the phone's Bluetooth settings and try again.

A phone that connects but does not pair is disconnected after 90 seconds, so it cannot keep the feeder busy or awake.

The feeder remembers three phones. Pairing a fourth replaces the one paired longest ago. A phone that pairs without the code cannot replace any of them.

To make the feeder forget all phones, for example after losing one:

1. Hold Button A while you switch the feeder on, or while you wake it from sleep.
2. Keep holding for 10 to 30 seconds, then release. A shorter or longer hold changes nothing.
3. Remove the feeder in each phone's own Bluetooth settings, then pair again with the code from the serial monitor.

**Forget** in the app only clears the feeder's name from the app. It does not remove the pairing.

## ESP32-S3 SuperMini and HC-160A S2 wiring

Every driver input goes through its own PC817 optocoupler, so no signal wire joins the SuperMini to the driver. Both bucks run from the same battery and share its negative, so the two grounds still meet at the battery. The optos keep motor current off the signal lines.

| Signal | SuperMini pin | Driver control input |
| --- | --- | --- |
| Impeller forward | GPIO2 | A |
| Impeller reverse | GPIO4 | B |
| Impeller PWM | GPIO1 | PA |
| Auger forward | GPIO6 | a |
| Auger reverse | GPIO5 | b |
| Auger PWM | GPIO7 | Pa |

Button A (start / stop) connects GPIO8 to GND when pressed. The internal pull-up holds the pin high when released. It starts a feed when the feeder is idle, and stops whatever is running: a single, scheduled or intermittent feed, or clearing a jam. While the schedule editor is open, close it first to reach Stop. None of these pins are boot strapping pins.

The firmware brakes a motor with both direction inputs low at the driver and switches direction with PWM off. It never drives both direction inputs high.

`OPTO_INVERTED` in the sketch sets the polarity of all six PC817 lines. To check it, unplug the SuperMini and measure driver input A to driver GND:

| Reading | Output wiring | Setting | While the SuperMini is off or starting |
| --- | --- | --- | --- |
| About 0 V | Resistor from the input to driver GND | `false` (default, bench-tested) | All inputs low: braked, 0% PWM |
| About 5 V | Resistor from the input to driver 5 V | `true` | A = B = high and PA/Pa high |

The resistor-to-GND wiring is the safer choice, because the motors stay braked while the SuperMini boots. With the resistor-to-5 V wiring, check what the HC-160A does with A and B both high before you power the motors.

The PC817 is slow, so the sketch uses 1 kHz PWM. The impeller is capped at 75% duty (`IMPELLER_MAX_PERCENT`) and the auger at 98% (`AUGER_MAX_PERCENT`), because the HC-160A switches off above 98%. The app still sends speeds from 0 to 1023, and 1023 maps to each motor's cap, so 100% on the Feed speed dial is 75% at the impeller. Speed-ups ramp over 0.8 s for the impeller and 0.3 s for the auger, which keeps the RS-775 start current within the 20 A buck.

Each feed runs in four steps:

1. The impeller spins up alone for 2.5 s so its start current settles. The firmware never uses less, whatever the app or a schedule sends.
2. The auger runs forward at 50% with the impeller for the feed duration set in the app (Button A: 5 s).
3. The auger stops and the impeller runs 0.5 s more to throw the seeds left in it.
4. Both motors brake.

The feeder runs one feed at a time. A schedule that comes due during another feed is skipped, and one that the clock jumps over (when the app corrects it) is missed. Neither runs late. A connected app shows both in its log. The app does not let you save two schedules that would overlap.

If the feeder restarts during a scheduled feed, it does not start that feed again. If its program hangs for 5 seconds, a watchdog switches the motors off and restarts it. The watchdog is software on the same chip, so it does not replace a fuse or a power switch.

Sleep: after 5 minutes with no feed running and no app connected, the SuperMini goes into deep sleep and its Bluetooth turns off. It stays awake while the app is connected.

- Press Button A once to wake it. That press only wakes it and does not feed; connect the app within 5 minutes.
- It wakes on its own about a minute before the next enabled schedule, runs the feed, and sleeps again 5 minutes later.
- The clock and schedules survive sleep. The sleep clock is less accurate than the awake one, so a scheduled feed can be a little off the exact minute. The app corrects the clock every time it connects. A full power loss clears the clock until the app connects, unless you fit the clock module below.
- The motor lines are held off while it sleeps. With USB plugged in, the serial port disconnects while it sleeps.

Power: the 4S Molicel P26A pack gives 16.8 V full and 10.0 V empty. Set the 20 A buck to 12 V for the driver and motors; the HC-160A needs at least 9 V. The mini 5 V buck feeds the SuperMini 5V pin.

[ESP32-S3 SuperMini pinout](https://qualityrcparts.com/esp32-s3-supermini-pinout/) · [HC-160A S2 connection diagrams](https://manuals.plus/m/f920b7568c6751c3a585a1ad914baef40151562fe72caf1b8724f64f3e78afcb.pdf) · [PC817 datasheet](https://media.digikey.com/pdf/Data%20Sheets/Sharp%20PDFs/PC817%20Series.pdf) · [Molicel P26A datasheet](https://www.molicel.com/wp-content/uploads/INR18650P26A_1.4_Product-Data-Sheet-of-INR-18650-P26A-80087.pdf)

## Keep the clock through a power cut (optional)

The ESP32 forgets the time when it loses power. A DS3231 clock module with its own coin cell keeps it, so schedules go on when the power returns. Feeds that were due during the cut are not made up.

| DS3231 module | SuperMini pin |
| --- | --- |
| VCC | 3V3 (never 5V: the module would put 5 V on the signal pins) |
| GND | GND |
| SDA | GPIO9 |
| SCL | GPIO10 |

1. Switch the feeder off, wire the module and fit its coin cell.
2. Switch on and connect the app once. That sets the clock and copies it to the module. The serial monitor prints `[clock] saved to the DS3231`.
3. To test it, disconnect the app, cut the power for a minute and switch on again. The serial monitor prints `[clock] restored from the DS3231`.

Some DS3231 boards (often marked ZS-042) have a charging circuit meant for a rechargeable LIR2032. Do not fit a normal CR2032 in one of those unless its charging resistor or diode is removed.

The module keeps the time, not the daylight-saving rules. Connect the app after the clocks change.

## Install the iPhone development build

Use macOS with Xcode 26 or later, Node.js 22 or later, and a physical iPhone. From the app repository, run:

```sh
npm ci
npm run build
npx cap sync ios
npx cap open ios
```

In Xcode, select a signing team and a bundle identifier available to that team. Select your iPhone and run the App target. The app bundles the same HAGIS interface and uses the phone's native Bluetooth connection.

## Test the firmware without a feeder

`npm run test:firmware` runs the real sketch on a computer against fake hardware. It needs g++ and, the first time, internet access for ArduinoJson. It cannot check wiring, motor currents or a real phone's Bluetooth.

## Check both phones

On each physical phone, pair with the feeder, confirm the feeder clock syncs, save a schedule, and reconnect to confirm the schedule was stored. On a feeder with its moving parts clear, run a short feed, stop it, and check the log. With Bluetooth off, check that the app reports a connection failure and lets you reconnect when Bluetooth returns.
