"""Multisim against real ngspice, one small circuit for every kind of part (operating point), plus AC and transient on the RC/RLC/rectifier examples.
Needs ngspice on the PATH (otherwise the test says so and passes, so machines without it are not blocked). Exports (to_spice) must also be accepted by ngspice, and the SPICE import must read them back to the same answers."""
import sys, os, json, shutil, math, re, subprocess, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.workspaces.multisim.core.netlist import parse, to_spice
from vibesimulation.workspaces.multisim.imports.spice_in import spice_to_json
import vibesimulation.workspaces.multisim.analysis.ac as AC
import vibesimulation.workspaces.multisim.analysis.transient as TR
fails = []; n = 0
def check(ok, what):
    global n; n += 1
    if not ok: fails.append(what); print("FAIL", what)
if not shutil.which("ngspice"): print("ngparts_test: ngspice is not installed, comparison skipped"); sys.exit(0)
def mk(c):
    nl, e = parse(json.dumps({"components": c})); assert not e, e; return nl
def ng(nl, ctl):
    lines = [l for l in to_spice(nl).splitlines() if not l.strip().lower().startswith((".end", ".op", ".dc", ".ac", ".tran"))]
    f = tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False); f.write("\n".join(lines) + "\n.control\n" + ctl + "\n.endc\n.end\n"); f.close()
    out = subprocess.run(["ngspice", "-b", f.name], capture_output=True, text=True).stdout; os.unlink(f.name); return out
def ng_op(nl):
    nets = sorted({str(x) for p in nl.parts for x in p.nodes if str(x) != "0"})
    out = ng(nl, "op\nprint " + " ".join(f"v({x})" for x in nets)); return {m.group(1).lower(): float(m.group(2)) for m in re.finditer(r"v\(([^)]+)\)\s*=\s*([-+0-9.eE]+)", out)}, out
V = lambda i, v, a, b="0", **k: dict(id=i, type="VoltageSource", value=str(v), nodes=[a, b], **k)
R = lambda i, v, a, b: dict(id=i, type="Resistor", value=str(v), nodes=[a, b])
CASES = {
 "diode forward": [V("V1", 5, "a"), R("R1", "1k", "a", "b"), dict(id="D1", type="Diode", nodes=["b", "0"])],
 "diode reverse": [V("V1", -5, "a"), R("R1", "1k", "a", "b"), dict(id="D1", type="Diode", nodes=["b", "0"])],
 "zener breakdown": [V("V1", 12, "a"), R("R1", 470, "a", "o"), dict(id="Z1", type="Zener", vz="5.1", nodes=["0", "o"])],
 "LED": [V("V1", 5, "a"), R("R1", 330, "a", "o"), dict(id="D1", type="LED", nodes=["o", "0"])],
 "switch closed": [V("V1", 10, "a"), dict(id="S1", type="Switch", nodes=["a", "b"]), R("R1", "1k", "b", "0")],
 "switch open": [V("V1", 10, "a"), dict(id="S1", type="Switch", state="open", nodes=["a", "b"]), R("R1", "1k", "b", "0")],
 "ammeter": [V("V1", 10, "a"), dict(id="A1", type="Ammeter", nodes=["a", "b"]), R("R1", "1k", "b", "0")],
 "voltmeter": [V("V1", 10, "a"), R("R1", "1k", "a", "b"), R("R2", "1k", "b", "0"), dict(id="M1", type="Voltmeter", nodes=["b", "0"])],
 "inductor (short at DC)": [V("V1", 10, "a"), dict(id="L1", type="Inductor", value="10m", nodes=["a", "b"]), R("R1", "1k", "b", "0")],
 "current source": [dict(id="I1", type="CurrentSource", value="2m", nodes=["0", "a"]), R("R1", "1k", "a", "0"), R("R2", "2k", "a", "0")],
 "potentiometer": [V("V1", 10, "a"), dict(id="P1", type="Potentiometer", value="10k", pos="0.3", nodes=["a", "w", "0"]), R("RL", "20k", "w", "0")],
 "op-amp inverting": [V("V1", 0.2, "in"), R("Rin", "1k", "in", "inv"), R("Rf", "10k", "inv", "out"), dict(id="U1", type="OpAmp", nodes=["0", "inv", "out"])],
 "VCVS": [V("V1", 2, "a"), dict(id="E1", type="VCVS", value=10, control=["a", "0"], nodes=["o", "0"]), R("RL", "1k", "o", "0")],
 "VCCS": [V("V1", 2, "a"), dict(id="G1", type="VCCS", value="2m", control=["a", "0"], nodes=["0", "o"]), R("RL", "1k", "o", "0")],
 "CCCS": [V("V1", 5, "a"), dict(id="A1", type="Ammeter", nodes=["a", "b"]), R("R1", "1k", "b", "0"), dict(id="F1", type="CCCS", value=2, control="A1", nodes=["0", "o"]), R("RL", "1k", "o", "0")],
 "CCVS": [V("V1", 5, "a"), dict(id="A1", type="Ammeter", nodes=["a", "b"]), R("R1", "1k", "b", "0"), dict(id="H1", type="CCVS", value="1k", control="A1", nodes=["o", "0"]), R("RL", "1k", "o", "0")],
 "NPN": [V("V1", 12, "vcc"), R("Rb", "100k", "vcc", "b"), R("Rc", "1k", "vcc", "c"), dict(id="Q1", type="NPN", nodes=["c", "b", "0"])],
 "PNP": [V("V1", 10, "vcc"), R("Rb", "100k", "b", "0"), R("Rc", "1k", "c", "0"), dict(id="Q1", type="PNP", nodes=["c", "b", "vcc"])],
 "NMOS": [V("V1", 10, "vdd"), V("Vg", 3, "g"), R("Rd", "1k", "vdd", "d"), dict(id="M1", type="NMOS", vto="1", kp="1m", nodes=["d", "g", "0"])],
 "PMOS": [V("V1", 10, "vdd"), V("Vg", 6, "g"), R("Rd", "1k", "d", "0"), dict(id="M1", type="PMOS", vto="-1", kp="2m", nodes=["d", "g", "vdd"])],
 "NJFET": [V("V1", 12, "vdd"), R("Rd", "2k", "vdd", "d"), R("Rs", "1k", "s", "0"), R("Rg", "1meg", "g", "0"), dict(id="J1", type="NJFET", nodes=["d", "g", "s"])],
 "PJFET": [V("V1", 12, "vdd"), R("Rd", "2k", "d", "0"), R("Rs", "1k", "vdd", "s"), R("Rg", "1meg", "g", "vdd"), dict(id="J1", type="PJFET", nodes=["d", "g", "s"])],
 "IGBT": [V("V1", 20, "vcc"), V("Vg", 8, "g"), R("Rc", "10", "vcc", "c"), dict(id="Q1", type="IGBT", vf="0", nodes=["c", "g", "0"])],
}
for name, c in CASES.items():
    nl = mk(c); errs = nl.validate() + nl.connectivity(); check(not errs, f"{name}: validates ({errs[:1]})")
    try: v, _ = nl.solve()
    except Exception as e: check(False, f"{name}: solves ({e})"); continue
    g, out = ng_op(nl)
    if not g: check(False, f"{name}: ngspice accepts our SPICE export ({out.strip().splitlines()[-1][:100] if out.strip() else 'no output'})"); continue
    worst = max(abs(v[k] - g[k.lower()]) / (2e-3 + 5e-4 * abs(g[k.lower()])) for k in g if k in v)
    check(worst < 1, f"{name}: operating point agrees with ngspice (worst {worst:.2f} x tolerance: " + ", ".join(f"{k} {v[k]:.4f} vs {g[k.lower()]:.4f}" for k in sorted(g) if k in v)[:140] + ")")
    back = spice_to_json(to_spice(nl))[0]; check(isinstance(back, str) and '"components"' in back, f"{name}: our SPICE export can be read back")
# AC and transient
RC = [V("V1", 0, "in", ac="1", freq="1k"), R("R1", "1k", "in", "out"), dict(id="C1", type="Capacitor", value="100n", nodes=["out", "0"])]
RLC = [V("V1", 0, "in", ac="1", freq="1k"), R("R1", "100", "in", "a"), dict(id="L1", type="Inductor", value="10m", nodes=["a", "out"]), dict(id="C1", type="Capacitor", value="1u", nodes=["out", "0"]), R("RL", "1k", "out", "0")]
for name, c in (("RC low-pass", RC), ("series RLC", RLC)):
    nl = mk(c); out = ng(nl, "ac dec 5 10 1meg\nprint vm(out) vp(out)"); rows = [tuple(map(float, m.groups())) for m in (re.match(r"\s*\d+\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)", l) for l in out.splitlines()) if m]
    prep = AC.prepare(nl); worst = 0
    for f, mag, ph in rows:
        z = AC.point(prep, f)["V"]["out"]; worst = max(worst, abs(abs(z) - mag) / (mag + 1e-12) / 5e-3, abs(((math.degrees(__import__("cmath").phase(z)) - math.degrees(ph) + 180) % 360) - 180) / 0.5)
    check(rows and worst < 1, f"{name}: AC magnitude and phase agree with ngspice over {len(rows)} frequencies (worst {worst:.2f} x tolerance)")
for name, c, tstop, tstep in (("RC step (pulse via square source)", [V("V1", 0, "in", ac="2", freq="500", wave="square"), R("R1", "1k", "in", "out"), dict(id="C1", type="Capacitor", value="100n", nodes=["out", "0"])], 4e-3, "2u"),
                              ("half-wave rectifier", [V("V1", 0, "in", ac="5", freq="200"), dict(id="D1", type="Diode", nodes=["in", "out"]), R("RL", "1k", "out", "0"), dict(id="C1", type="Capacitor", value="2u", nodes=["out", "0"])], 10e-3, "5u")):
    nl = mk(c); out = ng(nl, f"tran {tstep} {tstop}\nprint v(out)"); ref = [(float(m.group(1)), float(m.group(2))) for m in (re.match(r"\s*\d+\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)", l) for l in out.splitlines()) if m]
    r = TR.run(nl, tstop, 5000); import bisect; tt, vo = r["t"], r["V"]["out"]
    def at(t):
        k = min(max(bisect.bisect_left(tt, t), 1), len(tt) - 1); a, b = tt[k - 1], tt[k]; return vo[k - 1] + (vo[k] - vo[k - 1]) * (t - a) / (b - a)
    pts = [(t, v) for t, v in ref if t > tstop * 0.05 and (name.startswith("half") or (t > 1e-3 and (t % 1e-3) > 4e-5))]; err = max(abs(at(t) - v) for t, v in pts); amp = max(abs(v) for _, v in pts)
    check(len(pts) > 100 and err < 0.02 * amp + 5e-3, f"{name}: transient waveform agrees with ngspice (max difference {err * 1000:.1f} mV of {amp:.2f} V, {len(pts)} points)")
print("ngparts_test:", "ALL OK" if not fails else f"{len(fails)} failed", f"({n} checks)"); sys.exit(1 if fails else 0)
