"""Draws the enclosure layout, wiring table and first power-up steps. Run: python setup_layout.py"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch, Rectangle

RED, BLK, ORG, BLU, GRN = "#c62828", "#222222", "#e07b00", "#1565c0", "#2e7d32"
fig, ax = plt.subplots(figsize=(16.5, 11.7))
ax.set_aspect("equal"); ax.axis("off")
ax.set_xlim(-42, 372); ax.set_ylim(-60, 242)
fig.subplots_adjust(0.01, 0.01, 0.99, 0.95)
fig.suptitle("HAGIS 4G setup  |  Enclosure layout, to scale, inside about 270 x 215 x 90 mm  |  Rev P3, PROPOSED", fontsize=14, y=0.98)
ax.add_patch(FancyBboxPatch((0, 0), 270, 215, boxstyle="round,pad=0,rounding_size=6", fc="#fafafa", ec=BLK, lw=2))


def box(x, y, w, h, text, fc="#e3f2fd", size=8.5):
    ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=BLK, lw=1.2, zorder=3))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=size, zorder=4)


def wire(pts, color, lw, n=None, at=0):
    ax.plot(*zip(*pts), color=color, lw=lw, zorder=2, solid_joinstyle="round")
    if n:
        (x1, y1), (x2, y2) = pts[at], pts[at + 1]
        ax.text((x1 + x2) / 2, (y1 + y2) / 2, str(n), fontsize=8, color="white", ha="center", va="center", zorder=6,
                bbox=dict(boxstyle="circle,pad=0.22", fc=color, ec="none"))


OLD = "#eeeeee"
box(2, 22, 109, 56, "U8 solar charger\nGV-5-Li-14.2V or equal\n109 x 56 x 29 mm\n\nBattery BT1, F1 and F4 are outside this box,\non the tray in the equipment bay")
box(118, 30, 32, 20, "RS1 shunt\n+ INA226", size=8)
box(118, 62, 32, 12, "star GND", "#cfcfcf", 8)
box(160, 24, 30, 30, "K1\nrelay")
box(202, 30, 50, 18, "R7  0.1 Ω, 10 W", size=8)
box(202, 104, 60, 54, "U7 driver\nHC-160A S2\n(existing)\nC1 + D3 on its\npower terminals", OLD, 8)
box(160, 66, 28, 26, "U3 5 V\nbuck", size=8)
box(20, 98, 33, 111, "U4\nLilyGO\n4G board\n\nUSB port\nreachable\n\n18650\nholder\nempty")
box(74, 108, 112, 96, "HAGIS interface board rev C, 112 x 96 mm\n\nleft edge: 16-way cable to U4\nright edge: driver signals\ntop edge: sensors and Button A\nbottom edge: 5 V, SW2, interlock, relay")
box(118, 80, 32, 11, "F3  3 A", size=8)
# panel parts
for x, w, t in ((96, 30, "SW1\nBATT-OFF-EXT"), (134, 26, "J1 XT60"), (184, 24, "F2\n15 A"), (222, 24, "vent"), (54, 28, "SW2\n5 V")):
    box(x, -20, w, 16, t, "#fff3e0", 8)
box(-38, 172, 30, 16, "LTE antenna", "#fff3e0", 8)
for y, t in ((140, "M1 impeller"), (118, "M2 auger")):
    box(282, y - 7, 34, 14, t, OLD, 8)
box(282, 152, 54, 24, "cable glands:\nlid, beam, tach,\nswitches S2, S3,\nButton A", "#fff3e0", 8)
# wiring
for y, h, t in ((82, 16, "battery"), (62, 13, "solar panel"), (42, 13, "water probes")): box(-38, y, 30, h, t, "#fff3e0", 8)
wire([(-8, 93), (116.3, 93), (116.3, 8), (104, 8), (104, -4)], RED, 4, 1)
wire([(-8, 72), (2, 72)], ORG, 2, 5)
wire([(147, -4), (147, 9), (196, 9), (196, -4)], RED, 3)
wire([(190, -4), (190, 3), (124.5, 3), (124.5, -4)], RED, 3, 2, 1)
wire([(120.7, -4), (120.7, 30)], RED, 4, 3)
wire([(150, 40), (160, 40)], RED, 4, 4)
wire([(190, 40), (202, 40)], RED, 4)
wire([(236, 48), (236, 104)], RED, 4, 6)
wire([(-8, 88), (113.6, 88), (113.6, 68), (118, 68)], BLK, 3.5, 7)
wire([(150, 63), (246, 63), (246, 104)], BLK, 4, 8, 1)
wire([(153, 40), (153, 85), (150, 85)], RED, 1.8)
wire([(150, 88), (174, 88), (174, 92), (174, 98), (142, 98), (142, 108)], ORG, 1.8, 9, 3)
wire([(166, 92), (166, 102), (85, 102), (85, 108)], RED, 1.8, 10, 1)
wire([(102, 108), (102, 98), (68, 98), (68, -4)], RED, 1.8, 11, 1)
wire([(119, 108), (119, 105), (60, 105), (60, 104), (53, 104)], RED, 1.8, 12, 2)
wire([(170, 108), (170, 100), (194, 100), (194, 48), (190, 48)], ORG, 1.5, 13, 2)
wire([(74, 165), (53, 165)], BLU, 5, 14)
wire([(186, 150), (202, 150)], BLU, 4, 15)
wire([(262, 140), (282, 140)], RED, 3, 16)
wire([(262, 118), (282, 118)], RED, 2.4, 17)
wire([(150, 204), (150, 209), (194, 209), (194, 168), (282, 168)], GRN, 3, 18, 3)
wire([(110, 204), (110, 212), (62, 212), (62, 96.5), (155, 96.5), (155, 46), (150, 46)], GRN, 1.3)
wire([(158, 108), (158, 104), (197, 104), (197, 96), (275, 96), (275, 170), (282, 170)], ORG, 1.5, 19, 3)
wire([(20, 180), (-8, 180)], GRN, 2)
rows = [("#", "Wire", "Size"), ("1", "Battery + > F1 (at BT1) > SW1", "12 AWG"), ("2", "J1 + > F2 > SW1", "14 AWG"),
        ("3", "SW1 common > shunt", "12 AWG"), ("4", "Shunt > K1 contact, and > F3", "12 / 18"),
        ("5", "U8 > F4 > battery; panel > U8", "16 AWG"), ("6", "K1 contact > R7 > U7 V+", "12 AWG"),
        ("7", "Battery - > star GND (J1 - too)", "12 AWG"), ("8", "Star GND > U7 V-", "12 AWG"),
        ("9", "F3 > U3 VIN, and VSYS IN (+GND)", "18 AWG"), ("10", "U3 VOUT/GND > 5V IN", "18 AWG"),
        ("11", "SW2 terminals > panel switch", "18 AWG"), ("12", "5V OUT > U4 VBUS and GND", "18 AWG"),
        ("13", "RELAY COIL > K1 coil", "22 AWG"), ("14", "16-way signal cable, under 20 cm", "ribbon"),
        ("15", "Driver signals, 8 wires", "24 AWG"), ("16", "U7 A, B > M1", "14 AWG"),
        ("17", "U7 a, b > M2", "16 AWG"), ("18", "Sensors, button", "24 AWG"),
        ("19", "INTERLOCK > S2 hatch > S3 lid", "22 AWG")]
ax.text(282, 234, "Wires", fontsize=11, weight="bold")
for i, r in enumerate(rows[1:]):
    # skip the band used by the motor boxes
    y = 226 - i * 6.6 if i < 7 else 104 - (i - 7) * 6.6
    ax.text(282, y, r[0], fontsize=8.5, weight="bold"); ax.text(290, y, r[1], fontsize=8.5); ax.text(350, y, r[2], fontsize=8.5)
ax.text(-38, -28, "Grey: parts you have.  Blue: new parts inside.  Orange: mounted through the enclosure wall.  Green lines: sensors and antenna.  "
        "Thin GND returns are not drawn; each goes to the star GND point.", fontsize=9)
ax.text(-38, -36, "Keep the 4G board, its antenna cable and the ribbon away from the motor wiring.  Use an outdoor-rated plastic enclosure "
        "(metal blocks the antenna) and leave a drip loop in every cable.", fontsize=9)
ax.text(-38, -44, "Sizes of the relay, driver and fuse holders are estimates. Lay your real parts out before drilling.  "
        "Fit the plate before the switches: they block its way in.", fontsize=9)

fig2 = plt.figure(figsize=(16.5, 11.7))
fig2.suptitle("HAGIS 4G setup  |  First power-up  |  Rev P3", fontsize=14, y=0.97)
steps = """BEFORE POWER
 1.  Battery out, SW1 OFF, SW2 open. Use a meter to confirm no short from VSYS, VMOT and +5 V to GND.
 2.  Check SW1: the common pin is the output. In every position, neither source may connect to GND or to the other source.
 3.  Compare the 16-way cable with the pin list in interface-board/README.md, one wire at a time. The LilyGO end is not a straight plug.
 4.  Compare the driver cable with the names printed on the HC-160A. Do not trust pin order.

LOGIC SUPPLY  (bench supply on J1: 13 V, limit 1 A; motors and 4G board disconnected)
 5.  SW1 to EXT. U3 must give 5.1-5.2 V at 5V IN. Close SW2 and check 5V OUT.
 6.  Hold S2 and S3 closed. K1 must stay open. Join test pads EN and 3V3 on the interface board: K1 clicks and closes.
 7.  With K1 closed, release S2, then S3, one at a time. Each one alone must drop K1 and remove VMOT.

CONTROLLER
 8.  Open SW2, connect the 4G board, flash it over USB. Unplug USB, then close SW2. Never have both connected.
 9.  Scan I2C: expect 0x40 (INA226), 0x29 (feed level), 0x44 (humidity). Compare the INA226 voltage and current with a meter.
10.  Fit the LTE antenna before powering the modem. Send data for 10 minutes. VBUS must stay at 5.0 V or more on a scope.

MOTORS  (nothing attached to the shafts)
11.  Fit the battery, F1 and F4. Run the auger alone, then the impeller alone at low speed. Check direction and the speed reading.
12.  Measure duty at the driver PA and Pa pins with a scope: find the PA duty that gives 1,600 rpm. Pa never above 98 %.
13.  Run a full feed and log the current. Block the auger briefly to record its stall current: that sets the jam threshold.
14.  Pull the 16-way cable during a feed: K1 must open and both motors must stop.
15.  Run ten feeds in a row. R7, the driver and the impeller motor get warm: check them with a thermometer, not by hand.
16.  Measure battery current in deep sleep. Then connect the panel in sun: U8 must charge and stop at 14.2 V."""
fig2.text(0.06, 0.9, steps, fontsize=12.5, va="top", linespacing=1.75)
with PdfPages("hagis-4g-setup.pdf") as pdf:
    pdf.savefig(fig); pdf.savefig(fig2)
