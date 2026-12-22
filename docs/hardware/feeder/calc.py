"""Engineering estimates for the HAGIS pond feeder. Run: python3 calc.py
Everything here is a calculation, not a test. Inputs marked ASSUMED need measuring on the real feeder."""
import math

G = 9.81
# --- geometry, from the 3D model (mm -> m)
DRUM_R, DRUM_H, CONE_H, OUT_R = 0.3095, 0.390, 0.295, 0.032
AUGER_D, CORE_D, PITCH = 0.062, 0.016, 0.050
ROTOR_R, INLET_R, TILT, SPOUT_Z = 0.100, 0.055, 12, 0.351
BASE_HALF, EMPTY_KG = 0.3925, 76.7          # weight from the 3D model
# --- feed (published range 0.23-0.71 kg/L, repose 27-38 deg)
BULK = {"light": 0.30, "typical": 0.45, "dense": 0.60}
# --- firmware (HAGIS.ino)
AUGER_RPM_FREE, AUGER_DUTY = 27, 0.49
PRE_S, FEED_S, POST_S, FEED_MAX_S = 2.5, 5.0, 0.5, 60
# --- ASSUMED
FILL = 0.70          # how full the auger runs
MU = 0.30            # pellet on blade friction
CD, PELLET_RHO = 0.8, 650
BATT_WH, BATT_USE = 12.8 * 20, 0.80      # 4S LiFePO4, 20 Ah
IMP_W, AUG_W = 35, 19.2                  # impeller: about 16 W on the shaft at 1,500 rpm
PANEL_W, SUN_H, CHARGE_EFF = 20, 3.0, 0.70
RPM_LOW, RPM_RUN, RPM_MAX = 1200, 1500, 1600   # RPM_MAX keeps pellets near 20 m/s, where salmon pellets began to chip


def hopper():
    drum = math.pi * DRUM_R**2 * DRUM_H * 1000
    cone = math.pi * CONE_H / 3 * (DRUM_R**2 + DRUM_R * OUT_R + OUT_R**2) * 1000
    wall = math.degrees(math.atan(CONE_H / (DRUM_R - OUT_R)))
    return drum, cone, 0.85 * (drum + cone), wall


def auger():
    per_rev = math.pi / 4 * (AUGER_D**2 - CORE_D**2) * PITCH * 1000 * FILL   # litres
    return per_rev, AUGER_RPM_FREE * AUGER_DUTY


def blade(rpm):
    """Slide a pellet out along a radial blade. Returns exit speed, turn angle, direction off tangent."""
    w, r, v, a, dt = rpm * math.pi / 30, INLET_R, 0.0, 0.0, 1e-5
    while r < ROTOR_R:
        v += (w * w * r - 2 * MU * w * v) * dt
        r += v * dt
        a += w * dt
    vt = w * ROTOR_R
    return math.hypot(vt, v), math.degrees(a), math.degrees(math.atan2(v, vt))


def throw(speed, d_mm, angle=TILT, z=SPOUT_Z, path=False):
    m = PELLET_RHO * math.pi / 6 * (d_mm / 1000)**3
    k = 0.5 * 1.2 * CD * math.pi / 4 * (d_mm / 1000)**2 / m
    x, vx, vz, dt = 0.0, speed * math.cos(math.radians(angle)), speed * math.sin(math.radians(angle)), 0.001
    pts = [(x, z)]
    while z > 0:
        s = math.hypot(vx, vz)
        vx -= k * s * vx * dt
        vz -= (G + k * s * vz) * dt
        x += vx * dt; z += vz * dt
        pts.append((x, z))
    return pts if path else x


def fan_w(rpm):     # windage of a bladed disc, power number 2 ASSUMED
    return 2 * 1.2 * (rpm / 60)**3 * (2 * ROTOR_R)**5


def battery(always_on, feeds=4):
    feed = ((PRE_S + FEED_S + POST_S) * IMP_W + FEED_S * AUG_W) / 3600 / 0.9 * feeds
    idle = 0.70 * 24 if always_on else (0.01 * 24 + 0.9 * 20 / 3600 * 96)   # W average, ASSUMED
    return feed, idle, BATT_WH * BATT_USE / (feed + idle)


def solar():
    """Usable energy from the panel, Wh a day"""
    return PANEL_W * SUN_H * CHARGE_EFF


def tipping(feed_kg):
    """Wind speed that tips the unanchored stand about one base rail."""
    parts = [(0.622 * 0.39, 1.11), (0.55 * 0.075, 0.875), (0.483 * 0.455, 0.61), (4 * 0.045 * 0.87, 0.45)]
    moment = sum(a * h for a, h in parts) * 0.5 * 1.2 * 1.0     # drag factor 1.0
    return math.sqrt((EMPTY_KG + feed_kg) * G * BASE_HALF / moment)


def heat(paint, high, wind=1.0):
    """Hottest battery temperature on a clear day whose air peaks at `high` deg C. Three lumps: bay steel, box and air, battery.
    ASSUMED: absorptivity and emissivity below, 2 W of electronics, no shade, no rain."""
    absorb, emit = {"bare steel": (0.45, 0.25), "white paint": (0.30, 0.90)}[paint]
    dia, tall = 0.483, 0.454
    area = math.pi * dia * tall
    ts = tb = tc = high - 6.0
    top = -99.0
    for i in range(4 * 2880):                       # four days in 30 s steps; the last one counts
        h = (i / 120) % 24
        sun = max(0.0, math.sin(math.pi * (h - 6) / 12))
        air = high - 6 + 6 * math.cos(2 * math.pi * (h - 15) / 24)
        gain = absorb * 1000 * sun * (0.6 * dia * tall + 0.15 * area)
        loss = area * ((2.8 + 3 * wind) * (ts - air) + emit * 5.67e-8 * ((ts + 273.15)**4 - (air + 273.15)**4))
        q_in, q_bat = 6 * area * (tb - ts), 0.8 * (tc - tb)
        ts, tb, tc = ts + 30 * (gain - loss + q_in) / 4150, tb + 30 * (2 + q_bat - q_in) / 2000, tc - 30 * q_bat / 2500
        if i >= 3 * 2880: top = max(top, tc)
    return top


def swing(fn, **inputs):
    """Change one module input at a time. Returns [(name, low result, high result)], widest first."""
    g, out = globals(), []
    for name, (lo, hi) in inputs.items():
        keep, res = g[name], []
        for v in (lo, hi):
            g[name] = v; res.append(fn())
        g[name] = keep; out.append((name, *res))
    return sorted(out, key=lambda r: -abs(r[2] - r[1]))


if __name__ == "__main__":
    d, c, use, wall = hopper()
    print(f"Hopper: drum {d:.0f} L + cone {c:.0f} L, usable {use:.0f} L; wall {wall:.1f} deg from level")
    for n, b in BULK.items(): print(f"  {n} feed {b} kg/L: {use*b:.0f} kg")
    v, rpm = auger()
    print(f"Auger: {v*1000:.0f} mL/turn, {rpm:.1f} rpm at default duty (free speed)")
    for n, b in BULK.items(): print(f"  {n}: {v*b*1000:.0f} g/turn, {v*b*1000*rpm/60:.1f} g/s, 5 s = {v*b*1000*rpm/60*5:.0f} g, 60 s = {v*b*rpm:.2f} kg, full speed {v*b*1000*AUGER_RPM_FREE*.98/60:.1f} g/s")
    for r in (1000, 1200, 1500, 1600, 2000, 3000):
        s, a, off = blade(r)
        print(f"{r} rpm: exit {s:.1f} m/s, turn {a:.0f} deg, {off:.0f} deg off tangent, 3 mm {throw(s,3):.1f} m, 5 mm {throw(s,5):.1f} m, 8 mm {throw(s,8):.1f} m, windage {fan_w(r):.0f} W")
    for on in (True, False): print("Battery", "4G always on" if on else "sleeping, 20 s check every 15 min", "feed %.2f Wh/d, idle %.2f Wh/d, %.1f days" % battery(on))
    print(f"Solar: {solar():.0f} Wh/d from {PANEL_W} W")
    for kg in (0, 57): print(f"Tips at {tipping(kg):.0f} m/s ({tipping(kg)*3.6:.0f} km/h) with {kg} kg feed")
    for p in ("bare steel", "white paint"): print(f"Battery on a clear 35 C day, {p}: {heat(p, 35):.0f} C")
