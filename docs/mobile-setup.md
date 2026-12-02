# Floyd on Android and iPhone

Use Chrome on Android to open the Floyd web app over HTTPS. You can install it from the Chrome menu. Use the native Floyd Feeder build on iPhone for Bluetooth access.

## Pair a feeder

1. In Arduino IDE, select **ESP32S3 Dev Module** from the **esp32** package by Espressif Systems. Use version 3.3.13 and ArduinoJson 7. Set **USB CDC On Boot** to Enabled and **Flash Size** to 4MB, then compile and flash `firmware/FloydFeeder`.
2. For initial pairing, connect the SuperMini by USB and open a serial monitor at 115200 baud. Disconnect the 5 V buck from the SuperMini while USB is plugged in.
3. Select **Connect feeder** and choose your Floyd feeder.
4. If your phone asks for a Bluetooth pairing code, enter the six digits printed in the serial monitor. Pair only with a feeder you can identify.

The feeder requires authenticated Bluetooth writes for motor commands, schedules, and clock sync. If a phone had a previous Bluetooth bond and pairing fails after flashing, remove the old pairing in the phone's Bluetooth settings and try again.

## ESP32-S3 SuperMini and HC-160A S2 wiring

| Signal | SuperMini pin | Driver control input |
| --- | --- | --- |
| Impeller forward | GPIO3 | A |
| Impeller reverse | GPIO1 | B |
| Impeller PWM | GPIO4, through a PC817 | PA |
| Auger forward | GPIO8 | a |
| Auger reverse | GPIO9 | b |
| Auger PWM | GPIO5, through a PC817 | Pa |
| Ground | GND | G |

Button A (start) connects GPIO6 to GND when pressed. Button B (stop) connects GPIO7 to GND when pressed. Internal pull-ups hold both pins high when released. The firmware brakes a motor with both direction outputs low and switches direction with PWM off. It never drives both direction outputs high. Add 10 kΩ pull-downs on A, B, a and b so the motors stay braked while the SuperMini resets.

Each PC817 pulls its PWM input low while the SuperMini pin is high, so the firmware inverts the PWM (`PWM_INVERTED`). The PC817 is slow, so the sketch uses 1 kHz PWM. Both motors are capped at 98% duty (`MOTOR_MAX_PERCENT`), because the HC-160A switches off above 98%. Speed-ups ramp over 0.8 s for the impeller and 0.3 s for the auger, which keeps the RS-775 start current within the 20 A buck. The app still sends speeds from 0 to 1023.

Power: the 4S Molicel P26A pack gives 16.8 V full and 10.0 V empty. Set the 20 A buck to 12 V for the driver and motors; the HC-160A needs at least 9 V. The mini 5 V buck feeds the SuperMini 5V pin.

[ESP32-S3 SuperMini pinout](https://qualityrcparts.com/esp32-s3-supermini-pinout/) · [HC-160A S2 connection diagrams](https://manuals.plus/m/f920b7568c6751c3a585a1ad914baef40151562fe72caf1b8724f64f3e78afcb.pdf) · [PC817 datasheet](https://media.digikey.com/pdf/Data%20Sheets/Sharp%20PDFs/PC817%20Series.pdf) · [Molicel P26A datasheet](https://www.molicel.com/wp-content/uploads/INR18650P26A_1.4_Product-Data-Sheet-of-INR-18650-P26A-80087.pdf)

## Install the iPhone development build

Use macOS with Xcode 26 or later, Node.js 22 or later, and a physical iPhone. From the app repository, run:

```sh
npm ci
npm run build
npx cap sync ios
npx cap open ios
```

In Xcode, select a signing team and a bundle identifier available to that team. Select your iPhone and run the App target. The app bundles the same Floyd interface and uses the phone's native Bluetooth connection.

## Check both phones

On each physical phone, pair with the feeder, confirm the feeder clock syncs, save a schedule, and reconnect to confirm the schedule was stored. On a feeder with its moving parts clear, run a short feed, stop it, and check the log. With Bluetooth off, check that the app reports a connection failure and lets you reconnect when Bluetooth returns.
