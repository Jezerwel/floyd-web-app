"""Flat patterns for the sheet metal parts, from the 3D model's sizes. Run: pip install ezdxf && python3 flat_patterns.py
Mid-surface developments in mm, edge to edge: no weld gap, overlap or bend allowance. Make a card mock-up first."""
import math, os

HERE = os.path.dirname(os.path.abspath(__file__))
OX = -10.63     # thrower opening is offset because the thrower is tilted


def sector(r1, r2, height):
    """Truncated cone, mid radii r1 < r2 -> inner radius, outer radius, angle in degrees"""
    slant = math.hypot(r2 - r1, height)
    s = (r2 - r1) / slant
    return r1 / s, r2 / s, 360 * s


def ring(n, d, start=0, cx=0, cy=0):
    return [(cx + d / 2 * math.cos(math.radians(start + 360 * i / n)), cy + d / 2 * math.sin(math.radians(start + 360 * i / n))) for i in range(n)]


def flight(D, d, pitch):
    outer, inner, w = math.hypot(math.pi * D, pitch), math.hypot(math.pi * d, pitch), (D - d) / 2
    r = w * inner / (outer - inner)
    return r, r + w, math.degrees(inner / r)


C, L, F = sector(32.75, 310.25, 295), sector(0, 319.75, 37.3), flight(62, 16, 50)
DRUM, BAY, SKIRT = math.pi * 620.5, math.pi * 481.5, math.pi * 639.5
GAP = BAY * 2 * math.degrees(math.asin(184 / 241.5)) / 360
# name: (title, material, shapes). Shapes: sector, rect(x, y, w, h), circle(x, y, d), ellipse(x, y, dx, dy)
PARTS = {
    "01-hopper-cone": ("Hopper cone, 1 off", "304 SS, 1.5 mm", [("sector", *C)]),
    "02-hopper-drum": ("Hopper drum, 1 off", "304 SS, 1.5 mm", [("rect", 0, 0, DRUM, 390)]),
    "03-bay-shell": ("Bay shell, 1 off", "304 SS, 1.5 mm", [("rect", 0, 0, BAY, 454), ("rect", (BAY - GAP) / 2, 20, GAP, 290), ("circle", BAY / 2, 316, 7)]),
    "04-bay-floor": ("Bay floor, 1 off", "304 SS, 2 mm", [("circle", 0, 0, 483), ("ellipse", OX, 0, 236, 232), ("circle", -120, -170, 20.4)]
                     + [("circle", x, y, 5.5) for x, y in ring(8, 256, 22.5, OX)] + [("circle", x, y, 6) for x, y in ring(24, 462)] + [("circle", x, y, 5.5) for x in (65, 177) for y in (119, -119)]),
    "05-lid-cone": ("Lid cone, 1 off", "304 SS, 1.5 mm", [("sector", *L)]),
    "06-lid-skirt": ("Lid skirt, 1 off", "304 SS, 1.5 mm", [("rect", 0, 0, SKIRT, 40)]),
    "07-outlet-flange": ("Outlet flange, 2 off", "304 SS, 3 mm", [("circle", 0, 0, 110), ("circle", 0, 0, 64)] + [("circle", x, y, 5.5) for x, y in ring(6, 92)]),
    "08-thrower-cover": ("Thrower cover, 1 off", "304 SS, 3 mm", [("circle", 0, 0, 230)] + [("circle", x, y, 6) for x, y in ((-104, 0), (-100, 26), (-100, -26))]),
    "09-auger-flight": ("Auger flight, 5 off", "304 SS, 3 mm", [("sector", *F)]),
}

if __name__ == "__main__":
    import ezdxf
    os.makedirs(f"{HERE}/dxf", exist_ok=True)
    for name, (title, mat, shapes) in PARTS.items():
        doc = ezdxf.new("R2010"); doc.units = ezdxf.units.MM
        doc.layers.add("CUT", color=7); doc.layers.add("NOTE", color=3)
        m, at = doc.modelspace(), {"layer": "CUT"}
        for kind, *v in shapes:
            if kind == "circle": m.add_circle(v[:2], v[2] / 2, dxfattribs=at)
            elif kind == "rect":
                x, y, w, h = v
                m.add_lwpolyline([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], close=True, dxfattribs=at)
            elif kind == "ellipse": m.add_ellipse(v[:2], (v[2] / 2, 0), v[3] / v[2], dxfattribs=at)
            else:
                r1, r2, a = v
                p = lambda r, t: (r * math.cos(math.radians(t)), r * math.sin(math.radians(t)))
                if r1: m.add_arc((0, 0), r1, 0, a, dxfattribs=at)
                m.add_arc((0, 0), r2, 0, a, dxfattribs=at)
                m.add_line(p(r1, 0), p(r2, 0), dxfattribs=at); m.add_line(p(r1, a), p(r2, a), dxfattribs=at)
        m.add_text(f"{title}, {mat}. PROPOSED: check before cutting", height=6, dxfattribs={"layer": "NOTE"}).set_placement((0, -520 if "cone" in name or "flight" in name else -270 if "floor" in name else -140))
        assert not doc.audit().errors
        doc.saveas(f"{HERE}/dxf/{name}.dxf")
        print(name, [tuple(round(x, 1) if isinstance(x, float) else x for x in s) for s in shapes[:2]])
