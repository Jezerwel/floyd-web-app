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
fig.suptitle("HAGIS 4G setup  |  Enclosure layout, to scale, inside about 270 x 215 x 90 mm  |  PROPOSED", fontsize=14, y=0.98)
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
box(8, 19, 78, 76, "BT1\n4S 18650 pack\n(existing)", OLD)
box(94, 26, 14, 46, "F1\n20 A", size=8)
box(118, 30, 32, 20, "RS1 shunt\n+ INA226", size=8)
box(118, 62, 32, 12, "star GND", "#cfcfcf", 8)
box(160, 24, 30, 30, "K1\nrelay")
box(202, 19, 60, 53, "U2 motor buck\nSZBK07\n(existing)\nheatsinks live:\n10 mm air gap", OLD, 8)
box(202, 104, 60, 54, "U7 driver\nHC-160A S2\n(existing)\nC1 + D3 on its\npower terminals", OLD, 8)
box(160, 66, 28, 26, "U3 5 V\nbuck", size=8)
box(20, 98, 33, 111, "U4\nLilyGO\n4G board\n\nUSB port\nreachable\n\n18650\nholder\nempty")
box(74, 108, 112, 96, "HAGIS interface board, 112 x 96 mm\n\nleft edge: 16-way cable to U4\nright edge: driver signals\ntop edge: sensors and Button A\nbottom edge: 5 V, SW2, relay")
box(118, 80, 32, 11, "F3  3 A", size=8)
# panel parts
for x, w, t in ((96, 30, "SW1\nBATT-OFF-EXT"), (134, 26, "J1 XT60"), (184, 24, "F2\n15 A"), (222, 24, "vent"), (54, 28, "SW2\n5 V")):
    box(x, -20, w, 16, t, "#fff3e0", 8)
box(-38, 172, 30, 16, "LTE antenna", "#fff3e0", 8)
for y, t in ((140, "M1 impeller"), (118, "M2 auger")):
    box(282, y - 7, 34, 14, t, OLD, 8)
box(282, 152, 54, 24, "cable glands:\nfood level,\npellet beam,\nButton A", "#fff3e0", 8)
# wiring
wire([(86, 60), (94, 60)], RED, 4)
wire([(101, 26), (101, -4)], RED, 4, 1)
wire([(147, -4), (147, 9), (196, 9), (196, -4)], RED, 3)
wire([(190, -4), (190, 5), (124, 5), (124, -4)], RED, 3, 2, 1)
wire([(114, -4), (114, 40), (118, 40)], RED, 4, 3)
wire([(150, 40), (160, 40)], RED, 4, 4)
wire([(190, 40), (202, 40)], RED, 4, 5)
wire([(236, 72), (236, 104)], RED, 4, 6)
wire([(246, 72), (246, 104)], BLK, 4, 6)
wire([(86, 80), (112, 80), (112, 68), (118, 68)], BLK, 4, 7)
wire([(150, 66), (156, 66), (156, 21), (202, 21)], BLK, 4, 8, 2)
wire([(153, 40), (153, 85), (150, 85)], RED, 1.8)
wire([(150, 88), (174, 88), (174, 92), (174, 98), (142, 98), (142, 108)], ORG, 1.8, 9, 3)
wire([(166, 92), (166, 102), (85, 102), (85, 108)], RED, 1.8, 10, 1)
wire([(102, 108), (102, 95), (68, 95), (68, -4)], RED, 1.8, 11, 1)
wire([(119, 108), (119, 105), (60, 105), (60, 104), (53, 104)], RED, 1.8, 12, 2)
wire([(170, 108), (170, 100), (194, 100), (194, 48), (190, 48)], ORG, 1.5, 13, 2)
wire([(74, 165), (53, 165)], BLU, 5, 14)
wire([(186, 150), (202, 150)], BLU, 4, 15)
wire([(262, 140), (282, 140)], RED, 3, 16)
wire([(262, 118), (282, 118)], RED, 2.4, 17)
wire([(150, 204), (150, 209), (194, 209), (194, 168), (282, 168)], GRN, 3, 18, 3)
wire([(110, 204), (110, 212), (62, 212), (62, 58), (62, 92), (134, 92), (134, 50)], GRN, 1.3)
wire([(20, 180), (-8, 180)], GRN, 2)
rows = [("#", "Wire", "Size"), ("1", "Battery + > F1 > SW1", "12 AWG"), ("2", "J1 + > F2 > SW1", "14 AWG"),
        ("3", "SW1 common > shunt", "12 AWG"), ("4", "Shunt > K1 contact, and > F3", "12 / 18"),
        ("5", "K1 contact > U2 IN+", "12 AWG"), ("6", "U2 OUT > U7 V+ and V-", "12 AWG"),
        ("7", "Battery - > star GND (J1 - too)", "12 AWG"), ("8", "Star GND > U2 IN-", "12 AWG"),
        ("9", "F3 > U3 VIN, and VSYS IN (+GND)", "18 AWG"), ("10", "U3 VOUT/GND > 5V IN", "18 AWG"),
        ("11", "SW2 terminals > panel switch", "18 AWG"), ("12", "5V OUT > U4 VBUS and GND", "18 AWG"),
        ("13", "RELAY COIL > K1 coil", "22 AWG"), ("14", "16-way signal cable, under 20 cm", "ribbon"),
        ("15", "Driver signals, 8 wires", "24 AWG"), ("16", "U7 A, B > M1", "14 AWG"),
        ("17", "U7 a, b > M2", "16 AWG"), ("18", "Sensors, button", "24 AWG")]
ax.text(282, 234, "Wires", fontsize=11, weight="bold")
for i, r in enumerate(rows[1:]):
    # skip the band used by the motor boxes
    y = 226 - i * 6.6 if i < 7 else 104 - (i - 7) * 6.6
    ax.text(282, y, r[0], fontsize=8.5, weight="bold"); ax.text(290, y, r[1], fontsize=8.5); ax.text(350, y, r[2], fontsize=8.5)
ax.text(-38, -28, "Grey: parts you have.  Blue: new parts inside.  Orange: mounted through the enclosure wall.  Green lines: sensors and antenna.  "
        "Thin GND returns are not drawn; each goes to the star GND point.", fontsize=9)
ax.text(-38, -36, "Keep the 4G board, its antenna cable and the ribbon away from the motor wiring.  Use an outdoor-rated plastic enclosure "
        "(metal blocks the antenna) and leave a drip loop in every cable.", fontsize=9)
ax.text(-38, -44, "Sizes of the relay, driver, fuse holders and battery holder are estimates. Lay your real parts out before drilling.  "
        "Fit the plate before the switches: they block its way in.", fontsize=9)

fig2 = plt.figure(figsize=(16.5, 11.7))
fig2.suptitle("HAGIS 4G setup  |  First power-up", fontsize=14, y=0.97)
steps = """BEFORE POWER
 1.  Battery out, SW1 OFF, SW2 open. Use a meter to confirm no short from VSYS, +12 V and +5 V to GND.
 2.  Check SW1: the common pin is the output. In every position, neither source may connect to GND or to the other source.
 3.  Compare the 16-way cable with the pin list in interface-board/README.md, one wire at a time. The LilyGO end is not a straight plug.
 4.  Compare the driver cable with the names printed on the HC-160A. Do not trust pin order.

LOGIC SUPPLY  (bench supply on J1: 15 V, limit 1 A; motors and 4G board disconnected)
 5.  SW1 to EXT. U3 must give 5.0-5.2 V at 5V IN. Close SW2 and check 5V OUT.
 6.  K1 must stay open. Touch RELAY_EN (cable pin 15) to +3.3 V: K1 clicks and closes. Release it: K1 opens.
 7.  With K1 closed, set U2 to 12.0 V. Its 15 A limit has to be set later, with a supply and load that can carry 15 A.

CONTROLLER
 8.  Open SW2, connect the 4G board, flash it over USB. Unplug USB, then close SW2. Never have both connected.
 9.  Scan I2C: expect 0x40 (INA226) and 0x29 (food level sensor). Compare the INA226 voltage and current with a meter.
10.  Fit the LTE antenna before powering the modem. Send data for 10 minutes. The 5 V rail must not dip below 4.75 V or reset the board.

MOTORS  (nothing attached to the shafts)
11.  Fit F1 and the battery. Run the auger alone, then the impeller alone at low speed. Check direction.
12.  Measure duty at the driver PA and Pa pins with a scope: PA at most 75 %, Pa never above 98 %.
13.  Run a full feed and log the current. Block the auger briefly to record its stall current: that sets the jam threshold.
14.  Pull the 16-way cable during a feed: K1 must open and both motors must stop.
15.  Run ten feeds in a row. Nothing should be too hot to touch. Do not touch the U2 heatsinks: they are live.
16.  Measure battery current in deep sleep. This tells you the real standby time."""
fig2.text(0.06, 0.9, steps, fontsize=12.5, va="top", linespacing=1.75)
with PdfPages("hagis-4g-setup.pdf") as pdf:
    pdf.savefig(fig); pdf.savefig(fig2)
