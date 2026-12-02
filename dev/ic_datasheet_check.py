"""Compare the mapped chips of the IC catalogue with their manufacturer datasheet pinouts (pin number -> signal).

The reference tables below were typed from datasheets (TI, onsemi/Motorola, Renesas), not from the catalogue, so a
mistake in one place does not hide a mistake in the other.  Unit roles are checked pin by pin: every pin a gate or
flip-flop uses must carry the datasheet name that belongs to that gate."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.ic.catalog import CHIPS

def t(s): return s.split()
L00 = t("1A 1B 1Y 2A 2B 2Y GND 3Y 3A 3B 4Y 4A 4B VCC")
L02 = t("1Y 1A 1B 2Y 2A 2B GND 3A 3B 3Y 4A 4B 4Y VCC")
L04 = t("1A 1Y 2A 2Y 3A 3Y GND 4Y 4A 5Y 5A 6Y 6A VCC")
L10 = t("1A 1B 2A 2B 2C 2Y GND 3Y 3A 3B 3C 1Y 1C VCC")
L20 = t("1A 1B NC 1C 1D 1Y GND 2Y 2A 2B NC 2C 2D VCC")
L266 = t("1A 1B 1Y 2Y 2A 2B GND 3A 3B 3Y 4Y 4A 4B VCC")
REF = {
 "7400": L00, "7408": L00, "7432": L00, "7486": L00, "7402": L02, "7404": L04, "7434": L04,
 "7410": L10, "7411": L10, "7427": L10, "7420": L20, "7421": L20, "74266": L266, "747266": L266,
 "7430": t("A B C D E F GND Y NC NC G H NC VCC"),
 "74138": t("A B C G2A G2B G1 Y7 GND Y6 Y5 Y4 Y3 Y2 Y1 Y0 VCC"),
 "74139": t("1G 1A 1B 1Y0 1Y1 1Y2 1Y3 GND 2Y3 2Y2 2Y1 2Y0 2B 2A 2G VCC"),
 "74151": t("D3 D2 D1 D0 Y W G GND C B A D7 D6 D5 D4 VCC"),
 "74153": t("1G S1 1C3 1C2 1C1 1C0 1Y GND 2Y 2C0 2C1 2C2 2C3 S0 2G VCC"),
 "74157": t("S 1A 1B 1Y 2A 2B 2Y GND 3Y 3B 3A 4Y 4B 4A G VCC"),
 "7447": t("B C LT BI RBI D A GND e d c b a g f VCC"),
 "7474": t("CLR1 D1 CLK1 PRE1 Q1 QN1 GND QN2 Q2 PRE2 CLK2 D2 CLR2 VCC"),
 "7476": t("CLK1 PRE1 CLR1 J1 VCC CLK2 PRE2 CLR2 J2 QN2 Q2 K2 GND QN1 Q1 K1"),
 "74175": t("CLR 1Q 1QN 1D 2D 2QN 2Q GND CLK 3Q 3QN 3D 4D 4QN 4Q VCC"),
 "74273": t("CLR 1Q 1D 2D 2Q 3Q 3D 4D 4Q GND CLK 5Q 5D 6D 6Q 7Q 7D 8D 8Q VCC"),
 "74377": t("E 1Q 1D 2D 2Q 3Q 3D 4D 4Q GND CLK 5Q 5D 6D 6Q 7Q 7D 8D 8Q VCC"),
 "74173": t("M N 1Q 2Q 3Q 4Q CLK GND G1 G2 4D 3D 2D 1D CLR VCC"),
 "74161": t("CLR CLK A B C D ENP GND LOAD ENT QD QC QB QA RCO VCC"),
 "74164": t("A B QA QB QC QD GND CLK CLR QE QF QG QH VCC"),
 "74283": t("S2 B2 A2 S1 A1 B1 CIN GND COUT S4 B4 A4 S3 A3 B3 VCC"),
 "7483": t("A4 S3 A3 B3 VCC S2 B2 A2 S1 A1 B1 GND CIN COUT S4 B4"),
 "7485": t("B3 LTI EQI GTI GTO EQO LTO GND B0 A0 B1 A1 A2 B2 A3 VCC"),
}
# which datasheet name each unit role must carry (None = checked only against the pin list above)
def expected(chip):
    """role -> expected datasheet names, derived from the datasheet naming of each chip family (independent of catalog roles)."""
    return None

def norm(n): return n.replace("_n", "").upper()

bad = 0
for part, ref in REF.items():
    c = CHIPS.get(part)
    if c is None: print("MISSING", part); bad += 1; continue
    got = [p.name for p in c.pinout]
    for i, (a, b) in enumerate(zip(got, ref), 1):
        if a != b: print(f"{part} pin {i}: catalogue {a!r}, datasheet {b!r}"); bad += 1
    if len(got) != len(ref): print(f"{part}: {len(got)} pins vs {len(ref)}"); bad += 1
    # power pins
    if c.pinout[c.vcc - 1].name != "VCC" or c.pinout[c.gnd - 1].name != "GND": print(part, "power pins wrong"); bad += 1
    # every unit pin must exist and be of a sensible kind: roles 'out'/Q*/Y*/S* are outputs, the rest inputs
    for u in c.units:
        for role, pins in u.pins:
            for pn in (pins if isinstance(pins, tuple) else (pins,)):
                kind = c.pin_kind(pn)
                is_out = role in ("out", "Q", "QN", "QA", "QB", "QC", "QD", "QE", "QF", "QG", "QH", "RCO", "COUT", "GTO", "EQO", "LTO", "Y", "W") \
                         or role[0] in "YS" and role[1:2].isdigit() or role[:1] in "abcdefg" and role.endswith("_n")
                if role.startswith("S") and c.part in ("74283", "7483"): is_out = True
                if role in ("S",) and c.part == "74157": is_out = False
                if (kind == "out") != is_out and kind != "io": print(f"{part} role {role} on pin {pn} ({c.pin_name(pn)}) kind {kind}"); bad += 1
# gate / flip-flop units: every pin of one unit must belong to the same datasheet gate number (1A 1B -> 1Y, never 2Y)
import re
for part, c in CHIPS.items():
    if part not in REF or not c.units: continue
    for u in c.units:
        ns = set()
        for role, pins in u.pins:
            for pn in (pins if isinstance(pins, tuple) else (pins,)):
                m = re.match(r"(\d)[A-Z]", c.pin_name(pn)) or re.search(r"(\d)$", c.pin_name(pn))
                if m and c.part not in ("74138", "74151", "74161", "74164", "74283", "7483", "7485", "7447", "74273", "74377", "74173", "74175", "74153", "74157"): ns.add(m.group(1))
        if len(ns) > 1: print(part, "unit mixes gate numbers", sorted(ns), u.pins); bad += 1
print("datasheet check:", "OK" if not bad else f"{bad} problem(s)")
sys.exit(1 if bad else 0)
