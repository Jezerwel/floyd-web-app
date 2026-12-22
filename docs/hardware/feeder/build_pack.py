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
from matplotlib.patches import Circle, Ellipse, FancyBboxPatch, Rectangle, Wedge
from matplotlib.textpath import TextPath
from PIL import Image
import calc
from flat_patterns import PARTS, C as CONE

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = f"{HERE}/hagis-engineering-pack.pdf"
INK, SOFT, LINE, FILL, NEW, WARN = "#191919", "#666666", "#9aa0a6", "#f3f4f6", "#1d5fa8", "#b23b00"
S1, S2, S3 = "#257de0", "#f47230", "#00b894"
plt.rcParams.update({"font.family": "Inter", "pdf.fonttype": 3, "text.color": INK, "axes.edgecolor": LINE, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": SOFT})
W, H, REV, DATE = 420, 297.8, "P1", "2026-12-22"
SHEETS = ["Cover and design basis", "System block diagram", "General arrangement", "Section: how feed moves and how rain stays out", "Equipment bay and electronics box",
          "Parts list and assembly order", "Fabrication: cut list and flat patterns", "Power distribution",
          "Schematic 1 of 3: power", "Schematic 2 of 3: controller, 4G and sensors", "Schematic 3 of 3: motor drive", "Electronics layout and wiring table", "First power-up",
          "Interface board and pin list", "Control sequence and timing", "Data flow and cloud", "Calculations", "Risk review", "Test, commissioning and maintenance"]
INSERT = {9: ("hagis-4g-schematic.pdf", 0), 10: ("hagis-4g-schematic.pdf", 1), 11: ("hagis-4g-schematic.pdf", 2), 12: ("hagis-4g-setup.pdf", 0), 13: ("hagis-4g-setup.pdf", 1)}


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


class Sheet:
    def __init__(self, n):
        self.fig = plt.figure(figsize=(16.5, 11.7))
        self.ax = a = self.fig.add_axes([0, 0, 1, 1]); a.set_xlim(0, W); a.set_ylim(0, H); a.axis("off")
        a.add_patch(Rectangle((8, 8), W - 16, H - 16, fill=False, ec=INK, lw=1.2))
        a.plot([8, W - 8], [20, 20], color=INK, lw=1)
        self.t(12, 14, "HAGIS pond feeder", 10, bold=True, va="center"); self.t(60, 14, SHEETS[n - 1], 10, va="center")
        self.t(W - 12, 14, f"PROPOSED, not built  |  Rev {REV}  |  {DATE}  |  Sheet {n} of {len(SHEETS)}", 9, SOFT, ha="right", va="center")
        self.t(14, 283, SHEETS[n - 1], 17, bold=True)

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
                for k, ln in enumerate(lines): self.t(cx + pad, y - pad - lh * (k + 0.75), ln, size, bold=r == 0)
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
        ["Empty weight", "about 73 kg", "3D model volumes and material densities"],
        ["Feed held", f"{use:.0f} L, about {use*.45:.0f} kg", "85% full, floating pellets at 0.45 kg/L"],
        ["Feed rate", f"{g:.0f} g/s; default 5 s feed = {g*5:.0f} g", "Auger at default 49% duty, 70% full"],
        ["Throw", "about 5 to 10 m at 2,000 rpm", "3 to 8 mm pellets, still air, no losses in the spout"],
        ["Battery life", "about 2 days with 4G always on, 3 weeks asleep", "37 Wh pack, 4 feeds a day"],
        ["Supply", "4S Li-ion pack, or 15 to 16.8 V DC", "Schematic 1"]], [30, 68, 122], 8.6)
    s.head(186, 195, "What changed from your feeder")
    y = s.bullets(186, 189, [
        "The electronics box, motors and wiring now sit in a covered bay under the hopper cone. The box itself is a separate gasketed enclosure inside that bay.",
        "One-piece conical lid with a 40 mm skirt, a drip hood over the service hatch, and a spout sheltered under the bay floor.",
        "The hatch is plastic, so Bluetooth and Wi-Fi can pass. The 4G antenna is outside, because the steel would block it.",
        "The thrower tilts up 12 degrees. It has a long spout with guard bars, and a cover that comes off for cleaning.",
        "New sensing: feed level, pellets actually leaving the auger, battery voltage and motor current."], 220, 9)
    s.head(186, y - 3, "Please confirm these before building")
    s.bullets(186, y - 9, ["Real hopper and frame sizes; motor and driver body sizes.", "Pellet size, pond size and weight of fish: these set the throw and the daily feed.",
        "Country and mobile carrier (4G bands), and whether Wi-Fi reaches the pond.", "Voltage of your external supply, and the rating of switch SW1."], 220, 9)
    s.head(186, 108, "Sheets")
    for i, n in enumerate(SHEETS): s.t(186 + 112 * (i // 10), 101 - (i % 10) * 7, f"{i+1:>2}   {n}", 9)
    return s


def blocks():
    s = Sheet(2); b, a = s.box, s.arrow
    s.ax.add_patch(Rectangle((112, 62), 176, 200, fill=False, ec=SOFT, lw=1, ls="--")); s.t(115, 256, "Electronics box, inside the equipment bay", 9, SOFT)
    b(18, 205, 62, 26, "Battery pack BT1", "4S 18650, 14.4 V nominal"); b(18, 165, 62, 26, "External supply J1", "15 to 16.8 V DC, optional")
    b(122, 185, 40, 30, "SW1 and fuses", "F1 20 A, F2 15 A"); b(174, 185, 42, 30, "Current sensor", "INA226 and shunt", True); b(236, 220, 44, 26, "Relay K1", "closed only while feeding", True)
    b(236, 175, 44, 26, "U2 motor buck", "12.0 V, 15 A limit"); b(236, 128, 44, 30, "U7 motor driver", "HC-160A S2, two channels"); b(174, 145, 42, 24, "U3 logic buck", "5 V, 3 A, fused F3", True)
    b(122, 72, 42, 48, "U4 LilyGO", "ESP32-S3 with 4G, Bluetooth and Wi-Fi", True); b(180, 72, 48, 48, "Interface board", "Optocouplers, relay driver, sensor sockets", True)
    b(334, 170, 66, 24, "M1 thrower motor", "RS-775, throws the pellets"); b(334, 128, 66, 24, "M2 auger gearmotor", "5840-31ZY, 27 rpm, meters the feed")
    b(334, 86, 66, 24, "Pellet beam", "Did feed really leave the auger?", True); b(334, 48, 66, 24, "Feed level sensor", "VL53L1X in the hopper lid", True); b(236, 72, 44, 24, "Button A", "Feed now, and wake")
    b(18, 118, 62, 24, "4G antenna", "Outside the steel, on the drum", True); b(18, 78, 62, 24, "Phone nearby", "Bluetooth, through the plastic hatch"); b(18, 34, 62, 28, "Cloud and phone app", "History, alerts, remote schedules", True)
    a([(80, 218), (101, 218), (101, 205), (122, 205)], color=WARN, lw=2.4)
    a([(80, 178), (101, 178), (101, 194), (122, 194)], color=WARN, lw=2.4); a([(162, 200), (174, 200)], color=WARN, lw=2.4)
    a([(216, 206), (226, 206), (226, 233), (236, 233)], color=WARN, lw=2.4); a([(258, 220), (258, 201)], color=WARN, lw=2.4); a([(258, 175), (258, 158)], "12 V", WARN, 2.4)
    a([(195, 185), (195, 169)], "14.4 V", WARN, 1.6); a([(195, 145), (195, 120)], "5 V", WARN, 1.6); a([(280, 150), (310, 150), (310, 182), (334, 182)], color=WARN, lw=2); a([(280, 140), (334, 140)], color=WARN, lw=2)
    a([(164, 90), (180, 90)], both=True); a([(228, 112), (258, 112), (258, 128)], "direction, PWM", at=0, off=(1, 0)); a([(236, 84), (228, 84)])
    a([(334, 98), (300, 98), (300, 103), (228, 103)]); a([(334, 60), (204, 60), (204, 72)], "I\u00b2C", at=0)
    a([(122, 108), (100, 108), (100, 130), (80, 130)], color=NEW); a([(80, 90), (122, 90)], "Bluetooth", NEW, both=True)
    a([(18, 130), (13, 130), (13, 48), (18, 48)], "4G", NEW, at=1, dash=True)
    s.t(112, 46, "Blue boxes: new. Grey boxes: parts you have. Orange lines: power. Black: signals. Blue lines: radio.", 9, SOFT)
    s.para(112, 40, "The controller runs schedules on its own, so feeding is meant to carry on when 4G or the cloud is down. The relay removes motor power whenever no feed is running. The 4G, sensor and relay code is not written yet: today's firmware runs on the SuperMini board with Bluetooth only.", 285, 9)
    return s


F = (349, 48, 932, 913)
def ga():
    s = Sheet(3); k = 8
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
        "Keep about 1 m clear behind the hatch to lift it away and open the box.", "Top edge of the drum is about 1.3 m up. A bag of pellets is heavy: use a firm step or split the bag."], 104, 9)
    return s


def section():
    s = Sheet(4); v = View(s, "section", (349, 59, 932, 913), -460, 0, .6337, 122, 34, 5.65); p = v.pt
    s.t(204, 274, "Cut through the middle, pond to the right, about 1:5.6", 9, SOFT, ha="center")
    s.head(16, 266, "Rain and damp"); s.head(290, 266, "Feed path")
    left = [((-318, 1282), "One-piece lid. Its 40 mm skirt hangs outside the drum, so there is no seam above the feed. Add a gasket under the rim."),
            ((-240, 834), "Bay top closes against the cone. This is the main rain seam: use an angle ring, sealant and rivets."), ((-262, 712), "Drip hood sheds water past the hatch."),
            ((-246, 560), "Lift-off plastic hatch with a foam gasket and four latches."), ((-150, 545), "Electronics box: a second sealed layer, with glands on its side and a vent."),
            ((-200, 381), "Bay floor: 24 small drains, with insect mesh, let water out and air in."), ((-88, 262), "Thrower cover: three drain holes at its low side.")]
    right = [((150, 1100), "Hopper: 128 L usable. Pellets: 38 to 77 kg, depending on their density."), ((150, 770), f"Cone wall at {calc.hopper()[3]:.0f} degrees. Published pellets rest at 27 to 38 degrees, so they should slide. Damp feed may still bridge."),
             ((0, 540), "Auger: \u00d862 flight, 50 pitch. It meters the feed and blocks free flow when stopped."), ((-45, 420), "Drop chute, with the pellet beam across its top. It sits in front of this cut; sheet 5 shows its lower end."),
             ((-12, 385), "Thrower motor, dry inside the bay."), ((60, 320), "Six-blade impeller, \u00d8200. Keep it near 2,000 rpm."), ((228, 345), "Guarded spout, tilted up 12 degrees, under the shelter of the bay floor. It sits in front of this cut; sheet 3 shows it.")]
    for i, (q, n) in enumerate(left): s.callout(p(*q), i + 1, (112, 252 - i * 28), n, 90, left=True)
    for i, (q, n) in enumerate(right): s.callout(p(*q), i + 8, (293, 252 - i * 28), n, 100)
    s.para(16, 47, "Weak point: humid pond air can still reach the auger through the spout. Do not leave feed in the auger for long. Run it empty before long stops, and consider a light flap on the spout.", 100, 9, WARN)
    return s


def bay():
    s = Sheet(5); crop = (242, 48, 1038, 913); k = 3.7
    o = View(s, "open", crop, -270, 249, 1.4741, 18, 88, k); c = View(s, "bay_section", crop, -270, 249, 1.4741, 200, 88, k)
    s.t(91, 256, "Bank view, hatch and box lid removed", 10, bold=True, ha="center"); s.t(273, 256, "Side section, pond to the right", 10, bold=True, ha="center")
    p, q = o.pt, c.pt
    s.dim(p(-184, 402), p(184, 402), "368 opening", 82); s.dim(q(-240, 382), q(240, 382), "\u00d8480 inside", 82)
    s.dim(q(240, 382), q(240, 836), "454", 352, True); s.dim(q(120, 250), q(240, 382), "132", 352, True)
    s.t(355, 220, "Key", 11, bold=True)
    items = [(p(-109, 590), "4G controller board"), (p(0, 590), "Interface board"), (p(100, 560), "Motor driver"), (p(-85, 480), "Battery pack"), (p(98, 470), "Motor buck: live heatsinks"),
             (p(-20, 425), "Switches, supply socket"), (p(150, 560), "Cable glands"), (q(-60, 670), "Two box rails, M5"), (q(35, 540), "Auger tube and screw"), (q(-15, 380), "Thrower motor"), (q(-70, 330), "Pellet inlet"), (q(60, 290), "Impeller")]
    for i, (tip, n) in enumerate(items):
        s.ax.add_patch(Circle(tip, 2.7, fc=NEW, ec="white", lw=.8, zorder=8)); s.t(*tip, str(i + 1), 7.5, "white", True, "center", "center"); s.t(355, 212 - i * 6.3, f"{i+1:>2}  {n}", 8.6)
    s.head(16, 68, "Fitting rules")
    s.bullets(16, 61, ["Remove the hatch before you open the box lid. With the hatch on, the lid hits it after about 8 degrees.", "The box lid then opens sideways to 105 degrees, out through the opening.",
                       "Bench-build and test the box, then hang it on the two rails with four M5 screws.", "Every cable drops below its gland before it rises, so water drips off the loop."], 190, 9)
    s.head(214, 68, "Before you put hands inside"); s.bullets(214, 61, ["Turn SW1 to OFF and unplug J1. A schedule or a phone can start the motors at any time.",
        "Wait for the impeller to stop. There is no hatch switch in this design. Adding one that cuts motor power is recommended.", "The motor buck's heatsinks are live."], 185, 9)
    return s


def bom():
    s = Sheet(6)
    mech = [["1", "Stand, welded", "1", "45x45x3 steel tube, coated", "make"], ["2", "Hopper drum, cone and flange", "1", "304 stainless, 1.5 mm", "make or reuse"], ["3", "Hopper lid with hinge", "1", "304 stainless, 1.5 mm", "make"],
            ["4", "Equipment bay shell and hood", "1", "304 stainless, 1.5 mm", "make"], ["5", "Bay floor", "1", "304 stainless, 2 mm", "laser"], ["6", "Service hatch", "1", "ASA plastic, 5 mm", "form"], ["7", "Box rails", "2", "304 stainless, 30x5", "make"],
            ["8", "Auger tube with flanges", "1", "\u00d870 x 2 stainless tube", "make"], ["9", "Auger screw", "1", "\u00d862, 50 pitch, stainless", "make or reuse"], ["10", "Drop chute", "1", "PETG, \u00d848 inside", "print"],
            ["11", "Thrower housing", "1", "PETG, or stainless", "print or weld"], ["12", "Thrower cover", "1", "304 stainless, 3 mm", "laser"], ["13", "Impeller, balanced", "1", "PA12, \u00d8200, 6 blades", "print"],
            ["14", "Bolts M5 and M10, stainless", "set", "lock nuts throughout", "buy"], ["15", "EPDM gasket, sealant, mesh", "set", "neutral-cure sealant", "buy"], ["16", "Latches", "4", "stainless quarter-turn", "buy"], ["17", "Ground stakes", "4", "\u00d814, length to suit soil", "buy"]]
    elec = [["18", "Auger gearmotor M2", "1", "5840-31ZY, 12 V, 27 rpm", "have"], ["19", "Thrower motor M1", "1", "RS-775, 12 V", "have"], ["20", "Motor driver U7", "1", "HC-160A S2", "have"], ["21", "Motor buck U2", "1", "SZBK07, set to 12.0 V, 15 A", "have"],
            ["22", "Battery BT1", "1", "4S 18650 pack", "have"], ["23", "Controller U4", "1", "LilyGO T-SIM7670G S3", "buy"], ["24", "Interface board", "1", "parts on sheet 14", "make"], ["25", "Logic buck U3", "1", "5 V, 3 A or more", "buy"],
            ["26", "Relay K1", "1", "12 V coil, 30 A automotive", "buy"], ["27", "Current sensor", "1", "INA226 with external shunt", "buy"], ["28", "Fuses F1, F2, F3", "1 each", "20 A, 15 A, 3 A", "buy"], ["29", "Switches SW1, SW2; J1", "1 each", "SW1: SPDT, 20 A DC; XT60", "check SW1"],
            ["30", "Feed level sensor", "1", "VL53L1X, sealed puck", "buy"], ["31", "Pellet beam", "1", "IR break-beam, 5 V", "buy"], ["32", "LTE antenna", "1", "IP67 whip, SMA, 2 m", "buy"], ["33", "Enclosure, glands, vent", "1 set", "270x215x90 mm inside", "buy or print"]]
    s.head(14, 272, "Mechanical"); s.table(14, 269, ["#", "Part", "Qty", "Material or type", "Source"], mech, [9, 55, 11, 49, 24], 8.4)
    s.head(170, 272, "Electrical"); s.table(170, 269, ["#", "Part", "Qty", "Material or type", "Source"], elec, [9, 44, 13, 51, 23], 8.2)
    s.head(320, 272, "Assembly order")
    s.bullets(320, 265, ["Stand on firm, level ground. Spout side faces the pond. Stake all four corners.", "Two people: lower the hopper in. Bolt each saddle with a backing plate inside the drum.", "Hang the auger tube under the outlet, with a gasket. Add screw and gearmotor.",
        "On the bench: balance the impeller, clamp it to the motor shaft, close the thrower.", "Fix the thrower and box rails to the bay floor.", "Fix the bay shell to the cone and seal that joint.", "Fit the beam and chute, then raise the floor and guide the chute into the thrower.",
        "Hang the finished electronics box. Connect motors and sensors.", "Fit the antenna, level sensor and lid. Leave slack in the lid cable.", "Close the hatch. Run sheet 13, then sheet 19."], 84, 9, True, 2.2)
    s.para(14, 128, "The 3D model has a step-by-step version of this order. Fasteners in the parts list are not all modelled. Prices are left out, because they depend on your country and supplier.", 260, 9, SOFT)
    s.para(14, 116, "Food contact: use stainless, food-grade PETG or bare PA12 where pellets touch. Galvanised steel is for the stand only: zinc can harm fish, so keep it out of the feed path.", 260, 9, SOFT)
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
    s = Sheet(7); note = lambda x, y, n, *l: (s.t(x, y, PARTS[n][0], 9, bold=True, ha="center"), [s.t(x, y - 4.5 * (i + 1), t, 8.3, SOFT, ha="center") for i, t in enumerate((PARTS[n][1],) + l)])
    r1, r2, an = CONE
    flat(s, "01-hopper-cone", 57, 222, 10); note(57, 171, "01-hopper-cone", f"R{r1:.1f} inside, R{r2:.1f} outside, {an:.1f}\u00b0")
    flat(s, "02-hopper-drum", 204, 246, 10); note(204, 220, "02-hopper-drum", "1,949.4 x 390; roll to \u00d8622 outside")
    flat(s, "03-bay-shell", 204, 178, 10); note(204, 149, "03-bay-shell", "1,512.7 x 454; opening 417 x 290, centred, 20 up from the bottom edge")
    flat(s, "06-lid-skirt", 200, 128, 10); note(200, 120, "06-lid-skirt", "2,009 x 40; join two lengths if your sheet is 2 m")
    flat(s, "05-lid-cone", 50, 116, 10); note(50, 78, "05-lid-cone", "R321.9, 357.6\u00b0; closes to a 37 mm rise")
    flat(s, "04-bay-floor", 356, 226, 5); note(356, 171, "04-bay-floor", "\u00d8483; oval 236 x 232, 10.6 off centre", "8 x \u00d85.5 on \u00d8256; 24 x \u00d86 on \u00d8462; \u00d820.4 cable hole")
    flat(s, "08-thrower-cover", 328, 121, 5); note(328, 92, "08-thrower-cover", "\u00d8230, 3 drains \u00d86")
    flat(s, "07-outlet-flange", 365, 121, 5); note(365, 104, "07-outlet-flange", "\u00d8110 / \u00d864", "6 x \u00d85.5 on \u00d892")
    flat(s, "09-auger-flight", 393, 118, 5); note(393, 145, "09-auger-flight", "R12.5 / R35.5", "324\u00b0, pull to 50")
    s.head(96, 104, "Stand and tube cut list")
    s.table(96, 101, ["Item", "Qty", "Size", "Cut"], [["Base rail, 45x45x3 tube", "4", "785 long", "45\u00b0 mitre both ends"], ["Leg, 45x45x3 tube", "4", "901 long on centre line, leave 20 extra", "leans 11.5\u00b0 toward the centre, across the corner"],
        ["Saddle, 84x84x5 tube", "4", "100 high, closed top and base", "scribe to the \u00d8622 drum"], ["Anchor plate, 6 mm", "4", "90 x 90", "\u00d816 hole, 17 off centre toward the outer corner"],
        ["Auger tube, \u00d870 x 2", "1", "263 long", "neck \u00d870 at middle; \u00d860 outlet 108 from middle"], ["Box rail, 30 x 5 flat", "2", "318 up, 35 foot", "M5 holes 241 apart"]], [50, 11, 62, 77], 8.2)
    s.head(306, 72, "Read first")
    s.bullets(306, 65, ["Patterns are at 1:10 here (floor, discs: 1:5). Full-size DXF files are in the dxf folder.", "Mid-thickness sizes, edge to edge. Add your own weld gap, overlap or bend allowance.", "Make a card mock-up of the cone and check it on your drum before cutting steel."], 100, 8.8)
    return s


def power():
    s = Sheet(8); b, a = s.box, s.arrow; P = lambda *q, **k: a(*q, color=WARN, lw=2, **k)
    b(16, 220, 50, 24, "Battery BT1", "12 to 16.8 V, 37 Wh if 2.6 Ah cells"); b(16, 172, 50, 24, "External J1", "15 to 16.8 V DC")
    b(82, 220, 34, 24, "F1", "20 A, at the battery", True); b(82, 172, 34, 24, "F2", "15 A", True); b(134, 194, 40, 28, "SW1", "BATT / OFF / EXT"); b(192, 194, 40, 28, "Shunt, INA226", "voltage and current", True)
    b(250, 220, 38, 24, "Relay K1", "off when idle", True); b(306, 220, 42, 24, "U2 buck", "12.0 V, 15 A limit"); b(364, 220, 42, 24, "U7 driver", "PWM 1 kHz")
    b(306, 178, 48, 24, "M1 thrower", "12 V, up to 75% duty"); b(360, 178, 48, 24, "M2 auger", "1.6 A rated, 6.5 A stall")
    b(250, 160, 38, 24, "F3", "3 A", True); b(192, 128, 40, 24, "U3 buck", "5.0 V", True); b(134, 128, 40, 24, "SW2", "open for USB"); b(66, 128, 50, 24, "U4 controller", "4G peaks near 2 A at 5 V", True); b(250, 126, 38, 24, "Sensors", "5 V and 3.3 V", True)
    P([(66, 232), (82, 232)]); P([(66, 184), (82, 184)]); P([(116, 232), (125, 232), (125, 214), (134, 214)]); P([(116, 184), (125, 184), (125, 202), (134, 202)]); P([(174, 208), (192, 208)])
    P([(232, 214), (241, 214), (241, 232), (250, 232)]); P([(288, 232), (306, 232)]); P([(348, 232), (364, 232)]); P([(378, 220), (378, 211), (330, 211), (330, 202)]); P([(390, 220), (390, 202)])
    P([(232, 202), (241, 202), (241, 172), (250, 172)]); P([(269, 160), (269, 155), (212, 155), (212, 152)]); P([(192, 140), (174, 140)]); P([(134, 140), (116, 140)]); P([(232, 138), (250, 138)])
    s.head(16, 112, "Power and current by state")
    s.table(16, 109, ["State", "Relay", "Expected draw", "Basis"], [["Asleep", "open", "about 10 mW target", "assumed; board and buck idle draw must be measured"], ["4G check-in", "open", "about 0.9 W for 20 s, peaks near 10 W", "assumed average, typical modem peak"],
        ["4G always on", "open", "about 0.55 W", "assumed"], ["Feeding", "closed", "about 60 W impeller, up to 19 W auger", "assumed impeller load; auger at rated 1.6 A"], ["Auger jammed", "closed", "up to 78 W, 6.5 A at 12 V", "motor maker's stall current"]], [32, 18, 70, 82], 8.6)
    s.head(236, 112, "Rules")
    s.bullets(236, 105, ["All grounds meet at one star point at battery negative. Motor returns and sensor returns run separately.", "F1 sits next to the battery, because the wire before it has no protection.",
        "U2 needs about 3 V more than it puts out. Below 15 V in, the motor supply starts to sag, so check throw distance on a low battery.", "The external supply runs the feeder. It does not charge the battery. You asked to leave the battery protection board out of this review; the pack still needs one that suits its cells, and a proper 4S charger.",
        "Solar later: a panel, a 4S charge controller and a larger pack. Size them after you measure the sleep current."], 168, 9)
    return s


def board():
    s = Sheet(14); im = Image.open(f"{HERE}/../interface-board/preview-top.png"); w = 150
    s.ax.imshow(im, extent=(16, 16 + w, 262 - w * im.height / im.width, 262), aspect="auto"); s.ax.set_xlim(0, W); s.ax.set_ylim(0, H)
    s.t(16, 267, "Interface board, 112 x 96 mm, 2 layers", 10, bold=True)
    s.head(182, 267, "J1: 16-way cable to the controller")
    pins = [["1", "+3V3", "3V3"], ["2", "GND", "GND"], ["3", "SDA", "GPIO2"], ["4", "SCL", "GPIO1"], ["5", "Button A", "GPIO8"], ["6", "Level sensor XSHUT", "GPIO39"], ["7", "Pellet beam (printed SEED BEAM)", "GPIO42"], ["8", "GND", "GND"],
            ["9", "Impeller A", "GPIO15"], ["10", "Impeller B", "GPIO16"], ["11", "Impeller PA (PWM)", "GPIO7"], ["12", "Auger a", "GPIO6"], ["13", "Auger b", "GPIO40"], ["14", "Auger Pa (PWM)", "GPIO41"], ["15", "Relay enable", "GPIO38"], ["16", "GND", "GND"]]
    s.table(182, 263, ["Pin", "Signal", "LilyGO"], pins, [12, 58, 24], 8.6)
    s.head(290, 267, "Board parts")
    rows = [[r["Refs"], r["Qty"], r["Value"].replace("SEED BEAM", "PELLET BEAM")] for r in csv.DictReader(open(f"{HERE}/../interface-board/bom.csv"))]
    s.table(290, 263, ["Reference", "Qty", "Value"], rows, [52, 11, 53], 8)
    s.head(16, 108, "Notes")
    s.bullets(16, 101, ["The board passed KiCad's rule check. It has not been made or tested.", "The board prints SEED BEAM. It is the same socket as the pellet beam here.", "The LilyGO end of the cable is not a straight plug. Wire it pin by pin.",
        "Check the driver pin names on your HC-160A before you plug it in.", "Gerbers, the KiCad file and the parts list are in the interface-board folder."], 155, 9)
    return s


def control():
    s = Sheet(15); b, a = s.box, s.arrow
    s.t(16, 272, "States in today's firmware, with proposed additions in blue", 10, SOFT)
    st = [("Idle", "motors off"), ("Pre-spin", "impeller only, at least 2.5 s"), ("Feeding", "auger and impeller, 5 s default, 60 s at most"), ("Post-spin", "impeller only, 0.5 s, clears the housing")]
    for i, (t, d) in enumerate(st): b(16 + i * 62, 226, 48, 30, t, d)
    for i, n in enumerate(("start", "at speed", "time up")): a([(64 + i * 62, 241), (78 + i * 62, 241)]); s.t(71 + i * 62, 244, n, 7.5, SOFT, ha="center")
    b(202, 188, 48, 22, "Resting", "between repeat feeds, 5 min at most"); a([(226, 226), (226, 210)]); a([(202, 199), (102, 199), (102, 226)], "next repeat", at=0)
    a([(238, 226), (238, 219), (40, 219), (40, 226)], "done", at=1)
    b(16, 180, 60, 26, "Jam clear", "auger reverses, 2 s default, 10 s at most"); a([(28, 226), (28, 206)], both=True)
    b(268, 226, 58, 30, "Check result", "beam saw pellets? current normal?", True); a([(250, 241), (268, 241)], color=NEW, dash=True)
    b(340, 226, 62, 30, "Log and report", "fed, no feed, jam, or low battery", True); a([(326, 241), (340, 241)], color=NEW, dash=True)
    s.para(268, 214, "Today a feed counts as a success when the timer ends, even if the auger is jammed or the hopper is empty. The beam and current checks are meant to close that gap. Their code is not written yet.", 134, 9)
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
    s.head(214, 72, "Code still to write"); s.bullets(214, 65, ["Port to the LilyGO pins; relay on before motion, off after.", "Stop and reverse on high auger current, then retry a set number of times and raise an alert.", "Skip a feed on low battery. Report an empty hopper.", "Lower the impeller duty limit once its real speed is measured (sheet 17)."], 185, 9)
    return s


def cloud():
    s = Sheet(16); b, a = s.box, s.arrow
    X = [(48, "Feeder", "ESP32-S3"), (138, "4G modem", "SIM7670G"), (238, "Cloud", "Supabase: API, database, checks"), (348, "Phone app", "React, web and mobile")]
    for x, t, d in X: b(x - 32, 248, 64, 20, t, d, t != "Phone app"); s.ax.plot([x, x], [248, 122], color=LINE, lw=1, ls="--")
    msg = [(0, 1, "wake every 15 min, modem on"), (0, 2, "HTTPS: status, stored feed logs, signed with this feeder's key"), (2, 0, "new schedules, queued commands with an expiry time"), (0, 2, "results: done, refused or expired"), (0, 1, "modem off, sleep"),
           (2, 3, "live update, alerts"), (3, 2, "sign in, change a schedule, ask for a feed"), (3, 0, "near the feeder: Bluetooth, as today")]
    for i, (f, t, n) in enumerate(msg):
        y = 238 - i * 14; a([(X[f][0], y), (X[t][0], y)], n, NEW if i < 7 else INK, 1.5, off=(0, 0), size=8.6)
    s.t(16, 114, "Proposed. The cloud side, the 4G code and remote access in the app are not built yet. Your current app talks to the feeder over Bluetooth only.", 9.5, WARN)
    s.head(16, 104, "Data the feeder sends")
    s.table(16, 101, ["Field", "Why"], [["battery V, motor A", "low battery, jam, unplugged motor"], ["feed level, mm", "refill alert"], ["feed log: time, duration, result, peak current", "proof of feeding"], ["signal strength, firmware version, uptime", "support"], ["water temperature (option)", "fish eat less in cold or very warm water"]], [72, 68], 8.6)
    s.head(170, 104, "Alerts"); s.bullets(170, 97, ["Missed or failed feed", "Jam, or motor current out of range", "Low feed, low battery", "No check-in for 45 minutes. The cloud has to raise this one, because the feeder cannot."], 100, 9)
    s.head(286, 104, "Rules"); s.bullets(286, 97, ["Schedules run on the feeder, so feeding does not depend on the network.", "A remote feed command expires. An old one must never start a motor hours later.", "Each feeder has its own key, which can be cancelled. No shared password in the code.",
        "Updates over the air must be signed, and roll back if the new version fails to start.", "Estimated data: 15 to 30 MB a month."], 120, 9)
    return s


def calcs():
    s = Sheet(17); ax1, ax2 = s.fig.add_axes([.06, .60, .38, .28]), s.fig.add_axes([.56, .60, .32, .28])
    rs = [1000, 1250, 1500, 1750, 2000, 2500, 3000, 3500, 4000]
    for d, c in ((3, S1), (5, S2), (8, S3)):
        y = [calc.throw(calc.blade(r)[0], d) for r in rs]; ax1.plot(rs, y, color=c, lw=2, marker="o", ms=5, mec="white"); ax1.text(4060, y[-1], f"{d} mm", va="center", fontsize=9)
    ax1.axvline(2000, color=LINE, lw=1, ls="--"); ax1.text(2030, .5, "suggested start", fontsize=8.5, color=SOFT)
    ax1.set(xlabel="impeller speed, rpm", ylim=(0, 17), xlim=(900, 4350)); ax1.set_title("Throw distance in metres, by pellet size", fontsize=10.5, loc="left", weight="bold")
    v, rpm = calc.auger(); t = [0, 60]
    for (n, bk), c in zip(calc.BULK.items(), (S1, S2, S3)):
        y = [v * bk * 1000 * rpm / 60 * x for x in t]; ax2.plot(t, y, color=c, lw=2); ax2.text(60.8, y[-1], f"{n}, {bk:.2f} kg/L", va="center", fontsize=9)
    ax2.set(xlabel="feeding time, s", ylim=(0, 850), xlim=(0, 60)); ax2.set_title("Feed delivered in grams, by pellet density", fontsize=10.5, loc="left", weight="bold")
    for q in (ax1, ax2): q.grid(axis="y", color="#e6e8ea", lw=.7); q.set_axisbelow(True); [q.spines[k].set_visible(False) for k in ("top", "right", "left")]; q.tick_params(length=0, labelsize=8.5)
    d, c, use, wall = calc.hopper(); f1, i1, d1 = calc.battery(True); f2, i2, d2 = calc.battery(False); sp = calc.blade(2000)
    s.head(16, 160, "Worked results")
    s.table(16, 157, ["Subject", "Method", "Result"], [
        ["Hopper", f"drum {d:.0f} L + cone {c:.0f} L, 85% usable", f"{use:.0f} L: {use*.3:.0f}, {use*.45:.0f} or {use*.6:.0f} kg at 0.30, 0.45 or 0.60 kg/L"],
        ["Cone angle", "wall slope against published angle of rest, 27 to 38\u00b0", f"{wall:.0f}\u00b0: should flow when dry"],
        ["Auger", "swept volume x 70% fill x 13.2 rpm", f"{v*1000:.0f} mL a turn, {v*450*rpm/60:.1f} g/s, {v*450*rpm/60*5:.0f} g in 5 s"],
        ["Pellet exit speed", "pellet sliding on a radial blade, friction 0.3", f"{sp[0]:.0f} m/s at 2,000 rpm. The pellet turns {sp[1]:.0f}\u00b0 with the blade first, which sets the inlet position."],
        ["Impeller air load", "power number 2, \u00d8200", f"{calc.fan_w(2000):.0f} W at 2,000 rpm, {calc.fan_w(4000):.0f} W at 4,000 rpm"],
        ["Battery, 4G always on", f"{f1:.1f} + {i1:.1f} Wh a day from 37 Wh, 80% used", f"{d1:.0f} days"], ["Battery, sleeping", f"{f2:.1f} + {i2:.1f} Wh a day, 20 s check every 15 min", f"{d2:.0f} days"],
        ["Tipping, not anchored", "drag factor 1.0, about one base rail", f"near {calc.tipping(0):.0f} m/s wind empty, {calc.tipping(57):.0f} m/s full. No safety margin, so anchor it."]], [46, 88, 98], 8.6)
    s.head(262, 160, "What this means")
    s.bullets(262, 153, ["Start near 2,000 rpm. An RS-775 can run many times faster than this, so measure its speed at each duty and lower the 75% limit to match.", "Above 2,000 rpm, throw grows slowly but power and pellet damage climb. The air load at 4,000 rpm is about 8 times that at 2,000.",
        "The feeder suits small feeds. At 10 g/s, a 1 kg meal takes about 100 s, longer than the 60 s limit. For a large pond, use a faster auger motor or split the meal.", "Weigh ten feeds and write down the real grams per second. Do it again when you change feed.",
        "Measure sleep current first. Battery life depends on it more than on the feeding."], 142, 9)
    s.para(16, 40, "All results are estimates with assumed inputs; calc.py holds the method. Throw ignores wind, pellets hitting the housing, and losses in the spout, so expect less. Sources: Khater 2014 (angle of rest, density; doi 10.4172/2157-7110.1000378); MDPI Fishes 6(4):74 (floating pellets 0.23 to 0.43 g/cm\u00b3); NFP 5840-31ZY data sheet.", 385, 8.5, SOFT)
    return s


def risks():
    s = Sheet(18); s.t(14, 274, "Ratings are engineering judgement, not measured. The measures are meant to lower the risk; none has been tested.", 10, SOFT)
    R = [["Hand reaches the spinning impeller through the spout", "Serious injury", "High", "230 mm spout with two guard bars; thrower cover held by screws", "Hatch and cover switch that cuts motor power; warning label; low speed limit"],
         ["Motor starts by schedule or phone during service", "Serious injury", "High", "SW1 OFF removes all power; relay open when idle", "Service mode in the app; hatch switch; written SW1 OFF rule on the hatch"],
         ["Finger in the auger or hopper outlet", "Serious injury", "Medium", "Lid closed; outlet is deep below the rim", "Grid over the cone; lid switch"],
         ["Impeller breaks or works loose at speed", "Flying parts", "High", "Housing all round; duty limit", "Balance it, clamp hub, spin test in a guarded place at 1.2 times working speed"],
         ["Battery or wiring short, or overcharge", "Fire", "High", "F1 at the battery, F2, F3, 15 A buck limit", "Pack protection board and matched charger; check wire ratings"],
         ["Mains charger or supply near water", "Electric shock", "High", "Feeder itself runs below 17 V DC", "Mains unit indoors or in a rated enclosure, on a residual current device, fitted by an electrician"],
         ["Feeder tips in wind, or someone climbs it", "Crush injury", "Medium", "Wide base, four anchor plates", "Stakes or concrete to suit the soil; no-climb label"],
         ["Overfeeding: code fault, or repeated commands", "Fish loss, bad water", "High", "60 s limit; motors are meant to stop if the control cable is pulled", "Daily gram limit on the feeder; commands expire; alert on extra feeds"],
         ["Feed jam or damp feed bridging in the cone", "Missed feed", "High", "47\u00b0 cone, auger reverse, pellet beam", "Current-based jam code; a gentle vibrator if tests show bridging"],
         ["Damp air reaches the auger; mould", "Fish health", "High", "Sheltered spout, floor drains", "Spout flap; run the auger empty; clean weekly"],
         ["Rain enters the bay", "Electronics fail", "Medium", "Hood, sealed seam, second sealed box, drains", "Hose test on sheet 19 before fitting electronics"],
         ["Heat in the closed bay", "Battery ages, faults", "Medium", "Light colour, shade of the hopper, floor air holes", "Log the box temperature on hot days; keep the pack within its data sheet range"],
         ["4G or cloud outage", "No remote view", "Medium", "Schedules run on the feeder", "Store logs and send later; cloud alert when silent"],
         ["Rats, birds or insects", "Feed loss, chewed cable", "Medium", "Mesh on drains, closed lid", "Lid latch; cable in conduit"]]
    s.table(14, 268, ["What could go wrong", "Result", "Risk now", "In this design", "Do before use"], R, [92, 42, 22, 104, 132], 10.2, 2.4)
    s.para(14, 34, "Not covered: local rules for machines, food or water, and structural approval. Have a qualified person review the electrical work, the guarding and the anchoring before anyone uses the feeder.", 385, 9.5, WARN)
    return s


def tests():
    s = Sheet(19); s.t(14, 274, "Finish the electrical steps on sheet 13 first. Write the result beside each test.", 10, SOFT)
    T = [["1", "Hose test, no electronics inside", "10 min of spray from above and all sides, paper towel in bay and box", "No water in the box; bay floor drains dry"], ["2", "Frame load", "Empty stand and hopper, then 60 kg of bagged feed, 24 h, nobody underneath", "No bend, cracked weld or sinking"],
         ["3", "Impeller speed", "Guarded, optical tachometer, no feed, duty 10% upward", "2,000 rpm duty found and set as the limit"], ["4", "Vibration", "Run at working speed for 5 min", "No loose bolts, no walking"], ["5", "Feed rate", "Weigh 10 feeds of 5 s each", "Spread within 15% of the average"],
         ["6", "Throw", "Cloth on the ground, calm air, nobody in front", "Even spread, no pellets on the bank, few broken"], ["7", "Empty hopper", "Run a feed with no pellets", "Reported as no feed"], ["8", "Jam", "Power off, block the auger with a wooden stick, power on, feed", "Motor stops, reverses, then alerts"],
         ["9", "Control cable pulled", "Pull it during a feed", "Relay opens, both motors stop"], ["10", "Network loss", "Remove the SIM for 24 h with schedules set", "All feeds happen; logs arrive later"], ["11", "Old command", "Queue a feed with the feeder offline past its expiry", "It does not run"],
         ["12", "Battery life", "Measure sleep current; run a week on battery", "Matches the estimate, or resize the pack"], ["13", "Two-week trial", "At the pond, watched daily", "No missed feed, no water, no mould"]]
    y = s.table(14, 268, ["#", "Test", "How", "Pass", "Result"], T, [10, 48, 112, 82, 38], 10, 2.4)
    s.head(316, 266, "Maintenance"); y2 = s.para(316, 259, "Before each job: SW1 to OFF, unplug J1, and wait for the impeller to stop.", 92, 9, WARN) - 3
    for h, it in (("Daily", ["Look at the feed log and the fish. Did they eat it all?"]), ("Weekly", ["Take off the thrower cover. Brush out dust and old feed.", "Check for damp or mould at the auger outlet.", "Wipe the level sensor window."]),
                  ("Monthly", ["Empty the hopper and wash with clean water. Dry it fully.", "Check bolts, stakes, hatch gasket, drains and mesh.", "Look inside the electronics box for water or corrosion."]), ("Yearly", ["Replace gaskets and vent. Check the impeller for cracks.", "Test battery capacity. Repeat tests 1, 3, 5 and 9."])):
        s.head(316, y2, h, 9.5); y2 = s.bullets(316, y2 - 5.5, it, 92, 9) - 2.5
    s.head(14, y - 9, "Feeding is a fish health decision")
    s.para(14, y - 15, "Set the daily grams from the feed maker's table for your species, fish weight and water temperature. Start low and watch for leftovers after about 10 minutes. Stop feeding when oxygen is low. A temperature sensor, and an oxygen probe on larger ponds, would be the most useful next additions.", 285, 9.5)
    return s


if __name__ == "__main__":
    made = {1: cover, 2: blocks, 3: ga, 4: section, 5: bay, 6: bom, 7: fab, 8: power, 14: board, 15: control, 16: cloud, 17: calcs, 18: risks, 19: tests}
    tmp = OUT + ".tmp"
    with PdfPages(tmp) as pdf:
        for f in made.values(): sh = f(); pdf.savefig(sh.fig, dpi=200); plt.close(sh.fig)
    src, out = pymupdf.open(tmp), pymupdf.open(); it = iter(range(len(src)))
    for n in range(1, len(SHEETS) + 1):
        if n in INSERT:
            f, i = INSERT[n]; d = pymupdf.open(f"{HERE}/../{f}"); out.insert_pdf(d, from_page=i, to_page=i)
            pg = out[-1]; pg.insert_text((pg.rect.width - 150, pg.rect.height - 12), f"Pack sheet {n} of {len(SHEETS)}, Rev {REV}", fontsize=8.5)
        else: i = next(it); out.insert_pdf(src, from_page=i, to_page=i)
    out.set_toc([[1, f"{i+1}. {n}", i + 1] for i, n in enumerate(SHEETS)]); out.set_metadata({"title": "HAGIS pond feeder engineering pack"})
    out.save(OUT, garbage=4, deflate=True); os.remove(tmp); print(len(out), "sheets", os.path.getsize(OUT) // 1024, "KB")
