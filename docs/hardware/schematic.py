"""Draws the proposed HAGIS 4G schematic. Run: pip install schemdraw matplotlib && python schematic.py"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import schemdraw
import schemdraw.elements as elm

schemdraw.config(fontsize=10, lw=1.3, font="DejaVu Sans")
NEW, OLD = "#0b5cad", "black"   # blue = new or changed part, black = already on the feeder


def wire(d, *pts, color=OLD, lw=1.3):
    for a, b in zip(pts, pts[1:]):
        d += elm.Line().at(a).to(b).color(color).linewidth(lw)


def dot(d, p):
    d += elm.Dot().at(p)


def gnd(d, p):
    d += elm.Ground().at(p)


def text(d, p, s, size=9, color=OLD, ha="left", va="center"):
    d += elm.Label().at(p).theta(0).label(s, loc="center", ofst=(0, 0), fontsize=size, color=color, halign=ha, valign=va)


def net(d, p, name, side="right", color=OLD):
    """Net label: same name = same wire, on every sheet."""
    d += elm.Dot(open=True).at(p).color(color)
    dx = 0.2 if side == "right" else -0.2
    text(d, (p[0] + dx, p[1]), name, 9, color, "left" if side == "right" else "right")


def block(d, x, y, w, h, title, left=(), right=(), color=OLD, sub=""):
    """Box with its lower-left corner at x,y. Returns pin name -> outer pin position."""
    d += elm.Rect(corner1=(0, 0), corner2=(w, h)).at((x, y)).theta(0).color(color)
    text(d, (x + w / 2, y + h + (0.62 if sub else 0.3)), title, 10.5, color, "center")
    if sub:
        text(d, (x + w / 2, y + h + 0.25), sub, 8, color, "center")
    pins = {}
    for names, px, out, ha in ((left, x, -0.6, "left"), (right, x + w, 0.6, "right")):
        for i, name in enumerate(names):
            if not name:
                continue
            py = y + h - (i + 0.5) * h / len(names)
            wire(d, (px, py), (px + out, py), color=color)
            text(d, (px - out * 0.25, py), name, 8.5, color, ha)
            pins[name] = (px + out, py)
    return pins


def sheet(title, draw):
    fig, ax = plt.subplots(figsize=(16.5, 11.7))
    ax.set_aspect("equal")
    ax.axis("off")
    d = schemdraw.Drawing(canvas=ax, show=False)
    draw(d)
    d.draw(show=False)
    ax.set_xlim(-1, 32)
    ax.set_ylim(-1.2, 21.2)
    fig.subplots_adjust(0.01, 0.01, 0.99, 0.95)
    fig.suptitle(title, fontsize=15, y=0.98)
    return fig


# ------------------------------------------------------------------ 1. power
def power(d):
    P = 2.6  # heavy wire
    text(d, (0, 20.2), "Thick lines: 12 AWG.   Blue: new or changed.   Black: already on the feeder.   "
         "Same net name = same wire on every sheet.", 9.5)
    # sources
    d += elm.Battery().at((1.5, 14.2)).to((1.5, 17)).reverse()
    text(d, (0.9, 15.6), "BT1\n4S LiFePO4\n12.8 V, 20 Ah\n10-14.6 V", 8.5, NEW, "right")
    gnd(d, (1.5, 14.2))
    wire(d, (1.5, 17), (2.5, 17), lw=P)
    d += elm.Fuse().at((2.5, 17)).to((5, 17)).color(NEW).label("F1  20 A slow", fontsize=9)
    wire(d, (5, 17), (6.6, 17), lw=P)
    j = block(d, -0.4, 9.7, 2.6, 1.8, "J1 external supply", right=("+", "-"), color=NEW, sub="XT60, 12-14.6 V DC, 10 A")
    gnd(d, j["-"])
    wire(d, j["+"], (3.0, j["+"][1]), color=NEW, lw=P)
    d += elm.Fuse().at((3.0, j["+"][1])).to((5.2, j["+"][1])).color(NEW).label("F2  15 A", fontsize=9)
    wire(d, (5.2, j["+"][1]), (6.0, j["+"][1]), (6.0, 15), (6.6, 15), color=NEW, lw=P)
    # solar charger, straight to the battery
    dot(d, (1.5, 17)); wire(d, (1.5, 17), (1.5, 18), color=NEW); net(d, (1.5, 18), "BAT+", "right", NEW)
    sc = block(d, 3.0, 5.2, 3.4, 2.0, "U8  solar charger, 14.2 V LiFePO4", left=("PV+", "PV-"), right=("BAT+", "BAT-"), color=NEW,
               sub="e.g. Genasun GV-5-Li-14.2V; F4 5 A in BAT+")
    net(d, sc["PV+"], "PANEL+", "left", NEW); net(d, sc["PV-"], "PANEL-", "left", NEW)
    net(d, sc["BAT+"], "BAT+", "right", NEW); gnd(d, sc["BAT-"])
    # source switch
    for p in ((6.6, 17), (6.6, 15), (8.2, 16)):
        d += elm.Dot(open=True).at(p)
    wire(d, (8.2, 16), (6.8, 16.85), color=NEW, lw=2)
    text(d, (7.3, 18.1), "SW1  BATT - OFF - EXT", color=NEW, ha="center")
    text(d, (7.3, 17.65), "SPDT, 20 A+ DC rated, common = output", 8, NEW, "center")
    # shunt
    wire(d, (8.2, 16), (9.5, 16), lw=P)
    d += elm.Resistor().at((9.5, 16)).to((12, 16)).color(NEW).label("RS1  2 mΩ, 3 W", fontsize=9)
    wire(d, (12, 16), (18, 16), lw=P)
    dot(d, (9.5, 16)); dot(d, (12, 16))
    u = block(d, 9.1, 9.2, 3.3, 3.4, "", left=("VS", "GND"), right=("SDA", "SCL", "ALERT"), color=NEW)
    text(d, (10.75, 8.85), "U1  INA226 (0x40)", 10, NEW, "center")
    text(d, (10.75, 8.45), "remove the module's own shunt", 8, NEW, "center")
    wire(d, (9.5, 16), (9.5, 12.6), color=NEW); wire(d, (12, 16), (12, 12.6), color=NEW)
    text(d, (9.6, 12.95), "IN+", 8.5, NEW); text(d, (11.9, 12.95), "IN-, VBUS", 8.5, NEW, "right")
    net(d, u["VS"], "+3V3", "left", NEW); gnd(d, u["GND"])
    for n in ("SDA", "SCL", "ALERT"):
        net(d, u[n], "n/c" if n == "ALERT" else n, "right", NEW)
    # VSYS node
    text(d, (14.9, 16.4), "VSYS", 10)
    dot(d, (13.6, 16)); wire(d, (13.6, 16), (13.6, 15.3), color=NEW)
    d += elm.Zener().at((13.6, 13.9)).to((13.6, 15.3)).color(NEW)
    text(d, (12.95, 14.6), "D2\nSMBJ18A", 8, NEW, "right"); gnd(d, (13.6, 13.9))
    # relay contact
    for p in ((18, 16), (19.6, 16)):
        d += elm.Dot(open=True).at(p).color(NEW)
    wire(d, (18, 16), (19.45, 16.7), color=NEW, lw=2)
    text(d, (18.8, 17.5), "K1 contact, NO", color=NEW, ha="center")
    text(d, (18.8, 17.1), "closed only while feeding", 8, NEW, "center")
    d += elm.Line().at((18.8, 16.3)).to((18.8, 13.3)).color(NEW).linestyle("--").linewidth(0.8)
    wire(d, (19.6, 16), (21.4, 16), lw=P)
    d += elm.Resistor().at((21.4, 16)).to((23.9, 16)).color(NEW).label("R7  0.1 Ω, 10 W", fontsize=9)
    text(d, (22.65, 15.4), "limits the surge into C1,\nso K1 does not weld", 8, NEW, "center")
    wire(d, (23.9, 16), (29.6, 16), lw=P); net(d, (29.6, 16), "VMOT")
    # motor bus clamp + bulk
    dot(d, (26.6, 16)); d += elm.Capacitor(polar=True).at((26.6, 16)).to((26.6, 13.6)).color(NEW)
    text(d, (27.0, 14.2), "C1 470 µF\n35 V low ESR", 8, NEW); gnd(d, (26.6, 13.6))
    dot(d, (29.0, 16)); wire(d, (29.0, 16), (29.0, 15.4), color=NEW)
    d += elm.Zener().at((29.0, 13.6)).to((29.0, 15.4)).color(NEW)
    text(d, (29.4, 14.45), "D3\n1.5KE18A", 8, NEW); gnd(d, (29.0, 13.6))
    # relay coil
    net(d, (16.4, 15.4), "VSYS_F", "right", NEW)
    for y1, n in ((15.4, "S2 hatch"), (14.4, "S3 lid")):   # closed only when shut
        wire(d, (16.4, y1), (16.4, y1 - 0.2), color=NEW); wire(d, (16.4, y1 - 0.8), (16.65, y1 - 0.2), color=NEW, lw=2)
        wire(d, (16.4, y1 - 0.8), (16.4, y1 - 1), color=NEW); text(d, (16.05, y1 - 0.5), n, 8.5, NEW, "right")
    d += elm.Inductor2().at((16.4, 13.4)).to((16.4, 11.4)).color(NEW)
    d += elm.Line().at((16.7, 12.4)).to((18.8, 13.3)).color(NEW).linestyle("--").linewidth(0.8)
    text(d, (15.9, 12.4), "K1 coil\n12 V, 30 A+\nautomotive", 8, NEW, "right")
    wire(d, (16.4, 13.4), (18.1, 13.4), (18.1, 13.0), color=NEW)
    d += elm.Diode().at((18.1, 11.4)).to((18.1, 13.0)).color(NEW)
    text(d, (18.5, 12.1), "D1  1N4007", 8.5, NEW)
    wire(d, (18.1, 11.4), (16.4, 11.4), color=NEW); dot(d, (16.4, 13.4)); dot(d, (16.4, 11.4))
    # Q1 drawn by hand: drain up, source down, gate to the right
    wire(d, (16.4, 11.4), (16.4, 10.4), (17.0, 10.4), color=NEW)
    wire(d, (17.0, 9.4), (17.0, 10.6), color=NEW, lw=2.2)
    wire(d, (17.2, 9.6), (17.2, 10.4), color=NEW, lw=2.2)
    d += elm.Line(arrow="->").at((16.4, 9.6)).to((17.0, 9.6)).color(NEW)
    wire(d, (16.4, 9.6), (16.4, 8.9), color=NEW); gnd(d, (16.4, 8.9))
    for p, n in (((16.2, 10.6), "D"), ((16.2, 9.4), "S"), ((17.45, 10.25), "G")):
        text(d, p, n, 8, NEW, "center")
    text(d, (15.9, 10.0), "Q1\nIRLZ44N", 8, NEW, "right")
    gx, g = 18.2, (17.2, 10.0)
    wire(d, g, (gx, g[1]), color=NEW)
    dot(d, (gx, g[1]))
    d += elm.Resistor().at((gx, g[1])).to((gx, g[1] - 2)).color(NEW)
    text(d, (gx + 0.35, g[1] - 1), "R3 10 k", 8.5, NEW); gnd(d, (gx, g[1] - 2))
    d += elm.Resistor().at((gx, g[1])).to((gx + 2.2, g[1])).color(NEW).label("R2 100 Ω", fontsize=8.5)
    net(d, (gx + 2.2, g[1]), "MOTOR_PWR_EN", "right", NEW)
    # 5 V branch
    wire(d, (14.3, 16), (14.3, 5.2), (14.9, 5.2), color=NEW); dot(d, (14.3, 16))
    d += elm.Fuse().at((14.9, 5.2)).to((17.4, 5.2)).color(NEW).label("F3  3 A", fontsize=9)
    dot(d, (17.4, 5.2)); wire(d, (17.4, 5.2), (17.4, 6.2), color=NEW)
    net(d, (17.4, 6.2), "VSYS_F (relay coil)", "left", NEW)
    b5 = block(d, 18, 3.4, 3.4, 2.4, "U3  5 V buck, 3 A or more", left=("VIN", "GND"), right=("VOUT", "GND "),
               color=NEW, sub="5.0-5.2 V at the 4G board")
    wire(d, (17.4, 5.2), b5["VIN"], color=NEW); gnd(d, b5["GND"]); gnd(d, b5["GND "])
    y5 = b5["VOUT"][1]
    wire(d, b5["VOUT"], (25, y5), color=NEW); dot(d, (23, y5))
    d += elm.Capacitor(polar=True).at((23, y5)).to((23, y5 - 1.9)).color(NEW)
    text(d, (23.4, y5 - 1.15), "C2 1000 µF 10 V", 8.5, NEW); gnd(d, (23, y5 - 1.9))
    for p in ((25, y5), (26.5, y5)):
        d += elm.Dot(open=True).at(p).color(NEW)
    wire(d, (25, y5), (26.4, y5 + 0.6), color=NEW, lw=2)
    text(d, (25.75, y5 + 1.45), "SW2  3 A or more", color=NEW, ha="center")
    text(d, (25.75, y5 + 1.05), "OPEN before plugging in USB", 8, NEW, "center")
    wire(d, (26.5, y5), (28.2, y5), color=NEW); net(d, (28.2, y5), "+5V_SYS", "right", NEW)
    text(d, (0, 3.9), "Grounding\n"
         "All GND symbols meet at one star point: battery negative.\n"
         "Run motor/driver, 5 V buck and signal returns as separate wires.\n"
         "Take the INA226 IN+/IN- wires straight from the shunt's own pads.", 9, va="top")
    text(d, (0, 1.6), "Setup\n"
         "The old 12 V motor converter (U2) is gone: the driver takes 9-30 V, so it runs from the battery.\n"
         "Firmware sets duty = wanted volts / battery volts. Use a pack with its own protection board and a cold-charge cut-off.\n"
         "S2 and S3 open when the hatch or lid opens: K1 drops out and the motors lose power, whatever the software does.", 9, va="top")


# ------------------------------------------------------------------ 2. controller
def controller(d):
    left = ("VBUS (5 V)", "GND", "3V3", "GPIO8", "GPIO2", "GPIO1", "GPIO39", "GPIO42", "")
    right = ("GPIO15", "GPIO16", "GPIO7", "GPIO6", "GPIO40", "GPIO41", "GPIO38", "", "")
    p = block(d, 12, 6.2, 6.5, 11.5, "U4  LilyGO T-SIM7670G S3", left, right, NEW,
              "ESP32-S3 + 4G Cat-1, 16 MB flash (replaces SuperMini)")
    text(d, (15.25, 7.2), "18650 holder empty: bench-test\n4G stability this way first", 8, NEW, "center")
    # power in
    y = p["VBUS (5 V)"][1]
    wire(d, p["VBUS (5 V)"], (9.4, y), color=NEW); net(d, (9.4, y), "+5V_SYS", "left", NEW)
    gnd(d, p["GND"])
    y = p["3V3"][1]
    wire(d, p["3V3"], (9.4, y), color=NEW); net(d, (9.4, y), "+3V3", "left", NEW)
    # button
    y = p["GPIO8"][1]
    wire(d, p["GPIO8"], (4.2, y))
    d += elm.Button().at((4.2, y)).to((2.2, y)); wire(d, (2.2, y), (1.6, y)); gnd(d, (1.6, y))
    text(d, (3.2, y + 0.85), "S1  Button A", ha="center")
    dot(d, (7.2, y)); d += elm.Capacitor().at((7.2, y)).to((7.2, y - 1.5)).color(NEW)
    text(d, (6.75, y - 0.75), "C3 100 nF", 8.5, NEW, "right"); gnd(d, (7.2, y - 1.5))
    # I2C + others as nets
    for pin, name in (("GPIO2", "SDA"), ("GPIO1", "SCL"), ("GPIO39", "WATER_1W"), ("GPIO42", "BEAM_OUT")):
        net(d, p[pin], name, "left", NEW)
    for pin, name in (("GPIO15", "ESP_IMP_FWD"), ("GPIO16", "TACH"), ("GPIO7", "ESP_IMP_PWM"),
                      ("GPIO6", "ESP_AUG_FWD"), ("GPIO40", "ESP_AUG_REV"), ("GPIO41", "ESP_AUG_PWM"),
                      ("GPIO38", "MOTOR_PWR_EN")):
        net(d, p[pin], name, "right", NEW)
    # antenna + SIM
    wire(d, (17, 6.2), (17, 5.2), (19, 5.2), color=NEW)
    d += elm.Antenna().at((19, 5.2)).color(NEW)
    text(d, (15.6, 4.5), "LTE antenna, outside the steel bay\nNano SIM with a data plan", 9, NEW)
    # I2C pull-ups
    text(d, (24.2, 19.3), "I²C pull-ups", 10, NEW)
    text(d, (24.2, 18.85), "skip if the sensor modules already have them", 8, NEW)
    for x, r, n in ((24.6, "R4 4.7 k", "SDA"), (27.4, "R5 4.7 k", "SCL")):
        net(d, (x, 18.2), "+3V3", "right", NEW)
        d += elm.Resistor().at((x, 18.2)).to((x, 16.2)).color(NEW)
        text(d, (x + 0.35, 17.2), r, 8.5, NEW); net(d, (x, 16.2), n, "right", NEW)
    # ToF
    t = block(d, 25.6, 10.6, 3.6, 3.6, "U5  lid sensors", ("VIN", "GND", "SDA", "SCL"), color=NEW,
              sub="VL53L1X level (0x29), SHT31 humidity (0x44)")
    net(d, t["VIN"], "+3V3", "left", NEW); gnd_x = t["GND"]
    net(d, gnd_x, "GND", "left", NEW)
    net(d, t["SDA"], "SDA", "left", NEW); net(d, t["SCL"], "SCL", "left", NEW)
    h = block(d, 25.6, 0.0, 3.6, 2.0, "U9  Hall sensor: impeller speed", ("+5V", "GND", "OUT"), color=NEW, sub="open drain; R8 10 k from OUT to +3V3")
    net(d, h["+5V"], "DRV_5V", "left", NEW); net(d, h["GND"], "GND", "left", NEW); net(d, h["OUT"], "TACH", "left", NEW)
    w = block(d, 0.3, 16.4, 3.6, 2.4, "U10  water temperature", (), ("3V3", "GND", "DATA"), color=NEW, sub="DS18B20, second one on BT1; R9 4.7 k to +3V3")
    net(d, w["3V3"], "+3V3", "right", NEW); net(d, w["GND"], "GND", "right", NEW); net(d, w["DATA"], "WATER_1W", "right", NEW)
    o = block(d, 0.3, 7.6, 3.6, 2.6, "U11  dissolved oxygen (option)", (), ("3V3", "GND", "SDA", "SCL"), color=NEW, sub="EZO-DO on an isolated carrier, 0x61")
    for q, n in (("3V3", "+3V3"), ("GND", "GND"), ("SDA", "SDA"), ("SCL", "SCL")): net(d, o[q], n, "right", NEW)
    # beam
    b = block(d, 25.6, 5.2, 3.6, 2.6, "U6  IR break-beam (optional)", ("+5V", "GND", "OUT"), color=NEW,
              sub="open-collector output, at the pellet outlet")
    net(d, b["+5V"], "DRV_5V", "left", NEW); net(d, b["GND"], "GND", "left", NEW)
    yo = b["OUT"][1]
    wire(d, b["OUT"], (23.4, yo), color=NEW); net(d, (23.4, yo), "BEAM_OUT", "left", NEW)
    dot(d, (24.4, yo)); d += elm.Resistor().at((24.4, yo)).to((24.4, yo - 2)).color(NEW)
    text(d, (24.8, yo - 1), "R6 10 k", 8.5, NEW); net(d, (24.4, yo - 2), "+3V3", "right", NEW)
    # table
    rows = [("Signal", "SuperMini now", "LilyGO"), ("Impeller A / PA", "2 / 1", "15 / 7"),
            ("Auger a / b / Pa", "6 / 5 / 7", "6 / 40 / 41"), ("Button A", "8", "8"),
            ("I²C SDA / SCL", "-", "2 / 1"), ("Motor power relay", "-", "38"),
            ("Impeller speed (tach)", "-", "16"), ("Water temp / beam", "-", "39 / 42")]
    text(d, (0, 5.6), "GPIO map", 10.5)
    for i, r in enumerate(rows):
        for x, s in zip((0, 4.6, 7.8), r):
            text(d, (x, 5.0 - i * 0.48), s, 9)
    text(d, (0, 0.9), "Do not use GPIO 3, 4, 5, 9-14, 17, 18, 21, 47: the board's modem, SD card and voltage dividers use them (LilyGO GitHub pin map).\n"
         "Order the board named T-SIM7670G S3, not the \"S3 Standard\": the Standard uses GPIO 2-8 and 42 for other things, so this map fails on it.\n"
         "INA226 ALERT is not connected: firmware polls the INA226 over I²C.", 9, va="top")


# ------------------------------------------------------------------ 3. motors
def motors(d):
    chans = [("ESP_IMP_FWD", "A"), ("ESP_IMP_REV", "B"), ("ESP_IMP_PWM", "PA"),
             ("ESP_AUG_FWD", "a"), ("ESP_AUG_REV", "b"), ("ESP_AUG_PWM", "Pa")]
    drv = block(d, 17.5, 3.2, 4.6, 15.6, "U7  HC-160A S2 driver", [c[1] for c in chans],
                ("V+", "V-", "OUT A", "OUT B", "OUT a", "OUT b"), sub="control header (left), power terminals (right)")
    for i, (src, pin) in enumerate(chans):
        y = drv[pin][1]
        if pin == "B":   # impeller never reverses, so B is tied off
            wire(d, (13.4, y), drv[pin], color=NEW); d += elm.Resistor().at((13.4, y)).to((13.4, y - 1.6)).color(NEW)
            text(d, (13.8, y - 0.8), "R22 470 Ω", 8.5, NEW); gnd(d, (13.4, y - 1.6))
            text(d, (3.2, y - 0.3), "B is held low: the impeller only turns one way.\nIts old GPIO now reads the impeller speed.", 9, NEW)
            continue
        net(d, (3.2, y), src, "left")
        d += elm.Resistor().at((3.2, y)).to((5.6, y)).label(f"R{11+i} 220 Ω", fontsize=8.5)
        # PC817
        x0, x1 = 6.2, 9.0
        d += elm.Rect(corner1=(0, 0), corner2=(x1 - x0, 1.9)).at((x0, y - 1.35)).theta(0)
        text(d, ((x0 + x1) / 2, y + 0.8), f"OK{i+1} PC817C", 8.5, ha="center")
        wire(d, (5.6, y), (6.9, y)); d += elm.LED().at((6.9, y)).to((6.9, y - 1.1))
        wire(d, (6.9, y - 1.1), (5.7, y - 1.1)); gnd(d, (5.7, y - 1.1))
        wire(d, (8.0, y - 0.85), (8.0, y + 0.05), lw=2.4)
        wire(d, (8.0, y - 0.25), (8.5, y + 0.3), (9.8, y + 0.3)); net(d, (9.8, y + 0.3), "DRV_5V")
        d += elm.Line(arrow="->").at((8.0, y - 0.55)).to((8.5, y - 1.0))
        wire(d, (8.5, y - 1.0), (9.0, y - 1.0), (11.9, y - 1.0), (11.9, y), drv[pin])
        dot(d, (13.4, y)); d += elm.Resistor().at((13.4, y)).to((13.4, y - 1.6)).color(NEW)
        text(d, (13.8, y - 0.8), f"R{21+i} 470 Ω", 8.5, NEW); gnd(d, (13.4, y - 1.6))
    # header power
    wire(d, (18.6, 3.2), (18.6, 2.3)); net(d, (18.6, 2.3), "DRV_5V  (header + pin, output)")
    text(d, (18.75, 3.45), "+", 9)
    wire(d, (17.9, 3.2), (17.9, 1.5)); gnd(d, (17.9, 1.5)); text(d, (17.6, 3.45), "- / G", 8.5)
    # supply
    yv, yg = drv["V+"][1], drv["V-"][1]
    wire(d, drv["V+"], (25.4, yv), lw=2.6); net(d, (25.4, yv), "VMOT")
    text(d, (25.6, yv - 0.55), "C1 and D3 (sheet 1) sit right at these terminals", 8)
    wire(d, drv["V-"], (23.4, yg), lw=2.6); gnd(d, (23.4, yg))

    def motor(a, b, name, notes):
        nonlocal d
        ya, yb = drv[a][1], drv[b][1]
        xm, xc = 28.6, 25.2
        wire(d, drv[a], (xm, ya), lw=2.2); wire(d, drv[b], (xm, yb), lw=2.2)
        mid = (ya + yb) / 2
        d += elm.Motor().at((xm, ya)).to((xm, yb))
        text(d, (29.35, mid), name, 9)
        dot(d, (24.0, ya)); dot(d, (24.0, yb))
        d += elm.Capacitor().at((24.0, ya)).to((24.0, yb)).color(NEW)
        text(d, (23.5, mid), notes[0], 8, NEW, "right")
        for y1 in (ya, yb):
            dot(d, (26, y1)); d += elm.Capacitor().at((26, y1)).to((26, mid)).color(NEW)
        dot(d, (26, mid)); wire(d, (26, mid), (27.0, mid), color=NEW)
        d += elm.GroundChassis().at((27.0, mid)).color(NEW)
        text(d, (25.5, mid + 0.62), notes[1], 8, NEW, "right"); text(d, (25.5, mid - 0.62), notes[2], 8, NEW, "right")

    motor("OUT A", "OUT B", "M1\nImpeller\nRS-775", ("C4", "C5", "C6"))
    motor("OUT a", "OUT b", "M2\nAuger\n12 V\n27 rpm", ("C7", "C8", "C9"))
    text(d, (24.2, 2.7), "C4-C9: 100 nF, 100 V, X7R or film, NOT polarised,\nsoldered at the motor. The chassis symbol is the\n"
         "motor's metal case only. Do not join it to GND.", 9, NEW, va="top")
    text(d, (0, 0.55), "R11, R13-R16 stay as built. Use grade C optocouplers (PC817C, EL817C): lower grades may not pull R21-R26 high enough.\n"
         "Logic is unchanged (ESP32 HIGH = driver HIGH, OPTO_INVERTED = false).\n"
         "R21-R26 change from 220 Ω to 470 Ω. Re-measure PWM duty at the driver afterwards.\n"
         "The driver shuts off below 9 V and above 98 % duty, so stop feeding before the battery gets that low.", 9, va="top")


if __name__ == "__main__":
    sheets = (("HAGIS 4G  |  Sheet 1 of 3: Power  |  Rev P3, PROPOSED, not yet built", power),
              ("HAGIS 4G  |  Sheet 2 of 3: Controller, 4G and sensors  |  Rev P3, PROPOSED, not yet built", controller),
              ("HAGIS 4G  |  Sheet 3 of 3: Motor drive  |  Rev P3, PROPOSED, not yet built", motors))
    with PdfPages("hagis-4g-schematic.pdf") as pdf:
        for title, fn in sheets:
            fig = sheet(title, fn)
            pdf.savefig(fig)
            plt.close(fig)
