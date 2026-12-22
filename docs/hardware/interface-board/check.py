"""Checks the interface board. Needs KiCad 9 or later: KICAD_CLI=/path/to/kicad-cli python3 check.py
Works on a copy, and writes the results to checks.txt. Order of checks follows github.com/hminhphi/kicad-pcb-workflow (MIT)."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

import pymupdf
from PIL import Image, ImageOps

from board_data import H, NAME, PARTS, REV, W

CLI = os.environ.get("KICAD_CLI", "kicad-cli")
HERE = os.path.dirname(os.path.abspath(__file__))
OX, OY = 50.0, 50.0  # where build_board.py puts the board on the page
KEEP = os.environ.get("CHECK_DIR")
tmp = KEEP or tempfile.mkdtemp()
os.makedirs(tmp, exist_ok=True)
for f in os.listdir(HERE):
    if f.startswith(NAME + ".kicad_") or f.endswith("-lib-table"): shutil.copy(f"{HERE}/{f}", tmp)


def cli(*a): return subprocess.run([CLI, *a], cwd=tmp, capture_output=True, text=True)


version = cli("version").stdout.strip()
if int(version.split(".")[0]) < 9: sys.exit(f"KiCad {version} is too old for these checks")
cli("sch", "upgrade", f"{NAME}.kicad_sch"); cli("pcb", "upgrade", f"{NAME}.kicad_pcb")
cli("sch", "erc", "--severity-all", "--format", "json", "-o", "erc.json", f"{NAME}.kicad_sch")
cli("sch", "export", "netlist", "--format", "kicadxml", "-o", "net.xml", f"{NAME}.kicad_sch")
cli("pcb", "drc", "--refill-zones", "--save-board", "--schematic-parity", "--severity-all", "--format", "json", "-o", "drc.json", f"{NAME}.kicad_pcb")
erc = [v for s in json.load(open(f"{tmp}/erc.json"))["sheets"] for v in s["violations"]]
drc = json.load(open(f"{tmp}/drc.json"))
want = {(ref, str(i)): n.lstrip("/") for ref, p in PARTS.items() for i, n in enumerate(p[-1], 1) if n}
got = {(n.get("ref"), n.get("pin")): net.get("name").lstrip("/") for net in ET.parse(f"{tmp}/net.xml").iter("net") for n in net.iter("node")}
wrong = [k for k in set(want) | set(got) if want.get(k) != got.get(k)]
rows = [("Electrical rules on the schematic", erc), (f"Schematic against the design data, {len(want)} pins", wrong), ("Board rules, ground pour refilled", drc["violations"]),
        ("Unconnected pads", drc["unconnected_items"]), ("Board against the schematic", drc["schematic_parity"])]
lines = [f"HAGIS interface board rev {REV}, checked with KiCad {version}"] + [f"{'PASS' if not r else 'FAIL'}  {n}: {len(r)} problems" for n, r in rows]
for _, r in rows: lines += [f"  {v}" for v in r]
open(f"{HERE}/checks.txt", "w").write("\n".join(lines) + "\n")

# pictures and the schematic as PDF, from the same checked copy
cli("sch", "export", "pdf", "--no-background-color", "-o", f"{HERE}/{NAME}-schematic.pdf", f"{NAME}.kicad_sch")
for side, name in (("F", "top"), ("B", "bottom")):
    r = cli("pcb", "export", "pdf", "--mode-single", "-l", f"{side}.Cu,{side}.Mask,{side}.Silkscreen,Edge.Cuts", "-o", f"{side}.pdf", f"{NAME}.kicad_pcb")
    if r.returncode: sys.exit(r.stderr)
    mm = 72 / 25.4
    pix = pymupdf.open(f"{tmp}/{side}.pdf")[0].get_pixmap(dpi=330, clip=pymupdf.Rect(OX * mm, OY * mm, (OX + W) * mm, (OY + H) * mm))
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    (ImageOps.mirror(im) if side == "B" else im).save(f"{HERE}/preview-{name}.png")
print("\n".join(lines)); sys.exit(any(r for _, r in rows))
