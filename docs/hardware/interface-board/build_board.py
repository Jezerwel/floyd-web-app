"""Builds the HAGIS interface board (placement, routing, ground pour, rule check).

Needs KiCad 7 with its Python module:  /usr/bin/python3 build_board.py
Parts and nets come from board_data.py. Run build_schematic.py first, then check.py (needs KiCad 9 or later).
"""
import csv
import heapq
import math
import os
import subprocess
import zipfile
import sys

import numpy as np
import pcbnew as k

from board_data import DATE, H, PARTS, PIN_LABELS, REV, W, WIDTH, mpn, uid

LIB = "/usr/share/kicad/footprints/"
os.environ["KICAD7_FOOTPRINT_DIR"] = LIB.rstrip("/")
OX, OY = 50.0, 50.0  # board origin on the KiCad page
G = 0.25             # routing grid, mm
CLEAR = 0.3
VIA_D, VIA_DRILL = 0.9, 0.45

mm = k.FromMM
board = k.NewBoard("hagis-interface.kicad_pcb")
ds = board.GetDesignSettings()
ds.m_TrackMinWidth = mm(0.25)
ds.m_MinClearance = mm(0.2)
ds.m_CopperEdgeClearance = mm(0.5)
ds.m_MinResolvedSpokes = 1  # signal-ground pins may keep a single spoke


def pt(x, y):
    return k.VECTOR2I(mm(OX + x), mm(OY + y))


nets = {}


def net(name):
    if name not in nets:
        nets[name] = k.NETINFO_ITEM(board, name)
        board.Add(nets[name])
    return nets[name]


def silk(x, y, s, size=1.0, angle=0, just=0):
    t = k.PCB_TEXT(board)
    t.SetText(s)
    t.SetPosition(pt(x, y))
    t.SetLayer(k.F_SilkS)
    t.SetTextSize(k.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(max(0.15, size * 0.15)))
    t.SetTextAngle(k.EDA_ANGLE(angle, k.DEGREES_T))
    t.SetHorizJustify((k.GR_TEXT_H_ALIGN_LEFT, k.GR_TEXT_H_ALIGN_CENTER, k.GR_TEXT_H_ALIGN_RIGHT)[just + 1])
    board.Add(t)


pads = []  # (net, x, y, half width, half height)
for ref, ((lib, name), value, x, y, rot, pin_nets) in PARTS.items():
    f = k.FootprintLoad(LIB + lib + ".pretty", name)
    f.SetFPID(k.LIB_ID(lib, name))
    f.SetReference(ref)
    f.SetValue(value)
    f.SetPosition(pt(x, y))
    f.SetOrientationDegrees(rot)
    f.SetPath(k.KIID_PATH("/" + uid(ref)))
    if mpn(ref):
        f.SetProperty("MPN", mpn(ref))
    board.Add(f)
    f.Reference().SetTextSize(k.VECTOR2I(mm(0.9), mm(0.9)))
    f.Reference().SetTextThickness(mm(0.15))
    for p in f.Pads():
        num = p.GetNumber()
        nm = pin_nets[int(num) - 1] if num.isdigit() else ""
        if nm:
            p.SetNet(net(nm))
            if nm == "GND" and ref in ("J3", "J5", "Q1"):
                p.SetZoneConnection(k.ZONE_CONNECTION_FULL)
        c, bb = p.GetPosition(), p.GetBoundingBox()
        px, py = k.ToMM(c.x) - OX, k.ToMM(c.y) - OY
        pads.append((nm, px, py, k.ToMM(bb.GetWidth()) / 2, k.ToMM(bb.GetHeight()) / 2))
        if nm and ref in PIN_LABELS:
            s = PIN_LABELS[ref][int(num) - 1]
            if ref == "J2":
                silk(px - 4.4, py, s, 1.0, 0, 1)
            elif ref in ("J3", "J4", "J5", "J6", "J7", "J15"):
                silk(px, py - 7.0, s, 1.0)
            else:
                silk(px, py + 5.5, s, 0.8, 90)
    if ref in PIN_LABELS and ref != "J2":
        xs = [p[1] for p in pads[-len(pin_nets):]]
        silk(sum(xs) / len(xs), y - (9.0 if y > 50 else 4.7), value, 1.1 if y > 50 else 1.0)
    if ref.startswith("TP"):
        silk(x, y + 2.6, value, 1.0)
    if ref.startswith(("J", "TP")):
        f.Reference().SetVisible(False)
silk(101, 28, "TO DRIVER", 1.1)
silk(11, 30.8, "TO ESP32", 1.1)
silk(91, 48, "FeedFrendz HAGIS", 1.6, 90)
silk(93.8, 48, f"interface board rev {REV}", 1.1, 90)
silk(96, 48, "bench-test before use", 0.9, 90)
for x, y in ((4, 4), (W - 4, 4), (4, H - 4), (W - 4, H - 4)):
    f = k.FootprintLoad(LIB + "MountingHole.pretty", "MountingHole_3.2mm_M3")
    f.SetFPID(k.LIB_ID("MountingHole", "MountingHole_3.2mm_M3"))
    f.SetPosition(pt(x, y))
    f.Reference().SetVisible(False)
    f.Value().SetVisible(False)
    f.SetAttributes(k.FP_BOARD_ONLY | k.FP_EXCLUDE_FROM_BOM | k.FP_EXCLUDE_FROM_POS_FILES)
    f.SetLocalClearance(mm(0.6))
    board.Add(f)
    pads.append(("", x, y, 3.2, 3.2))

for a, b in (((0, 0), (W, 0)), ((W, 0), (W, H)), ((W, H), (0, H)), ((0, H), (0, 0))):
    s = k.PCB_SHAPE(board, k.SHAPE_T_SEGMENT)
    s.SetStart(pt(*a)); s.SetEnd(pt(*b)); s.SetLayer(k.Edge_Cuts); s.SetWidth(mm(0.1))
    board.Add(s)

# ---------------------------------------------------------------- router: A* on two layers, GND is a pour
nx, ny = int(W / G) + 1, int(H / G) + 1
X, Y = np.meshgrid(np.arange(nx) * G, np.arange(ny) * G, indexing="ij")
segs = []  # (net, layer 0/1, x1, y1, x2, y2, width); layer 2 = via


def mark(m, x1, y1, x2, y2, hw, hh, r):
    """Block every cell closer than r to a segment, or to a box of half size hw,hh."""
    i0, i1 = max(0, int((min(x1, x2) - hw - r) / G)), int((max(x1, x2) + hw + r) / G) + 2
    j0, j1 = max(0, int((min(y1, y2) - hh - r) / G)), int((max(y1, y2) + hh + r) / G) + 2
    x, y = X[i0:i1, j0:j1], Y[i0:i1, j0:j1]
    dx, dy = x2 - x1, y2 - y1
    L = dx * dx + dy * dy
    t = np.clip(((x - x1) * dx + (y - y1) * dy) / L, 0, 1) if L else 0
    ex, ey = np.maximum(abs(x - x1 - t * dx) - hw, 0), np.maximum(abs(y - y1 - t * dy) - hh, 0)
    m[i0:i1, j0:j1] |= ex * ex + ey * ey < r * r


def blocked(name, half):
    out = []
    for layer in (0, 1):
        edge = half + 0.6
        m = (X < edge) | (X > W - edge) | (Y < edge) | (Y > H - edge)
        for n, px, py, hw, hh in pads:
            if n != name or not n:
                mark(m, px, py, px, py, hw, hh, half + CLEAR)
        for n, l, x1, y1, x2, y2, w in segs:
            if n != name and l in (layer, 2):
                mark(m, x1, y1, x2, y2, 0, 0, half + CLEAR + w / 2)
        out.append(m)
    return out


STEPS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]


def route(name, sources, target, w):
    block = blocked(name, w / 2)
    vb = blocked(name, VIA_D / 2)
    via_block = vb[0] | vb[1]
    ti, tj = round(target[0] / G), round(target[1] / G)
    dist, prev, heap = {}, {}, []
    for (x, y, l) in sources:
        for layer in ((0, 1) if l == 2 else (l,)):
            s = (round(x / G), round(y / G), layer)
            dist[s] = 0
            heapq.heappush(heap, (0, s))
    while heap:
        f, s = heapq.heappop(heap)
        i, j, l = s
        if (i, j) == (ti, tj):
            path = [s]
            while s in prev:
                s = prev[s]
                path.append(s)
            return path[::-1]
        d = dist[s]
        if f > d + 1.3 * math.hypot(i - ti, j - tj) + 1e-6:
            continue
        opts = [((i + a, j + b, l), math.hypot(a, b) * (1.0 if (a == 0) == (l == 1) or a and b else 1.15))
                for a, b in STEPS]
        if not via_block[i, j]:
            opts.append(((i, j, 1 - l), 14))
        for t, c in opts:
            a, b, m = t
            if not (0 <= a < nx and 0 <= b < ny) or block[m][a, b]:
                continue
            nd = d + c
            if nd < dist.get(t, 1e18):
                dist[t] = nd
                prev[t] = s
                heapq.heappush(heap, (nd + 1.3 * math.hypot(a - ti, b - tj), t))
    return None


def commit(name, path, w):
    """Store the path with straight and 45 degree tracks only, taking the longest clear one-corner step each time."""
    block = blocked(name, w / 2)

    def clear(a, b, layer):
        n = max(abs(a[0] - b[0]), abs(a[1] - b[1]))
        dx, dy = np.sign(b[0] - a[0]), np.sign(b[1] - a[1])
        return not any(block[layer][a[0] + dx * t, a[1] + dy * t] for t in range(n + 1))

    def corner(a, b):
        """Corner points that join a to b with one 45 degree and one straight piece, if both are clear."""
        dx, dy = b[0] - a[0], b[1] - a[1]
        d = min(abs(dx), abs(dy))
        sx, sy = int(np.sign(dx)), int(np.sign(dy))
        for c in ((a[0] + sx * d, a[1] + sy * d), (b[0] - sx * d, b[1] - sy * d)):
            if clear(a, c, a[2]) and clear(c, b, a[2]):
                return [c, b[:2]]

    i = 0
    while i < len(path) - 1:
        a = path[i]
        if path[i + 1][2] != a[2]:
            segs.append((name, 2, a[0] * G, a[1] * G, a[0] * G, a[1] * G, VIA_D))
            i += 1
            continue
        end = i + 1
        while end + 1 < len(path) and path[end + 1][2] == a[2]:
            end += 1
        while end > i + 1 and not corner(a, path[end]):
            end -= 1
        p = a[:2]
        for c in corner(a, path[end]) or [path[end][:2]]:
            if c != p:
                segs.append((name, a[2], p[0] * G, p[1] * G, c[0] * G, c[1] * G, w))
            p = c
        i = end


def route_all(order):
    segs.clear()
    for name in order:
        w = WIDTH.get(name, 0.4)
        pp = [(p[1], p[2]) for p in pads if p[0] == name]
        done, todo = [pp[0]], pp[1:]
        tree = [(*pp[0], 2)]
        while todo:
            t = min(todo, key=lambda q: min(math.dist(q, s[:2]) for s in tree))
            path = route(name, tree, t, w)
            if path is None:
                return name
            commit(name, path, w)
            # join the exact pad centres to the grid
            for (i, j, l), exact in ((path[-1], t),):
                segs.append((name, l, i * G, j * G, exact[0], exact[1], w))
            s0 = path[0]
            for q in done:
                if math.dist((s0[0] * G, s0[1] * G), q) < G:
                    segs.append((name, s0[2], s0[0] * G, s0[1] * G, q[0], q[1], w))
            tree = [(*q, 2) for q in done + [t]] + [
                p for n, l, x1, y1, x2, y2, _ in segs if n == name for p in ((x1, y1, l), (x2, y2, l))]
            done.append(t)
            todo.remove(t)
    return None


def span(n):
    p = [q for q in pads if q[0] == n]
    return max(q[1] for q in p) - min(q[1] for q in p) + max(q[2] for q in p) - min(q[2] for q in p)


order = sorted({p[0] for p in pads} - {"", "GND"}, key=lambda n: (-(WIDTH.get(n, 0.4) >= 1), span(n)))
for attempt in range(25):
    failed = route_all(order)
    if failed is None:
        break
    print("reroute: moving", failed, "to the front", flush=True)
    order.remove(failed)
    order.insert(0, failed)
else:
    sys.exit("routing failed")

# ground vias about 6.5 mm apart, wherever both layers are free, so no piece of the ground pour is left on its own
free = blocked("GND", VIA_D / 2 + 0.15)
near_gnd = [p[1:3] for p in pads if p[0] == "GND"]
for gx in np.arange(4, W, 4):
    for gy in np.arange(4, H, 4):
        i, j = round(gx / G), round(gy / G)
        if not (free[0][i, j] or free[1][i, j]) and all(math.dist((gx, gy), q) > 6.5 for q in near_gnd):
            segs.append(("GND", 2, float(gx), float(gy), float(gx), float(gy), VIA_D))
            near_gnd.append((gx, gy))

for name, l, x1, y1, x2, y2, w in segs:
    if l == 2:
        v = k.PCB_VIA(board)
        v.SetPosition(pt(x1, y1)); v.SetWidth(mm(VIA_D)); v.SetDrill(mm(VIA_DRILL))
        v.SetNet(net(name)); board.Add(v)
    elif (x1, y1) != (x2, y2):
        t = k.PCB_TRACK(board)
        t.SetStart(pt(x1, y1)); t.SetEnd(pt(x2, y2)); t.SetWidth(mm(w))
        t.SetLayer((k.F_Cu, k.B_Cu)[l]); t.SetNet(net(name)); board.Add(t)

for layer in (k.F_Cu, k.B_Cu):
    z = k.ZONE(board)
    z.SetLayer(layer)
    z.SetNet(net("GND"))
    o = z.Outline()
    o.NewOutline()
    for x, y in ((0.6, 0.6), (W - 0.6, 0.6), (W - 0.6, H - 0.6), (0.6, H - 0.6)):
        o.Append(pt(x, y))
    z.SetLocalClearance(mm(0.35))
    z.SetMinThickness(mm(0.3))
    z.SetThermalReliefGap(mm(0.4))
    z.SetThermalReliefSpokeWidth(mm(0.6))
    z.SetIslandRemovalMode(k.ISLAND_REMOVAL_MODE_ALWAYS)
    board.Add(z)
board.BuildConnectivity()
k.ZONE_FILLER(board).Fill(board.Zones())
tb = board.GetTitleBlock()
tb.SetTitle("HAGIS interface board"); tb.SetRevision(REV); tb.SetDate(DATE)
board.Save("hagis-interface.kicad_pcb")
print("signal vias:", sum(s[1] == 2 and s[0] != "GND" for s in segs), "ground vias:", sum(s[1] == 2 and s[0] == "GND" for s in segs), "nets:", len(nets))

rows = {}
for ref, ((lib, name), value, *_ ) in PARTS.items():
    if ref.startswith("TP"):
        continue  # bare pads, nothing to buy
    rows.setdefault((value if not ref.startswith("J") else f"{value} connector", name), []).append(ref)
with open("bom.csv", "w", newline="") as f:
    out = csv.writer(f)
    out.writerow(["Refs", "Qty", "Value", "Part number", "KiCad footprint"])
    for (value, name), refs in rows.items():
        out.writerow([" ".join(refs), len(refs), value, mpn(refs[0]), name])

layers = "F.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,Edge.Cuts"
os.makedirs("gerbers", exist_ok=True)
subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "-l", layers, "-o", "gerbers/", "hagis-interface.kicad_pcb"], check=True)
subprocess.run(["kicad-cli", "pcb", "export", "drill", "-o", "gerbers/", "hagis-interface.kicad_pcb"], check=True)
with zipfile.ZipFile("hagis-interface-gerbers.zip", "w", zipfile.ZIP_DEFLATED) as z:
    for name in sorted(os.listdir("gerbers")):
        z.write(f"gerbers/{name}", name)
