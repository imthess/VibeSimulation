"""The circuits from the NI Multisim screenshots (dev/multisim_screens/*.json, built here) against the numbers Multisim printed.
Tolerances are what the models can honestly reach: parts with a name in Multisim (1N4735A, BD135, IRF540) are matched by their parameters here (zener vz 5.07, BJT bf 120, MOSFET vto 2 / kp 2.45),
and 1N4007 is the datasheet model (IS, N) without series resistance, so its forward drop at 9 mA is 36 mV higher than Multisim's."""
import sys, os, json
HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.workspaces.multisim.core.netlist import parse
import vibesimulation.workspaces.multisim.analysis.transient as TR
fails = []; n = 0
def check(ok, what):
    global n; n += 1
    if not ok: fails.append(what); print("FAIL", what)
def load(name, **set_):
    d = json.load(open(os.path.join(HERE, "multisim_screens", name + ".json")))
    for c in d["components"]:
        for k, v in set_.get(c["id"], {}).items(): c[k] = v
    nl, e = parse(json.dumps(d)); assert not e, e; assert not nl.validate(), nl.validate(); return nl
def close(a, b, tol, what): check(abs(a - b) <= tol, f"{what}: ours {a:.5f}, Multisim {b:.5f} (allowed {tol})")
v, _ = load("sim1.1_diode_resistor").solve(); close(v["1"] - v["2"], 9.349, 0.05, "1.1 voltage across R1"); close(v["2"], 0.651425, 0.04, "1.1 diode forward voltage")
ref = {"sim3.1_zener_regulator": {"2": {10: 5.12629}}, "sim3.2_zener_two_resistors": {"2": {10: 5.12490}, "3": {10: 5.01458}}, "sim3.3_zener_load_1k": {"2": {10: 5.11206}}}
for name, nets in ref.items():
    for net, pts in nets.items():
        for e, r in pts.items(): nl = load(name, V1={"value": str(e)}); close(nl.solve()[0][net], r, 0.01, f"{name} V({net}) at {e} V")
for e, a, b in ((5, 4.78016, 4.67726), (6, 5.07376, 4.96454)):           # sweep points below / at the knee: the zener hardly conducts, so this is plain resistor arithmetic
    v, _ = load("sim3.2_zener_two_resistors", V1={"value": str(e)}).solve(); close(v["2"], a, 0.008, f"3.2 V(2) at {e} V"); close(v["3"], b, 0.008, f"3.2 V(3) at {e} V")
for e, r in ((5, 3.60947), (6, 4.33136)):
    v, _ = load("sim3.3_zener_load_1k", V1={"value": str(e)}).solve(); close(v["2"], r, 1e-4, f"3.3 V(2) at {e} V (resistors only)")
v, _ = load("sim6.1_bjt_fixed_bias").solve(); close(v["3"], 8.256, 0.15, "6.1 BD135 collector voltage")
v, _ = load("sim6.2_bjt_divider_bias").solve(); close(v["3"], 9.12, 0.1, "6.2 collector voltage"); close(v["3"] - v["5"], 8.064, 0.15, "6.2 collector-emitter voltage")
for name, vdd, r in (("sim7.1_mosfet_vdd15", 15, 770.81e-6), ("sim7.2_mosfet_vdd20", 20, 1027.75e-6)):
    v, _ = load(name).solve(); close(v["2"], r, 6e-5, f"{name} Vds (triode, a few millivolts)")
nl = load("sim2.1_half_wave_rectifier"); r = TR.run(nl, 40e-3, 40000); k = min(range(len(r["t"])), key=lambda i: abs(r["t"][i] - 36.051e-3))
close(r["V"]["2"][k], 4.318, 0.06, "2.1 output at 36.051 ms"); close(r["V"]["1"][k], 1.582, 0.01, "2.1 source at 36.051 ms")
r = TR.run(load("sim2.2_bridge_rectifier"), 40e-3, 40000); k = min(range(len(r["t"])), key=lambda i: abs(r["t"][i] - 4e-3))
close(r["V"]["2"][k], 3.73, 0.1, "2.2 bridge output at 4 ms"); close(max(r["V"]["1"]), 4.3, 0.12, "2.2 V(1) peak"); close(min(r["V"]["1"]), -0.7, 0.05, "2.2 V(1) minimum")
for Vb, lo in ((1.25, -3.4), (2.5, -2.0), (3.75, -1.0)):
    r = TR.run(load("sim4.1_series_clipper", V1={"value": str(Vb)}), 5e-3, 5000); close(min(r["V"]["3"]), lo, 0.2, f"4.1 clipped minimum with {Vb} V")
for Vb, hi in ((0, 0.4), (1.25, 1.575), (2.5, 2.85), (3.75, 4.05)):
    r = TR.run(load("sim4.2_diode_clamp", V1={"value": str(Vb)}), 5e-3, 5000); close(max(r["V"]["3"]), hi, 0.15, f"4.2 clamped maximum with {Vb} V")
print("multisim_screens_test:", "ALL OK" if not fails else f"{len(fails)} failed", f"({n} checks)"); sys.exit(1 if fails else 0)
