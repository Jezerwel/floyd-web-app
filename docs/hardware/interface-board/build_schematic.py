"""Draws hagis-interface.kicad_sch from board_data.py.  Run: python3 build_schematic.py
Reads KiCad's symbol libraries (KICAD_SYMBOLS, or /usr/share/kicad/symbols). Overwrites manual edits."""
import math
import os
import re

from board_data import DATE, NAME, PARTS, REV, mpn, uid

LIB = os.environ.get("KICAD_SYMBOLS", "/usr/share/kicad/symbols")
U = 2.54


def parse(text):
    """S-expression to nested lists. Quoted strings keep their quotes."""
    stack = [[]]
    for t in re.findall(r'"(?:[^"\\]|\\.)*"|[()]|[^\s()]+', text):
        if t == "(": stack.append([])
        elif t == ")": x = stack.pop(); stack[-1].append(x)
        else: stack[-1].append(t)
    return stack[0][0]


def dump(x): return "(" + " ".join(dump(i) if isinstance(i, list) else i for i in x) + ")"


libs, symbols, pins = {}, {}, {}


def load(lib_id):
    """Fetch a symbol, merge what it inherits, and note where its pins end."""
    if lib_id in symbols: return
    lib, name = lib_id.split(":")
    if lib not in libs: libs[lib] = {s[1].strip('"'): s for s in parse(open(f"{LIB}/{lib}.kicad_sym").read()) if s[0] == "symbol"}
    s = libs[lib][name]
    parent = next((i[1].strip('"') for i in s if i[0] == "extends"), None)
    if parent:
        own = {i[1]: i for i in s if i[0] == "property"}
        base = [own.pop(i[1], i) if i[0] == "property" else i for i in libs[lib][parent][2:]]
        s = s[:2] + base[:3] + list(own.values()) + base[3:]
        s = [["symbol", i[1].replace(parent, name, 1)] + i[2:] if i[0] == "symbol" and isinstance(i, list) else i for i in s]
    symbols[lib_id] = ["symbol", f'"{lib_id}"'] + s[2:]
    pins[lib_id] = {}
    for unit in s:
        for p in unit if isinstance(unit, list) and unit[0] == "symbol" else []:
            if p[0] == "pin":
                at = next(i for i in p if i[0] == "at"); num = next(i for i in p if i[0] == "number")[1].strip('"')
                pins[lib_id][num] = tuple(map(float, at[1:4]))


out, used = [], {}
root = uid("root")


def place(lib_id, ref, value, x, y, rot=0, fp="", part="", ref_at=(0, -5), val_at=(0, 5), hide=False):
    """Put a symbol on the sheet. x, y in units of 2.54 mm. Returns {pin: (x, y, outward angle)}."""
    load(lib_id); x, y = x * U, y * U; power = ref.startswith("#")
    def prop(k, v, dx, dy, hidden): return f'(property "{k}" "{v}" (at {x+dx:.2f} {y+dy:.2f} {rot if rot == 90 else 0}) (effects (font (size 1.27 1.27)){" hide" if hidden else ""}))'
    out.append(f'(symbol (lib_id "{lib_id}") (at {x:.2f} {y:.2f} {rot}) (unit 1) (in_bom {"no" if power or ref.startswith("TP") else "yes"}) (on_board {"no" if power else "yes"}) (dnp no) (uuid {uid(ref)})\n  '
               + "\n  ".join([prop("Reference", ref, *ref_at, power), prop("Value", value, *val_at, hide), prop("Footprint", fp, 0, 0, True), prop("Datasheet", "", 0, 0, True)] + ([prop("MPN", part, 0, 0, True)] if part else [])
                             + [f'(pin "{n}" (uuid {uid(f"{ref}.{n}")}))' for n in pins[lib_id]])
               + f'\n  (instances (project "{NAME}" (path "/{root}" (reference "{ref}") (unit 1)))))')
    a = math.radians(rot); res = {}
    for n, (px, py, pa) in pins[lib_id].items():
        rx, ry = px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)
        res[n] = (round(x + rx, 2), round(y - ry, 2), (pa + 180 + rot) % 360)
    return res


def wire(*pts):
    for (a, b), (c, d) in zip(pts, pts[1:]):
        out.append(f'(wire (pts (xy {a:.2f} {b:.2f}) (xy {c:.2f} {d:.2f})) (stroke (width 0) (type default)) (uuid {uid(f"w{a}{b}{c}{d}")}))')


def dot(x, y): out.append(f'(junction (at {x:.2f} {y:.2f}) (diameter 0) (color 0 0 0 0) (uuid {uid(f"j{x}{y}")}))')


def text(s, x, y, size=1.8, bold=False):
    out.append(f'(text "{s}" (at {x*U:.2f} {y*U:.2f} 0) (effects (font (size {size} {size}){" bold" if bold else ""}) (justify left bottom)) (uuid {uid("t"+s)}))')


n_gnd = 0


def tag(net, at, stub=1, name_gnd=False):
    """A short wire from a pin, then a ground symbol or the net's name."""
    global n_gnd
    x, y, ang = at; dx, dy = round(math.cos(math.radians(ang))), -round(math.sin(math.radians(ang)))
    ex, ey = x + dx * U * stub, y + dy * U * stub
    if stub: wire((x, y), (ex, ey))
    if net == "GND" and not name_gnd:
        n_gnd += 1; place("power:GND", f"#PWR{n_gnd:02d}", "GND", ex / U, ey / U, val_at=(0, 3.6), hide=True)
        return
    if net.startswith("/"):
        out.append(f'(label "{net[1:]}" (at {ex:.2f} {ey:.2f} 0) (effects (font (size 1.27 1.27)) (justify left bottom)) (uuid {uid(f"l{ex}{ey}")}))'); return
    just = "right" if ang in (180, 270) else "left"
    out.append(f'(global_label "{net}" (shape passive) (at {ex:.2f} {ey:.2f} {int(ang)}) (fields_autoplaced) (effects (font (size 1.27 1.27)) (justify {just})) (uuid {uid(f"g{net}{ex}{ey}")})\n'
               f'  (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {ex:.2f} {ey:.2f} 0) (effects (font (size 1.27 1.27)) hide)))')


def part(ref, x, y, rot=0, skip=(), **kw):
    (lib, fp), value, *_, nets = PARTS[ref]
    kind = ref.rstrip("0123456789")
    sym = {"R": "Device:R", "C": "Device:C", "D": "Diode:1N4007", "OK": "Isolator:PC817", "Q": "Transistor_FET:IRLZ44N", "TP": "Connector:TestPoint"}.get(kind)
    if ref == "C2": sym = "Device:C_Polarized"
    if ref == "J1": sym = "Connector_Generic:Conn_02x08_Odd_Even"
    elif kind == "J": sym = f"Connector_Generic:Conn_01x{len(nets):02d}"
    if kind in ("R", "C", "D") and rot == 90 and not kw: kw = dict(ref_at=(0, -3.6 if kind == "C" else -2.6), val_at=(0, 4 if kind == "C" else 2.8))
    if kind in ("R", "C") and rot == 0 and not kw: kw = dict(ref_at=(4.6, -1.2), val_at=(5.2, 1.4))
    if kind == "J" and not kw: kw = dict(ref_at=(0, -U * (len(nets) // 2 + 1)), val_at=(0, U * (len(nets) // 2 + 1.6)))
    p = place(sym, ref, value, x, y, rot, f"{lib}:{fp}", mpn(ref), **kw)
    for i, n in enumerate(nets, 1):
        if n and str(i) not in skip: tag(n, p[str(i)], name_gnd=kind == "J" and len(nets) > 2)
    used[ref] = p
    return p


# ---------------------------------------------------------------- the sheet, in blocks
text("Cable to the LilyGO 4G board", 8, 12, bold=True)
part("J1", 18, 22, ref_at=(1.27, -11), val_at=(1.27, 13.5))
text("Pin 1 is top left. Odd pins left, even pins right.", 8, 30, 1.27)

text("Motor drive: optocouplers to the HC-160A driver", 38, 12, bold=True)
for i in range(6):
    y = 17 + i * 9
    if f"OK{i+1}" not in PARTS:
        r = part("R22", 74, y + 3, skip="1"); x0, y0 = r["1"][:2]
        wire((x0, y0), (x0, (y + 1) * U), (78 * U, (y + 1) * U)); tag("IMP_B", (78 * U, (y + 1) * U, 0), 0)
        text("Driver input B is held low: the impeller only turns one way.", 44, y + 1.5, 1.27); continue
    a = part(f"R{11+i}", 50, y - 1, 90, skip="2"); o = part(f"OK{i+1}", 61, y, skip="13", ref_at=(0, -5.6), val_at=(0, 6.2)); r = part(f"R{21+i}", 74, y + 3, skip="1")
    wire(a["2"][:2], o["1"][:2]); tag(f"/LED{i+1}", (53 * U, a["2"][1], 0), 0)
    x0, y0 = r["1"][:2]; yo = o["3"][1]
    wire(o["3"][:2], (x0, yo), (78 * U, yo)); wire((x0, yo), (x0, y0)) if y0 != yo else None
    dot(x0, yo); tag(PARTS[f"OK{i+1}"][-1][2], (78 * U, yo, 0), 0)

text("To the driver", 86, 12, bold=True); part("J2", 98, 20)
text("Sensors and button", 110, 12, bold=True)
for i, ref in enumerate(("J8", "J9", "J14")): part(ref, 122, 18 + i * 10)
for i, ref in enumerate(("J10", "J12", "J13", "J11")): part(ref, 146, 17 + i * 9)
text("Pull-ups", 110, 49, bold=True)
for i, ref in enumerate(("R4", "R5", "R6", "R8", "R9")): part(ref, 122 + (i // 3) * 24, 53 + (i % 3) * 5, 90)
part("C3", 146, 63, 90)
text("Leave out R4 and R5 if the sensor boards already have pull-ups.", 110, 67, 1.27)

text("5 V supply", 8, 40, bold=True)
part("J3", 20, 45); part("C2", 28, 45, ref_at=(5, -1.5), val_at=(8.4, 1.6)); part("J4", 20, 55); part("J5", 20, 65)
text("SW2 opens the 5 V line before you plug in USB.", 8, 59, 1.27)

text("Motor power relay", 38, 74, bold=True)
part("J6", 50, 80); part("J15", 50, 88); part("J7", 50, 97)
part("D1", 66, 80)
part("Q1", 80, 90, ref_at=(9, -1.5), val_at=(11, 1.5)); part("R2", 66, 88, 90); part("R3", 66, 95)
text("The coil current passes J15, so the hatch and lid switches cut the relay whatever the software does.", 38, 103, 1.27)

text("Test pads", 110, 74, bold=True)
for i in range(1, 6): part(f"TP{i}", 114 + i * 7, 80, ref_at=(0, -7), val_at=(0, -9.5))
part_flag = place("power:PWR_FLAG", "#FLG1", "PWR_FLAG", 114, 80, hide=True); tag("GND", part_flag["1"][:2] + (270,))
missing = set(PARTS) - set(used); assert not missing, missing

title = f'(title_block (title "HAGIS interface board") (date "{DATE}") (rev "{REV}") (comment 1 "Proposed design. Never manufactured or tested."))'
with open(f"{NAME}.kicad_sch", "w") as f:
    f.write(f'(kicad_sch (version 20230121) (generator eeschema)\n(uuid {root})\n(paper "A3")\n{title}\n(lib_symbols\n' + "\n".join(dump(s) for s in symbols.values()) + ")\n" + "\n".join(out) + '\n(sheet_instances (path "/" (page "1")))\n)\n')
print(len(used), "parts,", len(out), "items")
