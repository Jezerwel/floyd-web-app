"""Draws the HAGIS engineering pack. Run: pip install matplotlib pillow pymupdf ezdxf && python3 build_pack.py
Views in img/ come from the 3D model. The schematic and setup sheets are inserted from ../ unchanged, with pack numbers added."""
import csv, math, os
from functools import lru_cache
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pymupdf
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Arc, Circle, Ellipse, FancyBboxPatch, Rectangle, Wedge
from matplotlib.textpath import TextPath
from PIL import Image
import calc
from flat_patterns import PARTS, C as CONE

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/hagis-engineering-pack.pdf"
INK, SOFT, LINE, FILL, NEW, WARN = "#191919", "#666666", "#9aa0a6", "#f3f4f6", "#1d5fa8", "#b23b00"
S1, S2, S3 = "#2F6DB5", "#D9622B", "#14917F"      # checked for colour-blind separation and contrast on white
POWER, WATER, FEED = "#D9622B", "#DDEFF3", "#8a5a2c"   # one meaning each, on every sheet
ZONE = {"power": "#FCEFE8", "control": "#EAF2FA", "water": "#E6F3F1", "plain": "#F6F7F8"}
plt.rcParams.update({"font.family": "Inter", "pdf.fonttype": 3, "text.color": INK, "axes.edgecolor": LINE, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT})
W, H, REV, DATE = 420, 297.8, "P3", "2026-12-22"
SHEETS = ["Cover and design basis", "The feeder in one figure", "System block diagram", "General arrangement", "Section: how feed moves and how rain stays out", "Equipment bay and electronics box",
          "Parts list and assembly order", "Fabrication: cut list and flat patterns", "Power distribution",
          "Schematic 1 of 3: power", "Schematic 2 of 3: controller, 4G and sensors", "Schematic 3 of 3: motor drive", "Electronics layout and wiring table", "First power-up",
          "Interface board and pin list", "Interface board: schematic and checks", "Control sequence and timing", "Data flow and cloud", "Calculations", "Performance limits", "Risk review", "Test, commissioning and maintenance", "Research, and what it changed"]
# sheet: (file, page, part of the page to show as left, top, right, bottom fractions)
INSERT = {10: ("hagis-4g-schematic.pdf", 0, (0, .05, 1, 1)), 11: ("hagis-4g-schematic.pdf", 1, (0, .05, 1, 1)), 12: ("hagis-4g-schematic.pdf", 2, (0, .05, 1, 1)),
          13: ("hagis-4g-setup.pdf", 0, (0, .05, 1, 1)), 14: ("hagis-4g-setup.pdf", 1, (0, .06, 1, 1)), 16: ("interface-board/hagis-interface-schematic.pdf", 0, (.02, .03, .98, .97))}
GROUP = {**dict.fromkeys((1, 2, 3), "Overview"), **dict.fromkeys((4, 5, 6, 7, 8), "Mechanical"), **dict.fromkeys(range(9, 17), "Electrical"), 17: "Control", 18: "Control", **dict.fromkeys(range(19, 24), "Evidence")}


@lru_cache(None)
def width(s, size, bold):
    if not s.strip(): return len(s) * size * 0.1
    return TextPath((0, 0), s, size=size, prop=FontProperties(family="Inter", weight="bold" if bold else "normal")).get_extents().x1 * 0.3528


def wrap(s, w, size, bold=False):
    out = []
    for para in str(s).split("\n"):
        cur = ""
        for word in para.split(" "):
            t = f"{cur} {word}" if cur else word
            if cur and width(t, size, bold) > w: out.append(cur); cur = word
            else: cur = t
        out.append(cur)
    return out


CHIP = {"High": "#F6CDBB", "Medium": "#FBE9C6"}


class Sheet:
    def __init__(self, n):
        self.fig = plt.figure(figsize=(16.5, 11.7))
        self.ax = a = self.fig.add_axes([0, 0, 1, 1]); a.set_xlim(0, W); a.set_ylim(0, H); a.axis("off")
        a.add_patch(Rectangle((8, 8), W - 16, H - 16, fill=False, ec=INK, lw=1.2))
        a.plot([8, W - 8], [20, 20], color=INK, lw=1)
        self.t(12, 14, "HAGIS pond feeder", 10, bold=True, va="center"); self.t(60, 14, SHEETS[n - 1], 10, va="center")
        self.t(W - 12, 14, f"PROPOSED, not built  |  Rev {REV}  |  {DATE}  |  Sheet {n} of {len(SHEETS)}", 9, SOFT, ha="right", va="center")
        self.t(14, 283, SHEETS[n - 1], 17, bold=True); self.t(W - 14, 283.5, GROUP[n], 10, SOFT, ha="right")

    def zone(self, x, y, w, h, kind, label=""):
        """Tinted area that groups the boxes drawn on it"""
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=2.5", fc=ZONE[kind], ec="none", zorder=0))
        if label: self.t(x + 3, y + h - 5, label, 9, SOFT, bold=True)

    def panel(self, x, y, letter, title): self.t(x, y, letter, 13, bold=True); self.t(x + 6, y, title, 10.5, bold=True)

    def axes(self, x, y, w, h):
        """Plain chart axes, placed in sheet mm"""
        a = self.fig.add_axes([x / W, y / H, w / W, h / H]); a.grid(axis="y", color="#e6e8ea", lw=.7); a.set_axisbelow(True); a.tick_params(length=0, labelsize=8.5)
        for k in ("top", "right", "left"): a.spines[k].set_visible(False)
        return a

    def t(self, x, y, s, size=9, color=INK, bold=False, ha="left", va="baseline", rot=0, bg=False):
        self.ax.text(x, y, s, fontsize=size, color=color, weight="bold" if bold else "normal", ha=ha, va=va, rotation=rot, zorder=9,
                     bbox=dict(fc="white", ec="none", pad=1.2) if bg else None)

    def para(self, x, y, s, w, size=9, color=INK, bold=False, gap=1.45):
        for ln in wrap(s, w, size, bold):
            self.t(x, y, ln, size, color, bold); y -= size * 0.3528 * gap
        return y

    def bullets(self, x, y, items, w, size=9, numbered=False, space=1.6):
        for i, s in enumerate(items, 1):
            self.t(x, y, f"{i}." if numbered else "\u2022", size, SOFT)
            y = self.para(x + (6 if numbered else 4), y, s, w - 6, size) - space
        return y

    def head(self, x, y, s, size=11): self.t(x, y, s, size, bold=True)

    def table(self, x, y, cols, rows, widths, size=8.3, pad=1.5):
        lh = size * 0.3528 * 1.35
        for r, row in enumerate([cols] + rows):
            cells = [wrap(c, w - 2 * pad, size, r == 0) for c, w in zip(row, widths)]
            h = max(map(len, cells)) * lh + 2 * pad
            if r == 0: self.ax.add_patch(Rectangle((x, y - h), sum(widths), h, fc="#e4e7eb", ec="none"))
            cx = x
            for lines, w in zip(cells, widths):
                chip = CHIP.get(lines[0]) if r and cols[0] == "What could go wrong" else None
                if chip: self.ax.add_patch(FancyBboxPatch((cx + pad - .8, y - pad - lh * 1.05), 17, lh * 1.05, boxstyle="round,pad=0,rounding_size=1.2", fc=chip, ec="none", zorder=1))
                for k, ln in enumerate(lines): self.t(cx + pad, y - pad - lh * (k + 0.75), ln, size, bold=r == 0 or bool(chip))
                cx += w
            y -= h
            self.ax.plot([x, x + sum(widths)], [y, y], color="#d0d4d8", lw=0.6)
        assert y > 21, (self, "table runs off the sheet", y)
        return y

    def box(self, x, y, w, h, title, body="", new=False, size=9.5, fc=None):
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.5", fc=fc or ("#e8f1fc" if new else FILL), ec=NEW if new else SOFT, lw=1.3, zorder=3))
        tl, bl = wrap(title, w - 4, size, True), wrap(body, w - 4, size - 1.3) if body else []
        th, bh = size * .3528 * 1.3, (size - 1.3) * .3528 * 1.35
        cy = y + h / 2 + (len(tl) * th + len(bl) * bh) / 2
        for ln in tl: self.t(x + w / 2, cy - th * .75, ln, size, bold=True, ha="center"); cy -= th
        for ln in bl: self.t(x + w / 2, cy - bh * .75, ln, size - 1.3, ha="center"); cy -= bh

    def arrow(self, pts, text=None, color=INK, lw=1.4, at=0, both=False, dash=False, off=(0, 0), size=8):
        self.ax.plot(*zip(*pts[:-1]), color=color, lw=lw, ls="--" if dash else "-", zorder=2)
        self.ax.annotate("", pts[-1], pts[-2], arrowprops=dict(arrowstyle="<|-|>" if both and len(pts) == 2 else "-|>", color=color, lw=lw, ls="--" if dash else "-", shrinkA=0, shrinkB=0), zorder=2)
        if text:
            (a, b), (c, d) = pts[at], pts[at + 1]
            self.t((a + c) / 2 + off[0], (b + d) / 2 + off[1], text, size, color, ha="center", va="center", bg=True)

    def callout(self, tip, n, at, text, w=70, size=8.8, left=False):
        """Numbered note with a leader to a point on the drawing"""
        self.ax.plot([tip[0], at[0]], [tip[1], at[1]], color=NEW, lw=.8, zorder=7); self.ax.add_patch(Circle(tip, .8, fc=NEW, ec="white", lw=.4, zorder=8))
        self.ax.add_patch(Circle(at, 3, fc=NEW, ec="none", zorder=8)); self.t(at[0], at[1], str(n), 8.5, "white", True, "center", "center")
        self.para(at[0] - 5 - w if left else at[0] + 5, at[1] - 1, text, w, size)

    def dim(self, a, b, text, off=0, vert=False, side=1, size=8.5):
        """Dimension between a and b (sheet mm), drawn off to one side"""
        ax = self.ax; ar = dict(arrowstyle="<|-|>", color=INK, lw=.7, shrinkA=0, shrinkB=0, mutation_scale=7)
        if vert:
            x = off
            for p in (a, b): ax.plot([p[0], x + side * 1.5], [p[1]] * 2, color=SOFT, lw=.4, zorder=6)
            ax.annotate("", (x, a[1]), (x, b[1]), arrowprops=ar, zorder=6); self.t(x, (a[1] + b[1]) / 2, text, size, ha="center", va="center", rot=90, bg=True)
        else:
            for p in (a, b): ax.plot([p[0]] * 2, [p[1], off + side * 1.5], color=SOFT, lw=.4, zorder=6)
            ax.annotate("", (a[0], off), (b[0], off), arrowprops=ar, zorder=6); self.t((a[0] + b[0]) / 2, off, text, size, ha="center", va="center", bg=True)


class View:
    """A model picture placed at true scale. h, v are the model's mm; pt() gives the sheet position."""
    def __init__(s, sh, name, crop, h0, v0, pxmm, x, y, scale):
        im = Image.open(f"{HERE}/img/{name}.png").convert("RGB").crop(crop).point(lambda c: 255 if c > 247 else c)
        w, h = im.width / pxmm / scale, im.height / pxmm / scale
        sh.ax.imshow(im, extent=(x, x + w, y, y + h), aspect="auto", interpolation="none", zorder=1); sh.ax.set_xlim(0, W); sh.ax.set_ylim(0, H)
        s.pt = lambda a, b: (x + (a - h0) / scale, y + (b - v0) / scale)


def cover():
    s = Sheet(1); a = s.ax
    View(s, "iso", (294, 48, 987, 913), 0, 0, 1, 16, 62, 865 / 200)
    s.t(16, 274, "Engineering pack for the automatic fish feeder: mechanical, electrical, control and test", 11, SOFT)
    s.para(16, 52, "This is a design proposal. Nothing in it has been built or tested. Sizes were scaled from screenshots of your feeder, using the auger gearmotor as the ruler, so check them against your own CAD before cutting metal. Have someone qualified in electrical and machine work check it before use.", 158, 10, WARN)
    s.head(186, 266, "Main figures (estimates)")
    d, c, use, wall = calc.hopper(); v, rpm = calc.auger(); g = v * .45 * 1000 * rpm / 60
    s.table(186, 262, ["Item", "Value", "Basis"], [
        ["Overall size", "920 x 920 x 1,365 mm", "3D model, over anchor plates and antenna"],
        ["Empty weight", "about 77 kg", "3D model volumes and material densities"],
        ["Feed held", f"{use:.0f} L, about {use*.45:.0f} kg", "85% full, floating pellets at 0.45 kg/L"],
        ["Feed rate", f"{g:.0f} g/s; default 5 s feed = {g*5:.0f} g", "Auger at default 49% duty, 70% full"],
        ["Throw", "about 4.5 to 7.5 m at 1,500 rpm", "3 to 8 mm pellets, still air, no losses in the spout"],
        ["Battery life, no sun", f"about {calc.battery(True)[2]:.0f} days with 4G always on", "256 Wh pack, 80% used, 4 feeds a day"],
        ["Supply", "12.8 V LiFePO4 battery and a 20 W solar panel", "Schematic 1; panel on its own post"]], [30, 68, 122], 8.6)
    s.head(186, 195, "What changed from your feeder")
    y = s.bullets(186, 189, [
        "The electronics box, battery, motors and wiring sit in a covered bay under the hopper cone. The box is a separate gasketed enclosure inside that bay.",
        "One-piece conical lid with a 40 mm skirt, a drip hood over the service hatch, and a spout sheltered under the bay floor.",
        "The hatch is plastic, so Bluetooth and Wi-Fi can pass. The 4G antenna is outside, because the steel would block it.",
        "The thrower tilts up 12 degrees. It has a long spout with guard bars, and a cover that comes off for cleaning.",
        "New sensing: feed level, damp in the hopper, pellets leaving the auger, impeller speed, water temperature, battery and motor current.",
        "Rev P2, from the research on sheet 23: slower impeller, solar and LiFePO4 power, hatch and lid switches, a finger grid, an outlet flap.",
        "Rev P3: interface board rev C with its own schematic and test pads, new figures on sheets 2, 19 and 20. The mechanical design is the same."], 220, 9)
    s.head(186, y - 3, "Please confirm these before building")
    s.bullets(186, y - 9, ["Real hopper and frame sizes; motor and driver body sizes.", "Pellet size, pond size and weight of fish: these set the throw and the daily feed.",
        "Country and mobile carrier (4G bands), and whether Wi-Fi reaches the pond.", "Voltage of your external supply, and the rating of switch SW1."], 220, 9)
    s.head(186, 103, "Sheets")
    for i, n in enumerate(SHEETS): s.t(186 + 112 * (i // 12), 97 - (i % 12) * 6.3, f"{i+1:>2}   {n}", 9)
    return s


def blocks():
    s = Sheet(3); b, a = s.box, s.arrow
    s.zone(112, 62, 176, 200, "plain", "Electronics box, inside the equipment bay"); s.zone(14, 161, 70, 109, "power", "Supply"); s.zone(14, 30, 70, 118, "control", "Remote access"); s.zone(330, 124, 74, 82, "power", "Motors"); s.zone(330, 22, 74, 97, "water", "Sensors")
    b(18, 241, 62, 20, "Solar panel and charger", "20 W, 14.2 V LiFePO4", True); a([(49, 241), (49, 231)], color=POWER, lw=2)
    b(18, 205, 62, 26, "Battery BT1", "12.8 V 20 Ah LiFePO4, on the bay floor", True); b(18, 165, 62, 26, "External supply J1", "12 to 14.6 V DC, optional")
    b(174, 222, 42, 26, "Hatch and lid switches", "open = no motor power", True); a([(216, 241), (236, 241)], color=NEW)
    b(122, 185, 40, 30, "SW1 and fuses", "F1 20 A, F2 15 A"); b(174, 185, 42, 30, "Current sensor", "INA226 and shunt", True); b(236, 220, 44, 26, "Relay K1", "closed only while feeding", True)
    b(236, 175, 44, 26, "R7 resistor", "0.1 ohm, limits the surge", True); b(236, 128, 44, 30, "U7 motor driver", "HC-160A S2, two channels"); b(174, 145, 42, 24, "U3 logic buck", "5 V, 3 A, fused F3", True)
    b(122, 72, 42, 48, "U4 LilyGO", "ESP32-S3 with 4G, Bluetooth and Wi-Fi", True); b(180, 72, 48, 48, "Interface board", "Optocouplers, relay driver, sensor sockets", True)
    b(334, 170, 66, 24, "M1 thrower motor", "slow RS-775, with speed sensor"); b(334, 128, 66, 24, "M2 auger gearmotor", "5840-31ZY, 27 rpm, meters the feed")
    b(334, 86, 66, 24, "Pellet beam", "Did feed really leave the auger?", True); b(334, 48, 66, 24, "Lid sensors", "feed level, humidity", True); b(334, 24, 66, 20, "Water probes", "temperature; oxygen as an option", True); a([(334, 34), (322, 34), (322, 60)]); b(236, 72, 44, 24, "Button A", "Feed now, and wake")
    b(18, 117, 62, 23, "4G antenna", "Outside the steel, on the drum", True); b(18, 78, 62, 24, "Phone nearby", "Bluetooth, through the plastic hatch"); b(18, 34, 62, 28, "Cloud and phone app", "History, alerts, remote schedules", True)
    a([(80, 218), (101, 218), (101, 205), (122, 205)], color=POWER, lw=2.4)
    a([(80, 178), (101, 178), (101, 194), (122, 194)], color=POWER, lw=2.4); a([(162, 200), (174, 200)], color=POWER, lw=2.4)
    a([(216, 206), (226, 206), (226, 233), (236, 233)], color=POWER, lw=2.4); a([(258, 220), (258, 201)], color=POWER, lw=2.4); a([(258, 175), (258, 158)], "battery volts", POWER, 2.4)
    a([(195, 185), (195, 169)], "12.8 V", POWER, 1.6); a([(195, 145), (195, 120)], "5 V", POWER, 1.6); a([(280, 150), (310, 150), (310, 182), (334, 182)], color=POWER, lw=2); a([(280, 140), (334, 140)], color=POWER, lw=2)
    a([(164, 90), (180, 90)], both=True); a([(228, 112), (258, 112), (258, 128)], "direction, PWM", at=0, off=(1, 0)); a([(236, 84), (228, 84)])
    a([(334, 98), (300, 98), (300, 103), (228, 103)]); a([(334, 60), (204, 60), (204, 72)], "I\u00b2C", at=0)
    a([(122, 108), (100, 108), (100, 130), (80, 130)], color=NEW); a([(80, 90), (122, 90)], "Bluetooth", NEW, both=True)
    a([(18, 130), (13, 130), (13, 48), (18, 48)], "4G", NEW, at=1, dash=True)
    s.t(112, 46, "Blue boxes: new. Grey boxes: parts you have. Orange lines: power. Black: signals. Blue lines: radio.", 9, SOFT)
    s.para(112, 40, "The controller runs schedules on its own, so feeding is meant to carry on when 4G or the cloud is down. The relay removes motor power whenever no feed is running. The 4G, sensor and relay code is not written yet: today's firmware runs on the SuperMini board with Bluetooth only.", 205, 9)
    return s


F = (349, 48, 932, 913)
def ga():
    s = Sheet(4); k = 8
    v = View(s, "front", F, -460, 0, .6337, 31, 62, k); L = View(s, "left", F, -460, 0, .6337, 167, 62, k); T = View(s, "top", (208, 48, 1073, 913), -460, -460, .9402, 295, 146, k)
    for x, n in ((88, "Side view: pond to the right"), (224, "Bank view: hatch side"), (352, "Top view: pond to the right")): s.t(x, 272, n, 9.5, bold=True, ha="center")
    p = v.pt
    s.dim(p(-460, 0), p(460, 0), "920 over anchors", 47); s.dim(p(-392.5, 20), p(392.5, 20), "785 frame", 55)
    s.dim(p(-460, 0), p(-60, 1347.6), "1,348 lid", 14, True, -1); s.dim(p(-460, 0), p(-241, 382), "382 bay floor", 22, True, -1)
    s.dim(p(-311, 1305), p(311, 1305), "\u00d8622", 244); s.dim(p(0, 1365), p(460, 0), "1,365 antenna", 151, True, 1)
    q = L.pt
    s.dim(q(-184, 386), q(184, 386), "368 opening", 100); s.dim(q(-243, 382), q(243, 382), "\u00d8483 bay", 91)
    s.dim(q(-460, 0), q(-184, 402), "402", 161, True, -1); s.dim(q(-184, 402), q(-184, 692), "290 opening", 161, True, -1)
    c = T.pt
    s.dim(c(-432, -432), c(432, -432), "864 between anchor holes", 140); s.dim(c(-432, -432), c(-432, 432), "864", 290, True, -1)
    s.dim(c(-320, 0), c(320, 0), "\u00d8641 lid", 265)
    s.head(298, 126, "Notes")
    s.bullets(298, 119, ["All dimensions in mm. Views are 1:8 on A3. Do not scale from a screen.", "Holes: 4 off \u00d816 for ground stakes, one in each anchor plate.",
        "Stand: 45 x 45 x 3 square tube, welded, galvanised or coated. Weep holes in the base tubes.", "Spout points over the pond, opposite the hatch, so nobody has to stand in front of it to service the feeder.",
        "Keep about 1 m clear behind the hatch to lift it away and open the box.", "Put the solar panel on its own post. On the feeder it would catch wind and help tip it.", "Top edge of the drum is about 1.3 m up. A bag of pellets is heavy: use a firm step or split the bag."], 104, 9)
    return s


def section():
    s = Sheet(5); v = View(s, "section", (349, 59, 932, 913), -460, 0, .6337, 122, 34, 5.65); p = v.pt
    s.t(204, 274, "Cut through the middle, pond to the right, about 1:5.6", 9, SOFT, ha="center")
    s.head(16, 266, "Rain and damp"); s.head(290, 266, "Feed path")
    left = [((-318, 1282), "One-piece lid. Its 40 mm skirt hangs outside the drum, so there is no seam above the feed. Add a gasket under the rim."),
            ((-240, 834), "Bay top closes against the cone. This is the main rain seam: use an angle ring, sealant and rivets."), ((-262, 712), "Drip hood sheds water past the hatch."),
            ((-246, 560), "Lift-off plastic hatch with a foam gasket and four latches."), ((-150, 545), "Electronics box: a second sealed layer, with glands on its side and a vent."),
            ((-200, 381), "Bay floor: 24 small drains, with insect mesh, let water out and air in."), ((-88, 262), "Thrower cover: three drain holes at its low side.")]
    right = [((120, 764), "Hopper: 128 L usable. The finger grid in the cone has 30 mm openings, about 190 mm above the auger."), ((215, 815), f"Cone wall at {calc.hopper()[3]:.0f} degrees. Published pellets rest at 27 to 38 degrees, so they should slide. Damp feed may still bridge."),
             ((0, 540), "Auger: \u00d862 flight, 50 pitch. It meters the feed and blocks free flow when stopped."), ((-45, 420), "Drop chute, with the pellet beam across its top. It sits in front of this cut; sheet 6 shows its lower end."),
             ((-12, 385), "Thrower motor, dry inside the bay."), ((60, 320), "Six-blade impeller, \u00d8200. About 1,500 rpm, never above 1,600."), ((228, 345), "Guarded spout, tilted up 12 degrees, under the shelter of the bay floor. It sits in front of this cut; sheet 4 shows it.")]
    for i, (q, n) in enumerate(left): s.callout(p(*q), i + 1, (112, 252 - i * 28), n, 90, left=True)
    for i, (q, n) in enumerate(right): s.callout(p(*q), i + 8, (293, 252 - i * 28), n, 100)
    s.para(16, 47, "Weak point: humid pond air can still reach the auger. The soft flap below the auger outlet slows it, but is not a seal. Run the auger empty before long stops.", 100, 9, WARN)
    return s


def bay():
    s = Sheet(6); crop = (242, 48, 1038, 913); k = 3.7
    o = View(s, "open", crop, -270, 249, 1.4741, 18, 88, k); c = View(s, "bay_section", crop, -270, 249, 1.4741, 200, 88, k)
    s.t(91, 256, "Bank view, hatch and box lid removed", 10, bold=True, ha="center"); s.t(273, 256, "Side section, pond to the right", 10, bold=True, ha="center")
    p, q = o.pt, c.pt
    s.dim(p(-184, 402), p(184, 402), "368 opening", 82); s.dim(q(-240, 382), q(240, 382), "\u00d8480 inside", 82)
    s.dim(q(240, 382), q(240, 836), "454", 352, True); s.dim(q(120, 250), q(240, 382), "132", 352, True)
    s.t(355, 220, "Key", 11, bold=True)
    items = [(p(-109, 590), "4G controller board"), (p(0, 590), "Interface board"), (p(100, 560), "Motor driver"), (p(-78, 487), "Solar charger"), (q(125, 440), "Battery, on its tray"),
             (p(-20, 425), "Switches, supply socket"), (p(150, 560), "Cable glands"), (q(-60, 670), "Two box rails, M5"), (q(35, 540), "Auger tube and screw"), (q(-15, 380), "Thrower motor"), (q(-70, 330), "Pellet inlet"), (q(60, 290), "Impeller"), (q(-228, 698), "Hatch switch"), (q(28, 342), "Speed sensor")]
    for i, (tip, n) in enumerate(items):
        s.ax.add_patch(Circle(tip, 2.7, fc=NEW, ec="white", lw=.8, zorder=8)); s.t(*tip, str(i + 1), 7.5, "white", True, "center", "center"); s.t(355, 212 - i * 5.9, f"{i+1:>2}  {n}", 8.6)
    s.head(16, 68, "Fitting rules")
    s.bullets(16, 61, ["Remove the hatch before you open the box lid. With the hatch on, the lid hits it after about 8 degrees.", "The box lid then opens sideways to 105 degrees, out through the opening.",
                       "Bench-build and test the box, then hang it on the two rails with four M5 screws.", "To change the battery, lower the bay floor. The pack cannot pass the chute from the hatch side.", "Every cable drops below its gland before it rises, so water drips off the loop."], 190, 9)
    s.head(214, 68, "Before you put hands inside"); s.bullets(214, 61, ["Turn SW1 to OFF and unplug J1. A schedule or a phone can start the motors at any time.",
        "Opening the hatch, or the hopper lid, is meant to cut motor power through relay K1. It is a backup: still use SW1.", "Wait for the impeller to stop. It keeps turning for a while after power is cut."], 185, 9)
    return s


def bom():
    s = Sheet(7)
    mech = [["1", "Stand, welded", "1", "45x45x3 steel tube, coated", "make"], ["2", "Hopper drum, cone and flange", "1", "304 stainless, 1.5 mm", "make or reuse"], ["3", "Hopper lid with hinge", "1", "304 stainless, 1.5 mm", "make"],
            ["4", "Equipment bay shell and hood", "1", "304 stainless, 1.5 mm", "make"], ["5", "Bay floor", "1", "304 stainless, 2 mm", "laser"], ["6", "Service hatch", "1", "ASA plastic, 5 mm", "form"], ["7", "Box rails", "2", "304 stainless, 30x5", "make"],
            ["8", "Auger tube with flanges", "1", "\u00d870 x 2 stainless tube", "make"], ["9", "Auger screw", "1", "\u00d862, 50 pitch, stainless", "make or reuse"], ["10", "Drop chute", "1", "PETG, \u00d848 inside", "print"],
            ["11", "Thrower housing", "1", "PETG, or stainless", "print or weld"], ["12", "Thrower cover", "1", "304 stainless, 3 mm", "laser"], ["13", "Impeller, balanced", "1", "PA12, \u00d8200, 6 blades", "print"],
            ["14", "Bolts M5 and M10, stainless", "set", "lock nuts throughout", "buy"], ["15", "EPDM gasket, sealant, mesh", "set", "neutral-cure sealant", "buy"], ["16", "Latches", "4", "stainless quarter-turn", "buy"], ["17", "Ground stakes", "4", "\u00d814, length to suit soil", "buy"],
            ["18", "Finger grid", "1", "304 stainless, 5 mm, 30 mm openings", "laser"], ["19", "Battery tray and strap", "1", "304 stainless, 2 mm", "laser, bend"], ["20", "Outlet flap", "1", "1 mm food-grade silicone", "cut"]]
    elec = [["21", "Auger gearmotor M2", "1", "5840-31ZY, 12 V, 27 rpm", "have"], ["22", "Thrower motor M1", "1", "775 size, 12 V, 4,000 to 5,000 rpm no load", "check yours"], ["23", "Motor driver U7", "1", "HC-160A S2", "have"], ["24", "Surge resistor R7", "1", "0.1 ohm, 10 W", "buy"],
            ["25", "Battery BT1", "1", "12.8 V 20 Ah LiFePO4, 20 A protection board", "buy"], ["26", "Solar panel", "1", "20 W, under 22 V open circuit, on a post", "buy"], ["27", "Solar charger U8", "1", "14.2 V LiFePO4, 5 A, e.g. GV-5-Li-14.2V", "buy"],
            ["28", "Controller U4", "1", "LilyGO T-SIM7670G S3, not the Standard", "buy"], ["29", "Interface board, rev C", "1", "parts on sheet 15", "make"], ["30", "Logic buck U3", "1", "5 V, 3 A or more", "buy"],
            ["31", "Relay K1", "1", "12 V coil, 30 A automotive", "buy"], ["32", "Current sensor", "1", "INA226 with external shunt", "buy"], ["33", "Fuses F1 to F4", "1 each", "20 A, 15 A, 3 A, 5 A", "buy"], ["34", "Switches SW1, SW2; J1", "1 each", "SW1: SPDT, 20 A DC; XT60", "check SW1"],
            ["35", "Lid sensors", "1 set", "VL53L1X and SHT31", "buy"], ["36", "Door switches S2, S3", "2", "IP67 plunger, normally open", "buy"], ["37", "Speed sensor", "1 set", "Hall switch and two 8 x 3 mm magnets", "buy"],
            ["38", "Water temperature", "1", "DS18B20, sealed probe", "buy"], ["39", "Oxygen probe (option)", "1", "EZO-DO on an isolated carrier", "buy"], ["40", "Pellet beam", "1", "IR break-beam, 5 V", "buy"], ["41", "LTE antenna", "1", "IP67 whip, SMA, 2 m", "buy"], ["42", "Enclosure, glands, vent", "1 set", "270x215x90 mm inside", "buy or print"]]
    s.head(14, 272, "Mechanical"); s.table(14, 269, ["#", "Part", "Qty", "Material or type", "Source"], mech, [9, 55, 11, 49, 24], 8.4)
    s.head(170, 272, "Electrical"); s.table(170, 269, ["#", "Part", "Qty", "Material or type", "Source"], elec, [9, 44, 13, 51, 23], 8.2)
    s.head(320, 272, "Assembly order")
    s.bullets(320, 265, ["Stand on firm, level ground. Spout side faces the pond. Stake all four corners.", "Two people: lower the hopper in. Bolt each saddle with a backing plate inside the drum. Screw in the finger grid and lid switch.", "Hang the auger tube under the outlet, with a gasket. Add screw and gearmotor.",
        "On the bench: fit the magnets, balance the impeller, clamp it to the motor shaft, close the thrower.", "Fix the thrower, box rails, battery tray and battery to the bay floor. Leave F1 out.", "Fix the bay shell to the cone and seal that joint.", "Fit the flap, beam and chute, then raise the floor and guide the chute into the thrower.",
        "Hang the finished electronics box. Connect motors and sensors.", "Fit the antenna, lid sensors and lid. Leave slack in the lid cable.", "Close the hatch. Run sheet 14, then sheet 22."], 84, 9, True, 2.2)
    s.para(14, 76, "The 3D model has a step-by-step version of this order. Fasteners in the parts list are not all modelled. Prices are left out, because they depend on your country and supplier.", 260, 9, SOFT)
    s.para(14, 64, "Food contact: use stainless, food-grade PETG or bare PA12 where pellets touch. Galvanised steel is for the stand only: zinc can harm fish, so keep it out of the feed path.", 260, 9, SOFT)
    return s


def flat(s, name, cx, cy, k):
    """Draw one flat pattern centred at cx, cy, at 1:k"""
    title, mat, shapes = PARTS[name]; a = s.ax; st = dict(fill=False, ec=INK, lw=.9)
    big = shapes[0]; ox, oy = (big[3] / 2, big[4] / 2) if big[0] == "rect" else (0, 0)
    P = lambda x, y: (cx + (x - ox) / k, cy + (y - oy) / k)
    for kind, *v in shapes:
        if kind == "circle": a.add_patch(Circle(P(v[0], v[1]), v[2] / 2 / k, **st))
        elif kind == "ellipse": a.add_patch(Ellipse(P(v[0], v[1]), v[2] / k, v[3] / k, **st))
        elif kind == "rect": a.add_patch(Rectangle(P(v[0], v[1]), v[2] / k, v[3] / k, **st))
        else: a.add_patch(Wedge((cx, cy), v[1] / k, 0, v[2], width=(v[1] - v[0]) / k if v[0] else None, **st))


def fab():
    s = Sheet(8); note = lambda x, y, n, *l: (s.t(x, y, PARTS[n][0], 9, bold=True, ha="center"), [s.t(x, y - 4.5 * (i + 1), t, 8.3, SOFT, ha="center") for i, t in enumerate((PARTS[n][1],) + l)])
    r1, r2, an = CONE
    flat(s, "01-hopper-cone", 57, 222, 10); note(57, 171, "01-hopper-cone", f"R{r1:.1f} inside, R{r2:.1f} outside, {an:.1f}\u00b0")
    flat(s, "02-hopper-drum", 204, 246, 10); note(204, 220, "02-hopper-drum", "1,949.4 x 390; roll to \u00d8622 outside")
    flat(s, "03-bay-shell", 204, 178, 10); note(204, 149, "03-bay-shell", "1,512.7 x 454; opening 417 x 290, centred, 20 up; \u00d87 switch hole 316 up")
    flat(s, "06-lid-skirt", 200, 128, 10); note(200, 120, "06-lid-skirt", "2,009 x 40; join two lengths if your sheet is 2 m")
    flat(s, "05-lid-cone", 50, 116, 10); note(50, 78, "05-lid-cone", "R321.9, 357.6\u00b0; closes to a 37 mm rise")
    flat(s, "04-bay-floor", 356, 226, 5); note(356, 171, "04-bay-floor", "\u00d8483; oval 236 x 232, 10.6 off centre", "8 x \u00d85.5 on \u00d8256; 24 x \u00d86 on \u00d8462; \u00d820.4 cable; 4 x \u00d85.5 tray")
    flat(s, "08-thrower-cover", 328, 121, 5); note(328, 92, "08-thrower-cover", "\u00d8230, 3 drains \u00d86")
    flat(s, "07-outlet-flange", 365, 121, 5); note(365, 104, "07-outlet-flange", "\u00d8110 / \u00d864", "6 x \u00d85.5 on \u00d892")
    flat(s, "09-auger-flight", 393, 118, 5); note(393, 145, "09-auger-flight", "R12.5 / R35.5", "324\u00b0, pull to 50")
    s.head(96, 104, "Stand and tube cut list")
    s.table(96, 101, ["Item", "Qty", "Size", "Cut"], [["Base rail, 45x45x3 tube", "4", "785 long", "45\u00b0 mitre both ends"], ["Leg, 45x45x3 tube", "4", "901 long on centre line, leave 20 extra", "leans 11.5\u00b0 toward the centre, across the corner"],
        ["Saddle, 84x84x5 tube", "4", "100 high, closed top and base", "scribe to the \u00d8622 drum"], ["Anchor plate, 6 mm", "4", "90 x 90", "\u00d816 hole, 17 off centre toward the outer corner"],
        ["Auger tube, \u00d870 x 2", "1", "263 long", "neck \u00d870 at middle; \u00d860 outlet 108 from middle"], ["Box rail, 30 x 5 flat", "2", "318 up, 35 foot", "M5 holes 241 apart"]], [50, 11, 62, 77], 8.2)
    s.head(306, 72, "Read first")
    s.bullets(306, 65, ["Patterns are at 1:10 here (floor, discs: 1:5). Full-size DXF files are in the dxf folder.", "Mid-thickness sizes, edge to edge. Add your own weld gap, overlap or bend allowance.", "Make a card mock-up of the cone and check it on your drum before cutting steel.", "Finger grid and battery tray: download their cut files from the 3D model page."], 100, 8.8)
    return s


def power():
    s = Sheet(9); b, a = s.box, s.arrow; P = lambda *q, **k: a(*q, color=POWER, lw=2, **k)
    b(16, 256, 50, 18, "Solar U8, F4", "20 W panel, 5 A fuse", True); P([(41, 256), (41, 244)])
    b(16, 220, 50, 24, "Battery BT1", "10 to 14.6 V, 256 Wh", True); b(16, 172, 50, 24, "External J1", "12 to 14.6 V DC")
    b(250, 256, 38, 18, "S2 hatch, S3 lid", "", True); a([(269, 256), (269, 244)], color=NEW, dash=True)
    b(82, 220, 34, 24, "F1", "20 A, at the battery", True); b(82, 172, 34, 24, "F2", "15 A", True); b(134, 194, 40, 28, "SW1", "BATT / OFF / EXT"); b(192, 194, 40, 28, "Shunt, INA226", "voltage and current", True)
    b(250, 220, 38, 24, "Relay K1", "off when idle", True); b(306, 220, 42, 24, "R7", "0.1 ohm, limits surge", True); b(364, 220, 42, 24, "U7 driver", "PWM 1 kHz")
    b(306, 178, 48, 24, "M1 thrower", "1,500 rpm, held by speed sensor"); b(360, 178, 48, 24, "M2 auger", "1.6 A rated, 6.5 A stall")
    b(250, 160, 38, 24, "F3", "3 A", True); b(192, 128, 40, 24, "U3 buck", "5.1 V", True); b(134, 128, 40, 24, "SW2", "open for USB"); b(66, 128, 50, 24, "U4 controller", "4G peaks near 2 A at 5 V", True); b(250, 126, 38, 24, "Sensors", "5 V and 3.3 V", True)
    P([(66, 232), (82, 232)]); P([(66, 184), (82, 184)]); P([(116, 232), (125, 232), (125, 214), (134, 214)]); P([(116, 184), (125, 184), (125, 202), (134, 202)]); P([(174, 208), (192, 208)])
    P([(232, 214), (241, 214), (241, 232), (250, 232)]); P([(288, 232), (306, 232)]); P([(348, 232), (364, 232)]); P([(378, 220), (378, 211), (330, 211), (330, 202)]); P([(390, 220), (390, 202)])
    P([(232, 202), (241, 202), (241, 172), (250, 172)]); P([(269, 160), (269, 155), (212, 155), (212, 152)]); P([(192, 140), (174, 140)]); P([(134, 140), (116, 140)]); P([(232, 138), (250, 138)])
    s.head(16, 112, "Power and current by state")
    s.table(16, 109, ["State", "Relay", "Expected draw", "Basis"], [["Asleep", "open", "about 10 mW target", "assumed; board and buck idle draw must be measured"], ["4G check-in", "open", "about 0.9 W for 20 s, peaks near 10 W", "assumed average, typical modem peak"],
        ["4G always on", "open", "about 0.7 W", "assumed, with the 5 V buck's own losses"], ["Feeding", "closed", "about 35 W impeller, up to 19 W auger", "12 W of air load at 1,500 rpm plus feed and motor losses; auger at rated 1.6 A"], ["Auger jammed", "closed", "up to 95 W, 6.5 A", "motor maker's stall current"]], [32, 18, 70, 82], 8.6)
    s.head(236, 112, "Rules")
    s.bullets(236, 105, ["All grounds meet at one star point at battery negative. Motor returns and sensor returns run separately.", "F1 sits next to the battery, because the wire before it has no protection.",
        "No 12 V motor converter now. The driver takes 9 to 30 V, so firmware sets duty = wanted volts / battery volts. Stop feeding below about 11.5 V.", "The external supply runs the feeder. It does not charge the battery: the solar charger or a 14.2 to 14.6 V LiFePO4 charger does.",
        "Most LiFePO4 cells must not be charged below 0 \u00b0C. Buy a pack that blocks cold charging if your site freezes. Connect the battery before the panel."], 168, 9)
    return s


def board():
    s = Sheet(15); w = 78
    for k, side in enumerate(("top", "bottom")):
        im = Image.open(f"{HERE}/../interface-board/preview-{side}.png").convert("RGB"); x = 14 + k * (w + 4)
        s.ax.imshow(im, extent=(x, x + w, 262 - w * im.height / im.width, 262), aspect="auto"); s.t(x, 266, ("Rev C from above", "From below")[k], 10, bold=True)
    s.ax.set_xlim(0, W); s.ax.set_ylim(0, H)
    s.head(182, 267, "J1: 16-way cable to the controller")
    pins = [["1", "+3V3", "3V3"], ["2", "GND", "GND"], ["3", "SDA", "GPIO2"], ["4", "SCL", "GPIO1"], ["5", "Button A", "GPIO8"], ["6", "Water temperature, 1-Wire", "GPIO39"], ["7", "Pellet beam", "GPIO42"], ["8", "GND", "GND"],
            ["9", "Impeller A", "GPIO15"], ["10", "Impeller speed sensor", "GPIO16"], ["11", "Impeller PA (PWM)", "GPIO7"], ["12", "Auger a", "GPIO6"], ["13", "Auger b", "GPIO40"], ["14", "Auger Pa (PWM)", "GPIO41"], ["15", "Relay enable", "GPIO38"], ["16", "GND", "GND"]]
    s.table(182, 263, ["Pin", "Signal", "LilyGO"], pins, [12, 58, 24], 8.6)
    s.head(290, 267, "Board parts")
    rows = [[r["Refs"], r["Qty"], r["Value"]] for r in csv.DictReader(open(f"{HERE}/../interface-board/bom.csv"))]
    s.table(290, 263, ["Reference", "Qty", "Value"], rows, [52, 11, 53], 8)
    s.head(14, 186, "What changed from rev B")
    y = s.bullets(14, 179, ["Five test pads: GND, 5V, 3V3, VSYS and EN. Sheet 14 uses them.", "Sensor sockets now follow the order of the cable pins, so their tracks are shorter and cross less.", "Ground copper is now tied through the board at many points, and KiCad finds it all in one connected piece. Small bare patches remain between the signal tracks.",
        "Optocouplers must be grade C (PC817C or EL817C). An ungraded part may pass only half its input current, too little for the 470 ohm resistors."], 158, 9)
    s.head(14, y - 4, "Notes")
    s.bullets(14, y - 11, ["112 x 96 mm, two layers, through-hole parts only. The mounting holes and the plugs are the same as on rev B.", "INTERLOCK carries the relay coil current through the hatch and lid switches. With nothing connected there, the motors cannot run.", "Order the T-SIM7670G S3. The similar \"S3 Standard\" board uses these pins for other jobs.", "The LilyGO end of the cable is not a straight plug. Wire it pin by pin.",
        "Check the driver pin names on your HC-160A before you plug it in.", "Sheet 16 has the schematic and the check results. It has not been made or tested."], 158, 9)
    return s


def control():
    s = Sheet(17); b, a = s.box, s.arrow
    s.t(16, 272, "States in today's firmware, with proposed additions in blue", 10, SOFT)
    st = [("Idle", "motors off"), ("Pre-spin", "impeller only, at least 2.5 s"), ("Feeding", "auger and impeller, 5 s default, 60 s at most"), ("Post-spin", "impeller only, 0.5 s, clears the housing")]
    for i, (t, d) in enumerate(st): b(16 + i * 62, 226, 48, 30, t, d)
    for i, n in enumerate(("start", "at speed", "time up")): a([(64 + i * 62, 241), (78 + i * 62, 241)]); s.t(71 + i * 62, 244, n, 7.5, SOFT, ha="center")
    b(202, 188, 48, 22, "Resting", "between repeat feeds, 5 min at most"); a([(226, 226), (226, 210)]); a([(202, 199), (102, 199), (102, 226)], "next repeat", at=0)
    a([(238, 226), (238, 219), (40, 219), (40, 226)], "done", at=1)
    b(16, 180, 60, 26, "Jam clear", "auger reverses, 2 s default, 10 s at most"); a([(28, 226), (28, 206)], both=True)
    b(268, 226, 58, 30, "Check result", "pellets seen? speed and current normal?", True); a([(250, 241), (268, 241)], color=NEW, dash=True)
    b(340, 226, 62, 30, "Log and report", "fed, no feed, jam, or low battery", True); a([(326, 241), (340, 241)], color=NEW, dash=True)
    s.para(268, 214, "Today a feed counts as a success when the timer ends, even if the auger is jammed or the hopper is empty. The beam and current checks are meant to close that gap. Their code is not written yet.", 134, 9)
    s.para(268, 194, "Proposed meal: split into short feeds with rests, spread over 20 to 30 minutes, with impeller speed swept from 1,200 to 1,500 rpm so pellets land over a longer strip. The auger turns back about one turn after each feed.", 134, 9, NEW)
    s.head(16, 164, "Default feed, against time")
    ax = s.fig.add_axes([.12, .30, .84, .22]); ax.set_xlim(-.6, 9.2); ax.set_ylim(-.3, 4.6)
    tr = [("Relay K1 (proposed)", [(-.6, 0), (-.2, 0), (-.2, 1), (8.6, 1), (8.6, 0), (9.2, 0)], NEW, 3.5), ("Impeller duty", [(-.6, 0), (0, 0), (.8, 1), (8, 1), (8.4, 0), (9.2, 0)], INK, 2.35),
          ("Auger duty", [(-.6, 0), (2.5, 0), (2.8, 1), (7.5, 1), (7.65, 0), (9.2, 0)], INK, 1.2), ("Pellet beam (expected)", [(-.6, 0), (2.9, 0)] + [(2.9 + i * .1, .75 * (i % 2)) for i in range(1, 49)] + [(7.8, 0), (9.2, 0)], NEW, .05)]
    for n, pts, c, y in tr:
        ax.plot([p[0] for p in pts], [y + p[1] * .8 for p in pts], color=c, lw=2 if "beam" not in n else 1); ax.text(-.7, y + .3, n, ha="right", va="center", fontsize=9)
    for x in (0, 2.5, 7.5, 8): ax.axvline(x, color=LINE, lw=.7, ls=":")
    for x, n in ((1.25, "pre-spin 2.5 s"), (5, "feeding 5 s"), (7.75, "post 0.5 s")): ax.text(x, 4.4, n, ha="center", fontsize=8.5, color=SOFT)
    ax.set_xticks(range(10)); ax.set_xticklabels([str(i) for i in range(10)]); ax.set_yticks([]); ax.set_xlabel("seconds"); [ax.spines[k].set_visible(False) for k in ("top", "left", "right")]
    s.head(16, 72, "Limits already in the firmware"); s.bullets(16, 65, ["Impeller duty at most 75%, auger at most 98%, PWM at 1 kHz.", "Ramps: impeller 800 ms, auger 300 ms. Reversal waits 500 ms.", "Up to 10 schedules, stored on the feeder.", "Deep sleep after 5 idle minutes. It wakes for Button A, or 60 s before a schedule."], 180, 9)
    s.head(214, 72, "Code still to write"); s.bullets(214, 65, ["Port to the LilyGO pins; relay on before motion, off after.", "Stop and reverse on high auger current, then retry a set number of times and raise an alert.", "Skip a feed on low battery. Report an empty hopper.", "Hold impeller speed with the sensor; stop above 1,600 rpm, or if no pulses arrive.", "Apply the feeding rules on sheet 23: water temperature, oxygen, daily grams, daylight."], 185, 9)
    return s


def cloud():
    s = Sheet(18); b, a = s.box, s.arrow
    X = [(48, "Feeder", "ESP32-S3"), (138, "4G modem", "SIM7670G"), (238, "Cloud", "Supabase: API, database, checks"), (348, "Phone app", "React, web and mobile")]
    for x, t, d in X: b(x - 32, 248, 64, 20, t, d, t != "Phone app"); s.ax.plot([x, x], [248, 122], color=LINE, lw=1, ls="--")
    msg = [(0, 1, "wake every 15 min, modem on"), (0, 2, "HTTPS: status, stored feed logs, signed with this feeder's key"), (2, 0, "new schedules, queued commands with an expiry time"), (0, 2, "results: done, refused or expired"), (0, 1, "modem off, sleep"),
           (2, 3, "live update, alerts"), (3, 2, "sign in, change a schedule, ask for a feed"), (3, 0, "near the feeder: Bluetooth, as today")]
    for i, (f, t, n) in enumerate(msg):
        y = 238 - i * 14; a([(X[f][0], y), (X[t][0], y)], n, NEW if i < 7 else INK, 1.5, off=(0, 0), size=8.6)
    s.t(16, 114, "Proposed. The cloud side, the 4G code and remote access in the app are not built yet. Your current app talks to the feeder over Bluetooth only.", 9.5, WARN)
    s.head(16, 104, "Data the feeder sends")
    s.table(16, 101, ["Field", "Why"], [["battery V, motor A", "low battery, jam, unplugged motor"], ["feed level, hopper humidity", "refill alert; alert at 60% humidity"], ["feed log: time, duration, result, peak current", "proof of feeding"], ["signal strength, firmware version, uptime", "support"], ["water temperature, oxygen (option)", "feed less or skip a feed"]], [72, 68], 8.6)
    s.head(170, 104, "Alerts"); s.bullets(170, 97, ["Missed or failed feed", "Jam, or motor current out of range", "Low feed, low battery, damp hopper", "Water too cold, too warm or low in oxygen", "No check-in for 45 minutes. The cloud has to raise this one, because the feeder cannot."], 100, 9)
    s.head(286, 104, "Rules"); s.bullets(286, 97, ["Schedules run on the feeder, so feeding does not depend on the network.", "A remote feed command expires. An old one must never start a motor hours later.", "Each feeder has its own key, which can be cancelled. No shared password in the code.",
        "Updates over the air must be signed, and roll back if the new version fails to start.", "Estimated data: 15 to 30 MB a month."], 120, 9)
    return s


def calcs():
    s = Sheet(19); names = {"PELLET_D": "Pellet size, 3 to 8 mm", "PELLET_RHO": "Pellet density, 500 to 800 kg/m\u00b3", "CD": "Air drag factor, 0.5 to 1.1", "MU": "Friction on the blade, 0.2 to 0.5", "TILT_NOW": "Spout tilt, 8 to 16\u00b0",
                            "BULK_NOW": "Feed density, 0.30 to 0.60 kg/L", "FILL": "How full the auger runs, 50 to 90%", "AUGER_DUTY": "Auger 20% slower under load"}
    calc.PELLET_D, calc.TILT_NOW, calc.BULK_NOW = 5, calc.TILT, .45
    far = lambda: calc.throw(calc.blade(1500)[0], calc.PELLET_D, calc.TILT_NOW); grams = lambda: calc.auger()[0] * calc.BULK_NOW * 1000 * calc.auger()[1] / 60 * 5
    for (x, fn, title, unit, fmt), inp in zip(((78, far, "Throw at 1,500 rpm, metres", "m", ".1f"), (282, grams, "Feed from one 5 s run, grams", "g", ".0f")),
                                         (dict(PELLET_D=(3, 8), PELLET_RHO=(500, 800), CD=(1.1, .5), MU=(.2, .5), TILT_NOW=(8, 16)), dict(BULK_NOW=(.30, .60), FILL=(.5, .9), AUGER_DUTY=(.49 * .8, .49)))):
        rows, base = calc.swing(fn, **inp), fn(); a = s.axes(x, 188, 112, 70); a.grid(False)
        for k, (n, lo, hi) in enumerate(rows):
            lo, hi = sorted((lo, hi)); a.barh(-k, hi - lo, left=lo, height=.5, color=S1); span = max(r[2] for r in rows) * .015
            a.text(lo - span, -k, f"{lo:{fmt}}", ha="right", va="center", fontsize=8.5); a.text(hi + span, -k, f"{hi:{fmt}}", ha="left", va="center", fontsize=8.5)
        a.plot([base] * 2, [-len(rows) + .5, .5], color=INK, lw=1); a.text(base, .62, f"base case {base:{fmt}} {unit}", ha="center", fontsize=8.5); a.set_yticks([-k for k in range(len(rows))]); a.set_yticklabels([names[r[0]] for r in rows], color=INK)
        a.set_ylim(-len(rows) + .4, 1); a.set_xlim(min(min(r[1:]) for r in rows) * .85, max(max(r[1:]) for r in rows) * 1.08); a.set_xticks([]); a.spines["bottom"].set_visible(False)
    s.panel(14, 270, "a", "What moves the throw most. One input changed at a time."); s.panel(222, 270, "b", "What moves the feed amount most")
    s.t(14, 178, "Longest bar = measure it first. For the throw that is pellet size, then air drag, which only a throw test shows. For the feed amount, weigh real feeds.", 9.5, SOFT)
    v, rpm = calc.auger()
    d, c, use, wall = calc.hopper(); f1, i1, d1 = calc.battery(True); f2, i2, d2 = calc.battery(False); sp = calc.blade(1500)
    s.head(16, 160, "Worked results")
    s.table(16, 157, ["Subject", "Method", "Result"], [
        ["Hopper", f"drum {d:.0f} L + cone {c:.0f} L, 85% usable", f"{use:.0f} L: {use*.3:.0f}, {use*.45:.0f} or {use*.6:.0f} kg at 0.30, 0.45 or 0.60 kg/L"],
        ["Cone angle", "wall slope against published angle of rest, 27 to 38\u00b0", f"{wall:.0f}\u00b0: should flow when dry"],
        ["Auger", "swept volume x 70% fill x 13.2 rpm", f"{v*1000:.0f} mL a turn, {v*450*rpm/60:.1f} g/s, {v*450*rpm/60*5:.0f} g in 5 s"],
        ["Pellet exit speed", "pellet sliding on a radial blade, friction 0.3", f"{sp[0]:.0f} m/s at 1,500 rpm, {calc.blade(1600)[0]:.0f} at 1,600. The pellet turns {sp[1]:.0f}\u00b0 with the blade first, which sets the inlet position."],
        ["Impeller air load", "power number 2, \u00d8200", f"{calc.fan_w(1500):.0f} W at 1,500 rpm, {calc.fan_w(2000):.0f} W at 2,000 rpm"],
        ["Battery, 4G always on", f"{f1:.1f} + {i1:.1f} Wh a day from 256 Wh, 80% used", f"{d1:.0f} days"], ["Battery, sleeping", f"{f2:.1f} + {i2:.1f} Wh a day, 20 s check every 15 min", f"{d2:.0f} days"], ["Solar, 20 W panel", "3 sun hours a day, 70% reaches the battery", f"{calc.solar():.0f} Wh a day, about {calc.solar()/(f1+i1):.1f} times the 4G always-on use"],
        ["Tipping, not anchored", "drag factor 1.0, about one base rail", f"near {calc.tipping(0):.0f} m/s wind empty, {calc.tipping(57):.0f} m/s full. No safety margin, so anchor it."]], [46, 88, 98], 8.6)
    s.head(262, 160, "What this means")
    s.bullets(262, 153, ["Run at 1,200 to 1,500 rpm. In one study, 6 mm salmon pellets survived hits at 15 m/s, began to chip at 20 and broke up at 30. Your pellets may differ.", "Going from 2,000 to 1,500 rpm costs about 1 to 2 m of throw and cuts the air load by more than half.", "775 motors come in windings from about 2,500 to 21,000 rpm. A 4,000 to 5,000 rpm type should level off near 2,100 rpm on this impeller, even if control fails.",
        "The feeder suits small feeds. At 10 g/s, a 1 kg meal takes about 100 s, so split it into short feeds. That suits the fish: guides advise spreading a meal over 20 to 30 minutes.", "Weigh ten feeds and write down the real grams per second. Do it again when you change feed.",
        "Measure sleep current first. Battery life depends on it more than on the feeding."], 142, 9)
    s.para(16, 34, "All results are estimates with assumed inputs; calc.py holds the method. Throw ignores wind, pellets hitting the housing, and losses in the spout, so expect less. Sources: Khater 2014 (angle of rest, density; doi 10.4172/2157-7110.1000378); MDPI Fishes 6(4):74 (floating pellets 0.23 to 0.43 g/cm\u00b3); NFP 5840-31ZY data sheet.", 385, 8.5, SOFT)
    return s


def overview():
    s = Sheet(2); a = s.ax; k = 24.6; gx, gy = 40, 184          # panel a: 1 mm on the sheet is k mm; gx, gy is the feeder's centre on the ground
    s.panel(14, 272, "a", "Where the pellets should land, to scale")
    a.add_patch(Rectangle((14, 168), 392, gy - 168, fc="#E9E4DA", ec="none", zorder=0)); a.add_patch(Rectangle((gx + 28, 168), 406 - gx - 28, gy - 168, fc=WATER, ec="none", zorder=0)); a.plot([gx + 28, 406], [gy, gy], color="#7FB7C4", lw=1.2)
    X = lambda m: gx + (.23 + m) * 1000 / k                      # metres from the spout
    for d, c, row in ((3, S1, 0), (5, S2, 1), (8, S3, 2)):
        ends = []
        for rpm, ls in ((1200, "--"), (1500, "-")):
            p = calc.throw(calc.blade(rpm)[0], d, path=True); a.plot([X(q[0]) for q in p], [gy + max(q[1], 0) * 1000 / k for q in p], color=c, lw=1.8 if ls == "-" else 1.1, ls=ls, zorder=5); ends.append(p[-1][0])
        y = gy - 3.8 - row * 4.6; a.plot([X(e) for e in ends], [y, y], color=c, lw=5, solid_capstyle="butt", zorder=5); s.t(X(ends[1]) + 2, y, f"{d} mm pellets: {ends[0]:.1f} to {ends[1]:.1f} m", 8.6, va="center")
    View(s, "front", F, -460, 0, .6337, gx - 460 / k, gy, k)
    s.t(X(.1), 260, "Solid line: 1,500 rpm. Dashed: 1,200 rpm.", 9, SOFT); s.t(X(.1), 254, "Sweeping between the two speeds during a feed spreads the pellets along each coloured bar.", 9, SOFT)
    s.t(gx - 24, 176, "bank", 8.6, SOFT); s.t(X(.55), 176, "pond", 8.6, SOFT)
    for m in range(0, 9): a.plot([X(m)] * 2, [168, 169.6], color=SOFT, lw=.7); s.t(X(m), 163.5, f"{m} m" if m else "spout", 8.2, SOFT, ha="center")
    s.t(404, 158, "Still air, no losses in the spout: expect less in practice.", 8.6, WARN, ha="right")
    s.panel(14, 152, "b", "What happens to the feed")
    d, _, use, _ = calc.hopper(); v, rpm = calc.auger(); g = v * .45 * 1000 * rpm / 60
    cut = lambda n, o, h0, v0, ppm, box: Image.open(f"{HERE}/img/{n}.png").convert("RGB").crop((int(o[0] + (box[0] - h0) * ppm), int(o[1] - (box[3] - v0) * ppm), int(o[0] + (box[2] - h0) * ppm), int(o[1] - (box[1] - v0) * ppm)))
    sec = lambda *b: cut("section", (349, 913), -460, 0, .6337, b); bay_ = lambda *b: cut("bay_section", (242, 913), -270, 249, 1.4741, b)
    cards = [("Store", f"{use:.0f} L, about {use*.45:.0f} kg. Lid sensors watch level and damp.", sec(-335, 640, 335, 1310)), ("Meter", f"The auger moves {g:.0f} g/s and stops the feed when it stops.", bay_(-70, 430, 130, 630)),
             ("Confirm", "A light beam sees pellets fall, so an empty hopper or a jam is noticed.", None), ("Throw", "The impeller at 1,200 to 1,500 rpm sends them over the pond.", bay_(-130, 255, 130, 430)), ("Report", "The result goes out over 4G. Schedules still run without it.", None)]
    for i, (t, txt, im) in enumerate(cards):
        x = 14 + i * 79.5; a.add_patch(FancyBboxPatch((x, 90), 74, 57, boxstyle="round,pad=0,rounding_size=2.5", fc=ZONE["control"] if i in (2, 4) else ZONE["plain"], ec="none", zorder=0))
        if im is not None:
            h = 25; w = min(h * im.width / im.height, 48); h = w * im.height / im.width; a.imshow(im, extent=(x + 37 - w / 2, x + 37 + w / 2, 122.5 - h / 2, 122.5 + h / 2), aspect="auto", zorder=1)
        a.add_patch(Circle((x + 6.5, 140.5), 3.2, fc=NEW, ec="none", zorder=8)); s.t(x + 6.5, 140.5, str(i + 1), 9, "white", True, "center", "center"); s.t(x + 12, 139, t, 10.5, bold=True); s.para(x + 4, 104, txt, 67, 8.8)
        if i < 4: a.annotate("", (x + 79.2, 118), (x + 74.3, 118), arrowprops=dict(arrowstyle="-|>", color=INK, lw=1.8, shrinkA=0, shrinkB=0))
    a.set_xlim(0, W); a.set_ylim(0, H); x = 14 + 2 * 79.5 + 37                 # drawn icons: beam across the chute, and radio
    for q in (-8, 8): a.plot([x + q] * 2, [110, 134], color=SOFT, lw=2.2)
    for q, r in ((-3, 131), (2, 127), (-1, 115), (4, 112), (3, 133)): a.add_patch(Circle((x + q, r), 1.1, fc=FEED, ec="none"))
    a.plot([x - 13, x + 13], [121.5] * 2, color=POWER, lw=1.6, ls=(0, (3, 1.5))); [a.add_patch(Rectangle((x + q, 119.5), 5, 4, fc=INK)) for q in (-18, 13)]
    x += 2 * 79.5; a.plot([x - 14, x - 14], [110, 126], color=INK, lw=2.4); a.add_patch(FancyBboxPatch((x + 12, 110), 11, 20, boxstyle="round,pad=0,rounding_size=1.6", fc="white", ec=INK, lw=1.8)); a.add_patch(Rectangle((x + 14, 114), 7, 13, fc=NEW, ec="none"))
    for r in (5, 10, 15): a.add_patch(Arc((x - 14, 126), 2 * r, 2 * r, theta1=-32, theta2=32, color=NEW, lw=1.8))
    s.panel(14, 81, "c", "Example: a 1 kg meal as ten short feeds"); ax = s.axes(26, 34, 168, 38); t, y, xs, ys = 0, 0, [0], [0]
    for i in range(10): xs += [i * 3, i * 3 + 10.2 / 60]; ys += [y, y + g * 10.2]; y += g * 10.2
    ax.plot(xs + [30], ys + [y], color=FEED, lw=2); ax.set(xlim=(0, 30), ylim=(0, 1100), yticks=(0, 500, 1000), xticks=range(0, 31, 5), xlabel="minutes"); ax.set_yticklabels(["0", "500 g", "1 kg"])
    s.t(192, 81, "10 s on, about 3 min rest", 8.8, SOFT, ha="right")
    s.panel(214, 81, "d", "Energy in a day, Wh"); ax = s.axes(268, 34, 122, 40); ax.grid(False); on, off = sum(calc.battery(True)[:2]), sum(calc.battery(False)[:2])
    for i, (n, e, c) in enumerate((("Solar, 3 sun hours", calc.solar(), S3), ("Used, 4G always on", on, POWER), ("Used, sleeping between checks", off, POWER))):
        ax.barh(-i, e, height=.5, color=c); ax.text(e + .8, -i, f"{e:.1f}" if e < 10 else f"{e:.0f}", va="center", fontsize=9.5)
    ax.set(yticks=(0, -1, -2), xticks=(), xlim=(0, 48)); ax.set_yticklabels(["Solar, 3 sun hours", "Used, 4G always on", "Used, sleeping\nbetween checks"], color=INK); ax.spines["bottom"].set_visible(False)
    return s


def limits():
    s = Sheet(20); s.t(14, 274, "All are calculated from assumed inputs; none is measured.", 10, SOFT)
    at = [(26 + c * 136, 168 - r * 122) for r in range(2) for c in range(3)]; A = [s.axes(x, y, 92, 76) for x, y in at]
    for (x, y), l, t, sub in zip(at, "abcdef", ("Throw distance, m", "Pellet speed leaving the impeller, m/s", "Feed delivered, g", "Battery charge without enough sun, Wh", "Hottest battery temperature, \u00b0C", "Wind that could tip it, not anchored, km/h"),
                                 ("Longer for large pellets", "At 1,500 rpm, just under the speed where chips were seen", "Dense feed gives twice as much in the same time", "4G always on, by sun hours a day", "Clear day, light wind, no shade", "The empty feeder is the worst case")):
        s.panel(x - 12, y + 90, l, t); s.t(x - 6, y + 84, sub, 8.8, SOFT)
    a = A[0]; rs = list(range(1000, 2001, 100)); a.axvspan(calc.RPM_LOW, calc.RPM_RUN, color=ZONE["control"], zorder=0); a.text(1350, .35, "working range", ha="center", fontsize=8.5, color=SOFT)
    for d, c in ((3, S1), (5, S2), (8, S3)): y = [calc.throw(calc.blade(r)[0], d) for r in rs]; a.plot(rs, y, color=c, lw=2); a.text(2020, y[-1], f"{d} mm", va="center", fontsize=9)
    a.set(xlim=(1000, 2000), ylim=(0, 11), xlabel="impeller speed, rpm", xticks=(1000, 1200, 1500, 2000))
    a = A[1]; a.axhspan(0, 15, color="#E6F3F1", zorder=0); a.axhspan(15, 20, color="#FBE9C6", zorder=0); a.axhspan(20, 32, color="#F6CDBB", zorder=0); a.grid(False); y = [calc.blade(r)[0] for r in rs]; a.plot(rs, y, color=INK, lw=2)
    for v, n in ((12.6, "no fractures seen up to 15"), (17, "between the test points"), (28.5, "chipping from 20, broken up at 30")): a.text(1980, v if v > 20 else v - (4 if v < 15 else 0), n, ha="right", fontsize=8.5)
    for r in (1500, 1600): v = calc.blade(r)[0]; a.plot(r, v, "o", ms=8, color=INK, mec="white", mew=1.5); a.annotate({1500: "working speed", 1600: "speed limit"}[r] + f": {v:.0f}", (r, v), (r - 90 - (r == 1500) * 0, v + 1.0 + (r == 1600) * 2.2), ha="right", va="center", fontsize=8.8, arrowprops=dict(arrowstyle="-", color=INK, lw=.7, shrinkB=5))
    a.set(xlim=(1000, 2000), ylim=(8, 32), xlabel="impeller speed, rpm; bands from tests on 6 mm salmon pellets", xticks=(1000, 1200, 1500, 2000))
    a = A[2]; v, rpm = calc.auger()
    for (n, bk), c in zip(calc.BULK.items(), (S1, S2, S3)): e = v * bk * 1000 * rpm; a.plot([0, 60], [0, e], color=c, lw=2); a.text(61, e, f"{n}\n{bk:.2f} kg/L", va="center", fontsize=8.8)
    a.axvline(60, color=INK, lw=1, ls="--"); a.text(58.5, 40, "firmware limit 60 s", ha="right", fontsize=8.5, color=SOFT); a.set(xlim=(0, 60), ylim=(0, 850), xlabel="feeding time, s", xticks=range(0, 61, 15))
    a = A[3]; use = sum(calc.battery(True)[:2]); cap = calc.BATT_WH * calc.BATT_USE; even = use / (calc.PANEL_W * calc.CHARGE_EFF)
    for h, c in ((0, "#0D3B66"), (.5, "#2F6DB5"), (1, "#86B0DC")):
        net = use - h * calc.PANEL_W * calc.CHARGE_EFF; end = min(30, cap / net); a.plot([0, end], [cap, cap - net * end], color=c, lw=2)
        lab = f"{h:g} h sun" if h else "no sun"; q = 60 if h else 40                 # label beside its own line
        if end > 29: a.text(30.5, cap - net * end, lab, fontsize=8.8, va="center")
        else: a.text((cap - q) / net + (.6 if h else -.6), q, lab, fontsize=8.8, va="center", ha="left" if h else "right")
    a.text(15, 214, f"About {even*60:.0f} minutes of full sun a day should break even", ha="center", fontsize=8.8); a.set(xlim=(0, 30), ylim=(0, 230), xlabel="days", xticks=range(0, 31, 5), yticks=(0, 100, 200))
    a = A[4]; hs = list(range(20, 46, 5)); a.axhspan(45, 75, color="#F6CDBB", zorder=0); a.text(20.5, 71, "too hot to charge (above 45 \u00b0C)", fontsize=8.5)
    for p, c in (("bare steel", POWER), ("white paint", S1)): y = [calc.heat(p, h) for h in hs]; a.plot(hs, y, color=c, lw=2); a.text(45.5, y[-1], p.replace(" ", "\n"), va="center", fontsize=8.8)
    a.set(xlim=(20, 45), ylim=(20, 75), xlabel="highest outdoor temperature of the day, \u00b0C")
    a = A[5]; kg = list(range(0, 61, 5))
    for cd, c in ((1.0, S1), (1.3, POWER)): y = [calc.tipping(q) * 3.6 / math.sqrt(cd) for q in kg]; a.plot(kg, y, color=c, lw=2); a.text(61, y[-1], f"drag {cd}", va="center", fontsize=8.8)
    a.set(xlim=(0, 60), ylim=(0, 170), xlabel="feed in the hopper, kg"); a.text(30, 12, "No safety margin included: anchor it", ha="center", fontsize=8.8, color=WARN)
    return s


def risks():
    s = Sheet(21); s.t(14, 274, "Ratings are engineering judgement, not measured. The measures are meant to lower the risk; none has been tested.", 10, SOFT)
    R = [["Hand reaches the spinning impeller through the spout", "Serious injury", "High", "230 mm spout with two guard bars; cover held by screws; 1,600 rpm limit", "Measure the reach from bars to blades against ISO 13857, with children in mind; warning label"],
         ["Motor starts by schedule or phone during service", "Serious injury", "High", "SW1 OFF removes all power; relay open when idle; hatch and lid switches cut the relay", "Test both switches monthly; written SW1 OFF rule on the hatch"],
         ["Finger in the auger or hopper outlet", "Serious injury", "Medium", "Lid switch; screwed grid, 30 mm openings, 190 mm above the auger", "Check the grid cannot be lifted out by hand"],
         ["Impeller breaks or works loose at speed", "Flying parts", "High", "Housing all round; speed measured and limited", "Balance it, clamp hub, spin test in a guarded place at 1.2 times working speed"],
         ["Battery or wiring short, or overcharge", "Fire", "High", "LiFePO4 pack with protection board; F1 and F4 at the battery, F2, F3; 14.2 V charger", "Check wire ratings; no charging below 0 \u00b0C"],
         ["Mains charger or supply near water", "Electric shock", "High", "Feeder itself runs below 17 V DC", "Mains unit indoors or in a rated enclosure, on a residual current device, fitted by an electrician"],
         ["Feeder tips in wind, or someone climbs it", "Crush injury", "Medium", "Wide base, four anchor plates", "Stakes or concrete to suit the soil; no-climb label"],
         ["Overfeeding: code fault, or repeated commands", "Fish loss, bad water", "High", "60 s limit; lower impeller speed keeps pellets whole; motors are meant to stop if the control cable is pulled", "Daily gram limit, oxygen and temperature rules on the feeder; commands expire"],
         ["Feed jam or damp feed bridging in the cone", "Missed feed", "High", "47\u00b0 cone, auger reverse, pellet beam", "Current-based jam code; a gentle vibrator if tests show bridging"],
         ["Damp air reaches the auger; mould", "Fish health", "High", "Sheltered spout, floor drains, outlet flap, hopper humidity sensor", "Hold two weeks of feed at most; discard damp or musty feed; clean weekly"],
         ["Rain enters the bay", "Electronics fail", "Medium", "Hood, sealed seam, second sealed box, drains", "Hose test on sheet 22 before fitting electronics"],
         ["Heat in the closed bay", "Battery ages, faults", "High", "Shade of the hopper, floor air holes", "Estimate on sheet 20: bare steel passes 45 \u00b0C on hot, clear days. Paint it white, and stop charging when the battery is hot"],
         ["4G or cloud outage", "No remote view", "Medium", "Schedules run on the feeder", "Store logs and send later; cloud alert when silent"],
         ["Rats, birds or insects", "Feed loss, chewed cable", "Medium", "Mesh on drains, closed lid", "Lid latch; cable in conduit"],
         ["A door switch sticks closed", "Protection lost, unnoticed", "Medium", "Two separate switches, wired in series", "Monthly test. This is a simple backup, not a certified safety circuit"]]
    s.table(14, 268, ["What could go wrong", "Result", "Risk now", "In this design", "Do before use"], R, [92, 42, 22, 104, 132], 9.8, 2.1)
    s.para(14, 34, "Not covered: local rules for machines, food or water, and structural approval. Have a qualified person review the electrical work, the guarding and the anchoring before anyone uses the feeder.", 385, 9.5, WARN)
    return s


def tests():
    s = Sheet(22); s.t(14, 274, "Finish the electrical steps on sheet 14 first. Write the result beside each test.", 10, SOFT)
    T = [["1", "Hose test, no electronics inside", "10 min of spray from above and all sides, paper towel in bay and box", "No water in the box; bay floor drains dry"], ["2", "Frame load", "Empty stand and hopper, then 60 kg of bagged feed, 24 h, nobody underneath", "No bend, cracked weld or sinking"],
         ["3", "Impeller speed", "Guarded, optical tachometer, no feed, duty 10% upward", "Sensor within 5% of the tachometer; trips above 1,600 rpm"], ["4", "Vibration", "Run at working speed for 5 min", "No loose bolts, no walking"], ["5", "Feed rate", "Weigh 10 feeds of 5 s each", "Spread within 15% of the average"],
         ["6", "Throw", "Cloth on the ground, calm air, nobody in front", "Even spread, none on the bank"], ["7", "Pellet damage", "Catch 200 g in a soft net at 1,200 and 1,500 rpm, sieve and weigh the bits", "Under 1% broken, or slow down"], ["8", "Empty hopper", "Run a feed with no pellets", "Reported as no feed"], ["9", "Jam", "Power off, block the auger with a wooden stick, power on, feed", "Motor stops, reverses, then alerts"],
         ["10", "Control cable pulled", "Pull it during a feed", "Relay opens, both motors stop"], ["11", "Hatch and lid switches", "Open each one alone during a feed", "Relay opens, both motors stop"], ["12", "Network loss", "Remove the SIM for 24 h with schedules set", "All feeds happen; logs arrive later"], ["13", "Old command", "Queue a feed with the feeder offline past its expiry", "It does not run"],
         ["14", "Battery and solar", "Measure sleep current; run a week with the panel covered", "Matches the estimate, or resize"], ["15", "Outlet flap", "Feed at the lowest rate, then hang a humidity logger in the hopper for a week", "Opens freely; stays under 60%"], ["16", "Two-week trial", "At the pond, watched daily", "No missed feed, no water, no mould"]]
    y = s.table(14, 268, ["#", "Test", "How", "Pass", "Result"], T, [10, 48, 112, 82, 38], 9.6, 2.1)
    s.head(316, 266, "Maintenance"); y2 = s.para(316, 259, "Before each job: SW1 to OFF, unplug J1, and wait for the impeller to stop.", 92, 9, WARN) - 3
    for h, it in (("Daily", ["Look at the feed log and the fish. Did they eat it all?"]), ("Weekly", ["Take off the thrower cover. Brush out dust and old feed.", "Check for damp or mould at the auger outlet.", "Wipe the lid sensor window."]),
                  ("Monthly", ["Empty the hopper and wash with clean water. Dry it fully.", "Check bolts, stakes, hatch gasket, drains and mesh. Repeat test 11.", "Look inside the electronics box for water or corrosion."]), ("Yearly", ["Replace gaskets and vent. Check the impeller for cracks.", "Test battery capacity. Repeat tests 1, 3, 5 and 10."])):
        s.head(316, y2, h, 9.5); y2 = s.bullets(316, y2 - 5.5, it, 92, 9) - 2.5
    s.head(14, y - 9, "Feeding is a fish health decision")
    s.para(14, y - 15, "Set the daily grams from the feed maker's table for your species, fish weight and water temperature. Start low and watch for leftovers after about 10 minutes. Stop feeding when oxygen is low. Sheet 23 has starting rules for temperature and oxygen.", 285, 9.5)
    return s


def research():
    s = Sheet(23); s.t(14, 274, "Findings come from the numbered sources. The design decisions are our reading of them, and none has been tested on this feeder.", 10, SOFT)
    R = [["Pellet damage", "6 mm salmon pellets: no fracture at 15 m/s, chipping from 20, broken up at 30 [1]. Damage rises with speed [2].", "Impeller slowed from 2,000 to 1,500 rpm, 1,600 at most; speed sensor and a slow-wound motor."],
         ["Spread", "Rotor spreaders on sea cages fed unevenly and covered 18 to 80% of the surface. Changing speed moved where pellets landed [3, 4].", "Sweep 1,200 to 1,500 rpm during each feed."],
         ["Feed storage", "Four weeks at 25 \u00b0C and over 60% humidity raised feed moisture and let the mould toxin ochratoxin A form [5].", "Humidity sensor, outlet flap, alert at 60%, two weeks of feed at most."],
         ["Meal length", "Extension guides: spread a meal over 20 to 30 minutes, avoid night feeding; oxygen demand peaks 6 to 12 h after a meal [6, 7].", "Keep the slow 10 g/s auger. Short feeds with rests, in daylight."],
         ["Feeding less often", "Tilapia fed on alternate days in fertilised ponds grew as well as daily-fed fish, with 76% better feed efficiency [8]. Small tilapia at 30 \u00b0C grew best on two meals a day [9].", "Schedules allow any day and two or more meals. The keeper decides."],
         ["Guarding", "ISO 13857 (age 14 and up): slots 12 to 20 mm need 120 mm reach distance; square openings 20 to 30 mm need 120 mm [10].", "Spout slots 15 mm; grid 30 mm squares, about 190 mm above the auger. Children need the standard's stricter table."],
         ["Battery", "12.8 V 20 Ah LiFePO4 packs: over 2,000 cycles, 20 A continuous, charge at 0 to 45 \u00b0C [11].", "Replaces the 18650 pack. About 7 times the energy, charged by solar."],
         ["Motor driver", "The HC-160A S2 takes 9 to 30 V and shuts off below 9 V or above 98% duty [12].", "12 V motor converter removed: fewer parts and no live heatsinks."],
         ["Controller", "The S3 and \"S3 Standard\" boards have different pin maps; the modem needs a stiff 5 V supply [13].", "Order the S3. 5.1 V rail, tested under load."]]
    y = s.table(14, 268, ["Subject", "What the source says", "What we changed"], R, [34, 128, 92], 8.8, 1.9)
    s.head(280, 266, "Starting feeding rules")
    s.table(280, 263, ["Water", "Feeder does"], [["Oxygen under 3 mg/L", "skip the feed, send an alert"], ["Oxygen 3 to 5 mg/L", "half the feed"], ["Under 10 \u00b0C", "stop"], ["10 to 16 \u00b0C", "about a quarter"], ["16 to 21 \u00b0C", "about two thirds"], ["21 to 32 \u00b0C", "full feed"], ["Over 32 \u00b0C", "about a quarter, or stop"], ["No reading", "keep the last safe amount, send an alert"]], [48, 76], 8.8, 1.7)
    s.para(280, 186, "Temperatures suit warm-water pond fish and follow a catfish guide [6]; oxygen limits follow a tilapia guide [14]. Tilapia slow down sooner: use less below 20 \u00b0C. Trout and koi need other numbers. Ask a fish health adviser.", 124, 9, WARN)
    s.head(280, 160, "Still unknown")
    s.bullets(280, 153, ["How your own pellets break, and how far they really fly.", "Whether the flap keeps enough damp out, and whether a slow feed opens it cleanly.", "Which winding your 775 motor has. Read its label or measure its no-load speed.", "Your fish, pond size and weather: these set the real feed amount and panel size."], 124, 9)
    ax = s.axes(20, 33, 384, 25); s.panel(14, 65, "a", "Share of the normal meal, by water temperature (starting rule above)")
    for x0, x1, p, lab in ((4, 10, 0, "stop"), (10, 16, 25, "a quarter"), (16, 21, 67, "two thirds"), (21, 32, 100, "full feed"), (32, 36, 25, "a quarter, or stop")):
        ax.bar((x0 + x1) / 2, p, x1 - x0 - .08, color=S3); ax.text((x0 + x1) / 2, p + 4, lab, ha="center", fontsize=8.5)
    ax.set(xlim=(4, 36), ylim=(0, 125), xticks=(4, 10, 16, 21, 32, 36), yticks=()); ax.set_xticklabels([f"{t} \u00b0C" for t in (4, 10, 16, 21, 32, 36)])
    y = 104; s.head(14, y, "Sources")
    L = ["1  Aarseth et al. 2006, Aquacultural Engineering, S0144860905000798", "2  Aarseth 2004, doi 10.1016/j.biosystemseng.2004.06.008", "3  Oehme et al. 2012, doi 10.1016/j.aquaeng.2012.07.001", "4  Feed spreader field report 2011, hdl 11250/2504602",
         "5  Pietsch et al. 2020, doi 10.3390/toxins12030171 (PubMed 32164387)", "6  Wurts, Kentucky State University, WKY-212", "7  Southern Regional Aquaculture Center, publication 181", "8  Salger et al. 2020, doi 10.1371/journal.pone.0236100 (PubMed 32702020)",
         "9  Hamed et al. 2024, doi 10.1186/s12917-024-04366-4 (PubMed 39558328)", "10  ISO 13857:2019 table 4, read through two guard makers' guides", "11  V-LFP-12-20 and similar battery data sheets", "12  HC-160A S2 seller's data", "13  LilyGO wiki and GitHub pin files", "14  Riche and Garling 2003, NCRAC fact sheet 114", "15  Figure style: daydayup-xq/cns-paper-figure-gallery"]
    for i, n in enumerate(L): s.t(14 + 133 * (i // 5), y - 7 - (i % 5) * 5.2, n, 8.6)
    return s


if __name__ == "__main__":
    made = {1: cover, 2: overview, 3: blocks, 4: ga, 5: section, 6: bay, 7: bom, 8: fab, 9: power, 15: board, 17: control, 18: cloud, 19: calcs, 20: limits, 21: risks, 22: tests, 23: research}
    checks = open(f"{HERE}/../interface-board/checks.txt").read().strip().split("\n")
    tmp = OUT + ".tmp"
    with PdfPages(tmp) as pdf:
        for n in range(1, len(SHEETS) + 1):
            sh = made[n]() if n in made else Sheet(n)
            if n in (10, 11, 12): sh.t(W - 45, 283.5, "The full circuit of the feeder, drawn for wiring", 9, SOFT, ha="right")
            if n == 16:
                sh.zone(322, 62, 84, 62, "control", checks[0].replace("HAGIS interface board rev C, checked", "Checked"))
                yy = 112
                for ln in checks[1:]: sh.t(326, yy, ln[:4], 8.8, S3 if ln[:4] == "PASS" else WARN, True); yy = sh.para(337, yy, ln[4:].strip(), 66, 8.8) - 1.5
                sh.para(326, yy - 1, "5 V copper at 3 A: at most 2.7 A per mm of width, 10 mV lost. Below the 3.7 A/mm watch level. Calculated for 35 \u00b5m copper, not measured.", 77, 8.8)
            pdf.savefig(sh.fig, dpi=200); plt.close(sh.fig)
    out = pymupdf.open(tmp); mm = 72 / 25.4 * out[0].rect.width / (W * 72 / 25.4)
    for n, (f, i, (l, t, r, b)) in INSERT.items():                          # drawings from other files, inside the same frame
        d = pymupdf.open(f"{HERE}/../{f}"); R = d[i].rect; clip = pymupdf.Rect(R.width * l, R.height * t, R.width * r, R.height * b)
        right = 318 if n == 16 else W - 10
        out[n - 1].show_pdf_page(pymupdf.Rect(10 * mm, (H - 279) * mm, right * mm, (H - 21.5) * mm), d, i, clip=clip)
    out.set_toc([[1, f"{i+1}. {n}", i + 1] for i, n in enumerate(SHEETS)]); out.set_metadata({"title": "HAGIS pond feeder engineering pack"})
    out.save(OUT, garbage=4, deflate=True); os.remove(tmp); print(len(out), "sheets", os.path.getsize(OUT) // 1024, "KB")
