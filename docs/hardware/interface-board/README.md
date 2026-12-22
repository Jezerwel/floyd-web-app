# HAGIS interface board, rev A

Carries the six PC817 channels, the relay driver, the 5 V distribution and the sensor connectors.
112 x 96 mm, two layers, through-hole parts only. **Proposed design: never manufactured or bench-tested.**

Motor current does not pass through this board. See `../hagis-4g-schematic.pdf` for the circuit and
`../hagis-4g-setup.pdf` for the enclosure layout, wiring and first power-up steps.

## Files

- `hagis-interface.kicad_pcb`: the board, opens in KiCad 7 or later
- `hagis-interface-gerbers.zip`: manufacturing files
- `bom.csv`: parts on the board
- `drc-report.txt`: KiCad rule check
- `build_board.py`: rebuilds all of the above (`/usr/bin/python3 build_board.py`, needs KiCad 7).
  It overwrites manual edits made in KiCad. The netlist lives in this script; there is no KiCad schematic.

## J1, 16-way cable to the ESP32

Pin 1 has the square pad and the triangle mark. Odd pins are the left column.
Break the ESP32 end out into single wires: it does not plug straight into the LilyGO.

| Pin | Signal | LilyGO | Pin | Signal | LilyGO |
|---|---|---|---|---|---|
| 1 | +3V3 | 3V3 | 2 | GND | GND |
| 3 | SDA | GPIO2 | 4 | SCL | GPIO1 |
| 5 | Button A | GPIO8 | 6 | Food sensor XSHUT | GPIO39 |
| 7 | Seed beam | GPIO42 | 8 | GND | GND |
| 9 | Impeller A | GPIO15 | 10 | Impeller B | GPIO16 |
| 11 | Impeller PA | GPIO7 | 12 | Auger a | GPIO6 |
| 13 | Auger b | GPIO40 | 14 | Auger Pa | GPIO41 |
| 15 | Relay enable | GPIO38 | 16 | GND | GND |

## J2, driver

Pins 1-8: +5V (from the driver), GND, A, B, PA, a, b, Pa. Match by the names printed on the HC-160A, not by position.

## Before ordering

- Check each connector and part you bought against its footprint, printed 1:1 on paper.
- Leave out R4 and R5 if the sensor modules already have I2C pull-ups.
