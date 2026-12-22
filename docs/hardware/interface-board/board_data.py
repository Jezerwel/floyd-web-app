"""Parts, positions and nets of the HAGIS interface board, rev C. The schematic, the board and the checks all read this file.

PARTS: reference -> (footprint, value, x, y, rotation, net of pad 1, 2, 3 ...). x, y in mm from the board's top left corner.
"""
import uuid

NAME, REV, DATE = "hagis-interface", "C", "2026-12-22"
W, H = 112.0, 96.0

R_S = ("Resistor_THT", "R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal")
OPTO = ("Package_DIP", "DIP-4_W7.62mm")
TERM = ("TerminalBlock_Phoenix", "TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal")


def xh(n):
    return "Connector_JST", f"JST_XH_B{n}B-XH-A_1x{n:02d}_P2.50mm_Vertical"


# ref: (footprint, value, x, y, rotation, nets by pad number)
PARTS = {
    "J1": (("Connector_IDC", "IDC-Header_2x08_P2.54mm_Vertical"), "ESP32", 9, 38, 0,
           ["+3V3", "GND", "SDA", "SCL", "BTN", "WATER", "BEAM", "GND",
            "IMP_FWD", "TACH", "IMP_PWM", "AUG_FWD", "AUG_REV", "AUG_PWM", "RELAY_EN", "GND"]),
    "J2": (xh(8), "DRIVER", 105, 33, 270, ["DRV_5V", "GND", "IMP_A", "IMP_B", "IMP_PA", "AUG_A", "AUG_B", "AUG_PA"]),
    "J8": (xh(4), "INA226", 12, 8, 0, ["+3V3", "GND", "SDA", "SCL"]),
    "J9": (xh(4), "LID SENSORS", 28, 8, 0, ["+3V3", "GND", "SDA", "SCL"]),
    "J14": (xh(4), "I2C SPARE", 44, 8, 0, ["+3V3", "GND", "SDA", "SCL"]),
    "J10": (xh(3), "PELLET BEAM", 84, 8, 0, ["DRV_5V", "GND", "BEAM"]),
    "J12": (xh(3), "TACH", 96, 8, 0, ["DRV_5V", "GND", "TACH"]),
    "J13": (xh(3), "WATER TEMP", 71, 8, 0, ["+3V3", "GND", "WATER"]),
    "J11": (xh(2), "BUTTON", 60, 8, 0, ["BTN", "GND"]),
    "J3": (TERM, "5V IN", 11, 90, 0, ["+5V_RAW", "GND"]),
    "J4": (TERM, "SW2", 28, 90, 0, ["+5V_RAW", "+5V_SYS"]),
    "J5": (TERM, "5V OUT", 45, 90, 0, ["+5V_SYS", "GND"]),
    "J6": (TERM, "VSYS IN", 65, 90, 0, ["VSYS_F", "GND"]),
    "J15": (TERM, "INTERLOCK", 78, 90, 0, ["VSYS_F", "COIL_P"]),
    "J7": (TERM, "RELAY COIL", 91, 90, 0, ["COIL_P", "COIL_N"]),
    "C2": (("Capacitor_THT", "CP_Radial_D10.0mm_P5.00mm"), "1000u 10V", 13, 71, 0, ["+5V_RAW", "GND"]),
    "R4": (R_S, "4k7 opt", 24, 18.4, 0, ["+3V3", "SDA"]),
    "R5": (R_S, "4k7 opt", 24, 23.0, 0, ["+3V3", "SCL"]),
    "R6": (R_S, "10k", 86, 18.8, 0, ["+3V3", "BEAM"]),
    "C3": (("Capacitor_THT", "C_Disc_D5.0mm_W2.5mm_P5.00mm"), "100n", 60, 18.8, 0, ["BTN", "GND"]),
    "R8": (R_S, "10k", 86, 23.8, 0, ["+3V3", "TACH"]),
    "R9": (R_S, "4k7", 70, 18.8, 0, ["+3V3", "WATER"]),
    "D1": (("Diode_THT", "D_DO-41_SOD81_P10.16mm_Horizontal"), "1N4007", 91, 75, 0, ["COIL_P", "COIL_N"]),
    "Q1": (("Package_TO_SOT_THT", "TO-220-3_Vertical"), "IRLZ44N", 52, 76, 0, ["GATE", "COIL_N", "GND"]),
    "R2": (R_S, "100R", 32, 71, 0, ["RELAY_EN", "GATE"]),
    "R3": (R_S, "10k", 32, 76, 0, ["GATE", "GND"]),
}
# The driver marks its inputs A, B, PA (impeller) and a, b, Pa (auger). The nets need names that differ by more than capitals.
CH = [("IMP_FWD", "IMP_A"), ("", "IMP_B"), ("IMP_PWM", "IMP_PA"), ("AUG_FWD", "AUG_A"), ("AUG_REV", "AUG_B"), ("AUG_PWM", "AUG_PA")]
for i, (src, out) in enumerate(CH):
    y = 26 + i * 7.6
    if out == "IMP_B":   # impeller never reverses: hold B low, no optocoupler
        PARTS["R22"] = (R_S, "470R", 74, y + 2.54, 0, [out, "GND"])
        continue
    PARTS[f"R{11+i}"] = (R_S, "220R", 36, y, 0, [src, f"/LED{i+1}"])
    PARTS[f"OK{i+1}"] = (OPTO, "PC817C", 54, y, 0, [f"/LED{i+1}", "GND", out, "DRV_5V"])
    PARTS[f"R{21+i}"] = (R_S, "470R", 74, y + 2.54, 0, [out, "GND"])

for i, (label, name) in enumerate((("GND", "GND"), ("5V", "+5V_SYS"), ("3V3", "+3V3"), ("VSYS", "VSYS_F"), ("EN", "RELAY_EN"))):
    PARTS[f"TP{i+1}"] = (("TestPoint", "TestPoint_THTPad_D2.0mm_Drill1.0mm"), label, 64 + i * 5, 75, 0, [name])

WIDTH = {"+5V_RAW": 2.5, "+5V_SYS": 2.5, "VSYS_F": 1.2, "COIL_P": 1.2, "COIL_N": 1.2, "DRV_5V": 0.8, "+3V3": 0.6}
PIN_LABELS = {
    "J2": ["+5V", "GND", "A", "B", "PA", "a", "b", "Pa"], "J8": ["3V3", "GND", "SDA", "SCL"],
    "J9": ["3V3", "GND", "SDA", "SCL"], "J14": ["3V3", "GND", "SDA", "SCL"], "J10": ["+5V", "GND", "OUT"],
    "J12": ["+5V", "GND", "OUT"], "J13": ["3V3", "GND", "DATA"], "J15": ["SW", "SW"], "J11": ["BTN", "GND"],
    "J3": ["+5V", "GND"], "J4": ["SW", "SW"], "J5": ["+5V", "GND"], "J6": ["VSYS", "GND"], "J7": ["+", "-"],
}

# Manufacturer part numbers where the choice matters. PC817C: the C grade has a current gain of 200 to 400%, which the
# 470 ohm pull-downs need (about 10 mA out for 9.5 mA in). An ungraded PC817 can be as low as 50%.
MPN = {"J1": "2x08 2.54 mm box header", "OK": "PC817C, or EL817C", "Q1": "IRLZ44NPBF", "D1": "1N4007"}


def mpn(ref):
    fp = PARTS[ref][0][1]
    if fp.startswith("JST_XH_"): return fp.split("_")[2]
    if fp.startswith("TerminalBlock_Phoenix"): return "MKDS 1,5/2-5,08"
    return MPN.get(ref) or MPN.get(ref.rstrip("0123456789"), "")


def uid(what):
    """The same item gets the same id on every rebuild, so the board stays linked to the schematic."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"{NAME}/{what}"))
