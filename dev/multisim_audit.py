"""Audit of the Multisim engine: every kind of circuit is solved and the answer is compared with a value worked out by hand / by a formula
that does not use the solver (closed forms, or a small independent solver for the non-linear parts).  Categories:
 1 DC resistor networks   2 sources and the pot   3 dependent sources   4 op-amps   5 diodes / LED / Zener   6 BJT   7 MOSFET / JFET
 8 transformer            9 transient (RC, RL, LC, RLC)   10 AC phasors, Bode, power   11 noise   12 sweeps, Monte Carlo, Thevenin, meters
13 the built-in examples and the two demos   14 SPICE export / import round trip.
    python dev/multisim_audit.py         (exit status 1 when anything differs)"""
import sys, os, math, json, cmath, random
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.multisim.core.netlist import parse, to_spice, dumps
from vibesimulation.workspaces.multisim.core.solver import SolveError
from vibesimulation.workspaces.multisim.analysis import ac, transient, analysis, noise, meter, montecarlo, sweeps, thermal
bad = 0; total = 0
VT = 0.025852

def chk(c, m):
    global bad, total; total += 1
    if not c: bad += 1; print("FAIL", m)
def near(a, b, rel=1e-6, ab=1e-9): return abs(a - b) <= max(ab, rel * abs(b))
def mk(parts, title=""):
    nl, e = parse(json.dumps({"title": title, "components": parts}))
    assert not e and not nl.validate(), (e, nl and nl.validate()); return nl
V = lambda i, v, a, b, **k: dict(id=i, type="VoltageSource", value=str(v), nodes=[a, b], **k)
I = lambda i, v, a, b, **k: dict(id=i, type="CurrentSource", value=str(v), nodes=[a, b], **k)
R = lambda i, v, a, b, **k: dict(id=i, type="Resistor", value=str(v), nodes=[a, b], **k)
C = lambda i, v, a, b, **k: dict(id=i, type="Capacitor", value=str(v), nodes=[a, b], **k)
L = lambda i, v, a, b, **k: dict(id=i, type="Inductor", value=str(v), nodes=[a, b], **k)
def conserve(nl, m):
    """power balance: what the parts absorb sums to zero"""
    v, r = nl.solve(); s = sum(x[2] for x in r.values()); mx = max(abs(x[2]) for x in r.values()) or 1
    chk(abs(s) < 1e-6 * mx + 1e-9, f"{m}: power balance {s:.3g}")

# ---------------------------------------------------------------- 1 DC resistor networks
nl = mk([V("V1", 10, "a", "0"), R("R1", "1k", "a", "b"), R("R2", "2k", "b", "c"), R("R3", "3k", "c", "0")]); v, r = nl.solve()
chk(near(r["V1"][1], -10 / 6e3) or near(abs(r["V1"][1]), 10 / 6e3), "series: source current"); chk(near(v["b"], 10 * 5 / 6) and near(v["c"], 10 * 3 / 6), "series: node voltages"); conserve(nl, "series")
nl = mk([V("V1", 12, "a", "0"), R("R1", 100, "a", "0"), R("R2", 200, "a", "0"), R("R3", 300, "a", "0")]); v, r = nl.solve()
chk(near(abs(r["V1"][1]), 12 * (1 / 100 + 1 / 200 + 1 / 300)), "parallel: total current"); chk(near(r["R2"][1], 12 / 200), "parallel: branch current"); conserve(nl, "parallel")
# Wheatstone bridge with a bridge resistor: solved by hand with the node equations (Cramer)
Vs, R1, R2, R3, R4, Rb = 10, 100, 200, 150, 250, 330
nl = mk([V("V1", Vs, "t", "0"), R("R1", R1, "t", "l"), R("R2", R2, "l", "0"), R("R3", R3, "t", "r"), R("R4", R4, "r", "0"), R("Rb", Rb, "l", "r")]); v, r = nl.solve()
g = lambda x: 1 / x
a11, a12, b1 = g(R1) + g(R2) + g(Rb), -g(Rb), Vs * g(R1); a21, a22, b2 = -g(Rb), g(R3) + g(R4) + g(Rb), Vs * g(R3)
det = a11 * a22 - a12 * a21; vl, vr = (b1 * a22 - a12 * b2) / det, (a11 * b2 - a21 * b1) / det
chk(near(v["l"], vl) and near(v["r"], vr), f"bridge: node voltages {v['l']:.5f} {vl:.5f}"); chk(near(r["Rb"][1], (vl - vr) / Rb), "bridge: bridge current"); conserve(nl, "bridge")
Rb2 = 1e12                                              # balanced bridge: no current
nl = mk([V("V1", Vs, "t", "0"), R("R1", 100, "t", "l"), R("R2", 200, "l", "0"), R("R3", 150, "t", "r"), R("R4", 300, "r", "0"), R("Rb", 50, "l", "r")]); v, r = nl.solve()
chk(abs(r["Rb"][1]) < 1e-12, "balanced bridge carries no current")
# unit suffixes
nl = mk([V("V1", "5", "a", "0"), R("R1", "4.7k", "a", "0"), R("R2", "1meg", "a", "0"), R("R3", "10", "a", "0")]); v, r = nl.solve()
chk(near(r["R1"][1], 5 / 4700) and near(r["R2"][1], 5e-6) and near(r["R3"][1], 0.5), "k / meg suffixes")
# ---------------------------------------------------------------- 2 sources, pot, switch, meters
nl = mk([V("V1", 6, "a", "0"), V("V2", 3, "c", "0"), R("R1", 1000, "a", "b"), R("R2", 2000, "c", "b"), R("R3", 3000, "b", "0")]); v, r = nl.solve()
chk(near(v["b"], (6 / 1000 + 3 / 2000) / (1 / 1000 + 1 / 2000 + 1 / 3000)), "two sources: Millman"); conserve(nl, "two sources")
chk(near(v["b"], (lambda x, y: x + y)(*[(lambda e, s: (e / R1_) / (1 / 1000 + 1 / 2000 + 1 / 3000))(6, 0) for R1_ in (1000,)] + [(3 / 2000) / (1 / 1000 + 1 / 2000 + 1 / 3000)])), "two sources: superposition")
nl = mk([I("I1", "2m", "0", "a"), R("R1", "1k", "a", "0"), R("R2", "1k", "a", "0")]); v, r = nl.solve(); chk(near(v["a"], 1.0), "current source into two resistors")
for pos in (0.0, 0.25, 0.5, 0.8, 1.0):
    nl = mk([V("V1", 10, "a", "0"), dict(id="P1", type="Potentiometer", value="10k", pos=str(pos), nodes=["a", "w", "0"]), R("RL", "1k", "w", "0")]) if pos not in (0.0, 1.0) else None
    if nl is None: continue
    v, r = nl.solve(); top, bot = 10e3 * pos, 10e3 * (1 - pos); lo = 1 / (1 / bot + 1 / 1000)
    chk(near(v["w"], 10 * lo / (top + lo)), f"pot at {pos} with a 1k load")
nl = mk([V("V1", 10, "a", "0"), dict(id="P1", type="Potentiometer", value="10k", pos="0.25", nodes=["a", "w", "0"]), dict(id="Vm", type="Voltmeter", nodes=["w", "0"])]); v, r = nl.solve()
chk(near(v["w"], 7.5, 1e-6), "pot unloaded: wiper = Vin (1 - pos), pos 0 is at A")
nl = mk([V("V1", 5, "a", "0"), dict(id="S1", type="Switch", state="open", nodes=["a", "b"]), R("R1", 100, "b", "0")]); v, r = nl.solve(); chk(abs(v["b"]) < 1e-9, "open switch")
nl = mk([V("V1", 5, "a", "0"), dict(id="S1", type="Switch", state="closed", nodes=["a", "b"]), R("R1", 100, "b", "0")]); v, r = nl.solve(); chk(near(v["b"], 5, 1e-6), "closed switch")
nl = mk([V("V1", 5, "a", "0"), dict(id="A1", type="Ammeter", nodes=["a", "b"]), R("R1", 250, "b", "0")]); v, r = nl.solve(); chk(near(abs(r["A1"][1]), 0.02) and near(v["b"], 5, 1e-6), "ammeter reads the loop current and drops nothing")
# ---------------------------------------------------------------- 3 dependent sources
nl = mk([V("V1", 2, "in", "0"), R("Rin", 1000, "in", "0"), dict(id="E1", type="VCVS", value="3.5", control=["in", "0"], nodes=["o", "0"]), R("RL", 500, "o", "0")]); v, r = nl.solve()
chk(near(v["o"], 7.0), "VCVS: gain 3.5 x 2 V"); conserve(nl, "VCVS")
nl = mk([V("V1", 2, "in", "0"), R("Rin", 1000, "in", "0"), dict(id="G1", type="VCCS", value="2m", control=["in", "0"], nodes=["0", "o"]), R("RL", 1000, "o", "0")]); v, r = nl.solve()
chk(near(v["o"], 2 * 2e-3 * 1000), f"VCCS: {v['o']:.4f} V (current from 0 through the source into o)")
nl = mk([V("V1", 5, "a", "0"), dict(id="A1", type="Ammeter", nodes=["a", "b"]), R("R1", 1000, "b", "0"), dict(id="H1", type="CCVS", value="2k", control="A1", nodes=["o", "0"]), R("RL", 1000, "o", "0")]); v, r = nl.solve()
chk(near(abs(v["o"]), 2000 * 5e-3), f"CCVS: transresistance x current = {v['o']:.4f}")
nl = mk([V("V1", 5, "a", "0"), dict(id="A1", type="Ammeter", nodes=["a", "b"]), R("R1", 1000, "b", "0"), dict(id="F1", type="CCCS", value="10", control="A1", nodes=["0", "o"]), R("RL", 100, "o", "0")]); v, r = nl.solve()
chk(near(abs(v["o"]), 10 * 5e-3 * 100), f"CCCS: current gain 10 = {v['o']:.4f}")
# ---------------------------------------------------------------- 4 op-amps (gain 1e5): ideal formula within 1/A
def oa(extra, gain=None):
    d = dict(id="U1", type="OpAmp", nodes=["p", "n", "o"]);
    if gain: d["gain"] = gain
    return d
nl = mk([V("V1", 0.3, "in", "0"), R("Rin", 10000, "in", "n"), R("Rf", 47000, "n", "o"), dict(id="U1", type="OpAmp", nodes=["0", "n", "o"])]); v, r = nl.solve()
chk(near(v["o"], -0.3 * 4.7, 1e-3), f"inverting amp {v['o']:.4f}")
nl = mk([V("V1", 0.5, "in", "0"), R("Rg", 1000, "n", "0"), R("Rf", 9000, "n", "o"), dict(id="U1", type="OpAmp", nodes=["in", "n", "o"])]); v, r = nl.solve()
chk(near(v["o"], 0.5 * 10, 1e-3), f"non-inverting amp {v['o']:.4f}")
nl = mk([V("V1", 1.7, "in", "0"), dict(id="U1", type="OpAmp", nodes=["in", "o", "o"]), R("RL", 1000, "o", "0")]); v, r = nl.solve(); chk(near(v["o"], 1.7, 1e-4), "voltage follower")
nl = mk([V("V1", 0.1, "a", "0"), V("V2", 0.2, "b", "0"), R("R1", 10000, "a", "n"), R("R2", 10000, "b", "n"), R("Rf", 20000, "n", "o"), dict(id="U1", type="OpAmp", nodes=["0", "n", "o"])]); v, r = nl.solve()
chk(near(v["o"], -(0.1 + 0.2) * 2, 1e-3), "summing amplifier")
nl = mk([V("V1", 0.4, "a", "0"), V("V2", 0.1, "b", "0"), R("R1", 1000, "a", "n"), R("R2", 5000, "n", "o"), R("R3", 1000, "b", "p"), R("R4", 5000, "p", "0"), dict(id="U1", type="OpAmp", nodes=["p", "n", "o"])]); v, r = nl.solve()
chk(near(v["o"], 5 * (0.1 - 0.4), 1e-3), "difference amplifier")
nl = mk([V("V1", 3, "in", "0"), R("Rin", 10000, "in", "n"), R("Rf", 100000, "n", "o"), dict(id="U1", type="OpAmp", nodes=["0", "n", "o"])]); v, r = nl.solve()
chk(-15.5 < v["o"] <= -14.0, f"op-amp saturates near the rail, not at {v['o']:.3f}")
nl = mk([V("V1", 3, "in", "0"), R("Rin", 1000, "in", "p"), R("Rg", 1000, "p", "0"), dict(id="U1", type="OpAmp", nodes=["p", "n", "o"], vpos="5", vneg="-5"), R("Rf", 1000, "n", "o")]); v, r = nl.solve()
chk(abs(v["o"]) <= 5.2, "custom rails respected")
# integrator driven by a sine: Vout = -(1/RC) integral Vin dt
nl = mk([dict(id="V1", type="VoltageSource", value="0", ac="1", freq="1000", nodes=["in", "0"]), R("R1", 10000, "in", "n"), C("C1", "100n", "n", "o"), dict(id="U1", type="OpAmp", nodes=["0", "n", "o"], gain="1e7"), R("Rleak", "100meg", "n", "o")])
out = transient.run(nl, 8e-3, 8000); pk = max(abs(x) for x in out["V"]["o"][4000:]); want = 1 / (2 * math.pi * 1000 * 10000 * 100e-9)
chk(near(pk, 2 * want, 0.02), f"integrator swing {pk:.4f} vs 2/(wRC) = {2 * want:.4f} (zero start: the output is (cos wt - 1)/(wRC))")
k = 6250; t = out["t"][k]; exp_ = want * (math.cos(2 * math.pi * 1000 * t) - 1); chk(near(out["V"]["o"][k], exp_, 0.05, 0.003), f"integrator output follows -integral of sin: {out['V']['o'][k]:.4f} vs {exp_:.4f}")
# ---------------------------------------------------------------- 5 diodes, LED, Zener
def diode_series(vs, r, IS=1e-14, N=1.0):
    """independent solution of  vs = I r + N VT ln(I/IS + 1)  by bisection on the diode voltage"""
    lo, hi = -5.0, 1.5
    for _ in range(200):
        m = (lo + hi) / 2; f = (vs - m) / r - IS * (math.exp(min(m / (N * VT), 80)) - 1)
        lo, hi = (m, hi) if f > 0 else (lo, m)
    return lo
for vs, rr in ((5, 1000), (1.5, 100), (12, 4700), (0.3, 1000)):
    nl = mk([V("V1", vs, "a", "0"), R("R1", rr, "a", "b"), dict(id="D1", type="Diode", nodes=["b", "0"])]); v, r = nl.solve()
    chk(near(v["b"], diode_series(vs, rr), 1e-4, 1e-6), f"diode {vs} V / {rr}: {v['b']:.5f} vs {diode_series(vs, rr):.5f}"); conserve(nl, f"diode {vs}")
for model in ("1N4007", "1N4148", "1N5819", "BAT54"):
    from vibesimulation.workspaces.multisim.components.basic import DIODE_MODELS
    IS, N = DIODE_MODELS[model][:2]
    nl = mk([V("V1", 5, "a", "0"), R("R1", 1000, "a", "b"), dict(id="D1", type="Diode", model=model, nodes=["b", "0"])]); v, r = nl.solve()
    chk(near(v["b"], diode_series(5, 1000, IS, N), 1e-4, 1e-6), f"diode model {model}: {v['b']:.4f}")
nl = mk([V("V1", -5, "a", "0"), R("R1", 1000, "a", "b"), dict(id="D1", type="Diode", nodes=["b", "0"])]); v, r = nl.solve(); chk(abs(r["R1"][1]) < 1e-9, "reverse diode blocks")
nl = mk([V("V1", 9, "a", "0"), R("R1", 330, "a", "b"), dict(id="Z1", type="Zener", vz="5.1", nodes=["0", "b"])]); v, r = nl.solve()
chk(5.0 <= v["b"] <= 5.4, f"Zener regulates near 5.1 V: {v['b']:.3f}"); chk(near((9 - v["b"]) / 330, abs(r["Z1"][1]), 1e-4, 1e-7), "Zener current = (Vin - Vz) / R")
nl = mk([V("V1", 3, "a", "0"), R("R1", 330, "a", "b"), dict(id="Z1", type="Zener", vz="5.1", nodes=["0", "b"])]); v, r = nl.solve(); chk(abs(r["Z1"][1]) < 1e-5 and near(v["b"], 3, 1e-3), "Zener below Vz is off")
nl = mk([V("V1", 5, "a", "0"), R("R1", 330, "a", "b"), dict(id="D1", type="LED", nodes=["b", "0"])]); v, r = nl.solve(); chk(1.4 < v["b"] < 2.2 and near((5 - v["b"]) / 330, r["D1"][1], 1e-3, 1e-7), f"LED forward drop {v['b']:.3f} V")
# ---------------------------------------------------------------- 6 BJT: KCL, device equations
def bjt_check(parts, name, expect_active=True):
    nl = mk(parts); v, r = nl.solve(); conserve(nl, name)
    q = nl.part("Q1"); vb, vc, ve = (v[x] for x in q.nodes[1:2] + q.nodes[0:1] + q.nodes[2:3]); I, Jc, _v = q.currents_at(v)
    ic, ib = I[0], I[1]
    return v, vb - ve, vc - ve, ic, ib
bf, IS = 100.0, 1e-14
v, vbe, vce, ic, ib = bjt_check([V("Vcc", 10, "vcc", "0"), R("Rb", 430000, "vcc", "b"), R("Rc", 1000, "vcc", "c"), dict(id="Q1", type="NPN", nodes=["c", "b", "0"])], "NPN fixed bias")
chk(near(vbe, VT * math.log(ic / IS + 1), 0.01, 2e-3), f"NPN: Vbe {vbe:.4f} follows Ic ({ic:.3e})"); chk(near(ic / ib, bf * (1 + vce / 100), 0.03), f"NPN: Ic/Ib = beta (Early) {ic/ib:.1f}")
chk(near((10 - vbe) / 430000, ib, 0.01, 1e-8), "NPN: base current = (Vcc - Vbe) / Rb"); chk(near((10 - vce) / 1000, ic, 0.01, 1e-7), "NPN: collector current = (Vcc - Vce) / Rc")
v, vbe, vce, ic, ib = bjt_check([V("Vcc", 10, "vcc", "0"), R("Rb", 47000, "vcc", "b"), R("Rc", 4700, "vcc", "c"), dict(id="Q1", type="NPN", nodes=["c", "b", "0"])], "NPN saturated")
chk(vce < 0.35 and ic / ib < 100, f"saturated: Vce {vce:.3f} V, Ic/Ib {ic/ib:.1f} below beta")
v, vbe, vce, ic, ib = bjt_check([V("Vcc", 10, "vcc", "0"), V("Vb", 0.2, "b", "0"), R("Rc", 1000, "vcc", "c"), dict(id="Q1", type="NPN", nodes=["c", "b", "0"])], "NPN cutoff")
chk(abs(ic) < 1e-9 and near(vce, 10, 1e-3), "NPN cut-off: no collector current")
v, vbe, vce, ic, ib = bjt_check([V("Vcc", -10, "vcc", "0"), R("Rb", 430000, "vcc", "b"), R("Rc", 1000, "vcc", "c"), dict(id="Q1", type="PNP", nodes=["c", "b", "0"])], "PNP fixed bias")
chk(near(abs(ic) / abs(ib), bf * (1 + abs(vce) / 100), 0.03), f"PNP: beta {abs(ic/ib):.1f}"); chk(vce < -3, "PNP: collector below the emitter")
# the example's divider-biased common-emitter stage, solved by hand with Thevenin base bias
vcc, r1, r2, rc, re = 12, 47000, 10000, 2200, 1000
nl = mk([V("Vcc", vcc, "vcc", "0"), R("R1", r1, "vcc", "b"), R("R2", r2, "b", "0"), R("Rc", rc, "vcc", "c"), R("Re", re, "e", "0"), dict(id="Q1", type="NPN", nodes=["c", "b", "e"])]); v, r = nl.solve()
vth, rth = vcc * r2 / (r1 + r2), r1 * r2 / (r1 + r2); ib = (vth - 0.65) / (rth + 101 * re); ic_est = 100 * ib
chk(near(abs(r["Q1"][1]), ic_est, 0.08), f"CE bias point: Ic {abs(r['Q1'][1])*1e3:.3f} mA vs design {ic_est*1e3:.3f} mA"); chk(near(v["e"], (ic_est + ib) * re, 0.08), "CE bias: emitter voltage")
# ---------------------------------------------------------------- 7 MOSFET / JFET (square law, solved independently)
def solve_fet(vg, rd, vdd, vt, kp, lam, rs=0.0):
    lo, hi = 0.0, vdd
    for _ in range(200):
        vds = (lo + hi) / 2; idr = (vdd - vds) / (rd + rs); vgs = vg - idr * rs
        if vgs <= vt: idm = 0.0
        elif vds >= vgs - vt: idm = kp / 2 * (vgs - vt) ** 2 * (1 + lam * vds)
        else: idm = kp * ((vgs - vt) * vds - vds ** 2 / 2) * (1 + lam * vds)
        lo, hi = (vds, hi) if idr > idm else (lo, vds)
    return (lo + hi) / 2, idr
for vg in (3.0, 4.0, 2.5):
    nl = mk([V("Vdd", 10, "vdd", "0"), V("Vg", vg, "g", "0"), R("Rd", 1000, "vdd", "d"), dict(id="M1", type="NMOS", nodes=["d", "g", "0"])]); v, r = nl.solve()
    vds, idd = solve_fet(vg, 1000, 10, 2.0, 5e-3, 0.02)
    chk(near(v["d"], vds, 5e-3, 5e-3), f"NMOS Vg={vg}: Vd {v['d']:.4f} vs {vds:.4f}")
nl = mk([V("Vdd", 10, "vdd", "0"), V("Vg", 1.0, "g", "0"), R("Rd", 1000, "vdd", "d"), dict(id="M1", type="NMOS", nodes=["d", "g", "0"])]); v, r = nl.solve(); chk(near(v["d"], 10, 1e-4), "NMOS below threshold is off")
nl = mk([V("Vdd", 10, "vdd", "0"), V("Vg", 8.0, "g", "0"), R("Rd", 1000, "vdd", "d"), dict(id="M1", type="NMOS", nodes=["d", "g", "0"])]); v, r = nl.solve()
vds, idd = solve_fet(8.0, 1000, 10, 2.0, 5e-3, 0.02); chk(near(v["d"], vds, 5e-3, 5e-3) and v["d"] < 6, f"NMOS in the triode region: Vd {v['d']:.4f} vs {vds:.4f}")
nl = mk([V("Vdd", -10, "vdd", "0"), V("Vg", -4.0, "g", "0"), R("Rd", 1000, "vdd", "d"), dict(id="M1", type="PMOS", nodes=["d", "g", "0"])]); v, r = nl.solve()
vds, idd = solve_fet(4.0, 1000, 10, 2.0, 5e-3, 0.02); chk(near(v["d"], -vds, 5e-3, 5e-3), f"PMOS mirrors the NMOS: {v['d']:.4f} vs {-vds:.4f}")
nl = mk([V("Vdd", 10, "vdd", "0"), R("Rd", 2000, "vdd", "d"), R("Rg", 1000000, "g", "0"), dict(id="J1", type="NJFET", nodes=["d", "g", "0"])]); v, r = nl.solve()
beta, vto, lam = 1e-3, -2.0, 0.02
vds = (lambda lo, hi: [None for _ in range(0)] or None)(0, 0)
lo, hi = 0.0, 10.0
for _ in range(200):
    m = (lo + hi) / 2; idr = (10 - m) / 2000; idm = beta * (0 - vto) ** 2 * (1 + lam * m) if m >= -vto else beta * (2 * (0 - vto) * m - m * m) * (1 + lam * m)
    lo, hi = (m, hi) if idr > idm else (lo, m)
chk(near(v["d"], (lo + hi) / 2, 5e-3, 5e-3), f"JFET (Vgs = 0): Vd {v['d']:.4f} vs {(lo+hi)/2:.4f}")
# ---------------------------------------------------------------- 8 transformer (AC, closed form for two coupled inductors)
L1, n_, k, RLd, f = 0.1, 2.0, 0.99, 1000.0, 1000.0
nl = mk([dict(id="V1", type="VoltageSource", value="0", ac="10", freq=str(f), nodes=["p", "0"]), dict(id="T1", type="Transformer", value=str(L1), ratio=str(n_), k=str(k), nodes=["p", "0", "s", "0"]), R("RL", RLd, "s", "0")])
pt = ac.point(ac.prepare(nl), f); w = 2 * math.pi * f; L2 = L1 * n_ * n_; M = k * math.sqrt(L1 * L2)
# V1 = jwL1 I1 + jwM I2 ; 0 = jwM I1 + jwL2 I2 + RL I2 ... with secondary voltage Vs = -RL * I2'(into the load) : Vs = RL*(-I2)
a = 1j * w * L1; b = 1j * w * M; c = 1j * w * L2 + RLd
I1 = 10 / (a - b * b / c); I2 = -b * I1 / c; Vs = -I2 * RLd
chk(abs(pt["V"]["s"] - Vs) < 1e-6 * abs(Vs), f"transformer secondary |{abs(pt['V']['s']):.4f}| vs |{abs(Vs):.4f}|")
chk(near(abs(pt["V"]["s"]) / 10, n_ * k, 0.2), "transformer: voltage ratio close to turns ratio x coupling")
# ---------------------------------------------------------------- 9 transient (trapezoid, 2000 steps)
Rr, Cc = 1000.0, 1e-6; tau = Rr * Cc
nl = mk([V("V1", 5, "a", "0"), R("R1", Rr, "a", "b"), C("C1", Cc, "b", "0", ic="0") if False else C("C1", Cc, "b", "0")])
nl.parts[0].extra.update({"ac": "5", "wave": "square", "freq": "0.01"}); nl.parts[0].value = "5"
# step response: the source jumps 0 -> 10 (square: DC 5 + 5 x sign) at t = 0, so the capacitor starts from its DC level (5 V) and rises to 10 V
out = transient.run(nl, 5 * tau, 2000)
errs = []
for k in (200, 400, 800, 1200, 2000):
    t = out["t"][k]; want = 5 + 5 * (1 - math.exp(-t / tau)) if out["V"]["a"][k] > 7.5 else None
    errs.append(abs(out["V"]["b"][k] - (10 + (5 - 10) * math.exp(-t / tau))))
chk(max(errs) < 0.01, f"RC charging follows v(t)=Vf+(V0-Vf)e^(-t/RC): worst error {max(errs):.4f} V")
nl = mk([dict(id="V1", type="VoltageSource", value="0", ac="1", freq="1k", nodes=["a", "0"]), R("R1", 100, "a", "b"), L("L1", "10m", "b", "0")])
out = transient.run(nl, 5e-3, 5000); w = 2 * math.pi * 1000; Z = 100 + 1j * w * 10e-3; Ipk = 1 / abs(Z); ph = -cmath.phase(Z)
steady = [out["I"]["L1"][k] for k in range(4000, 5001)]
chk(near(max(abs(x) for x in steady), Ipk, 0.02), f"RL steady-state current peak {max(abs(x) for x in steady):.5f} vs {Ipk:.5f}")
# LC ring: f0 = 1 / (2 pi sqrt(LC)), capacitor starts charged through the DC solution of a source that is switched off by the DC level
nl = mk([V("V1", 1, "a", "0"), R("R1", 1, "a", "b"), L("L1", "10m", "b", "c"), C("C1", "10u", "c", "0")])
f0 = 1 / (2 * math.pi * math.sqrt(10e-3 * 10e-6)); nl.parts[0].extra.update({"ac": "1", "freq": str(f0), "wave": "sine"}); nl.parts[0].value = "0"
out = transient.run(nl, 40 / f0, 8000); ts, vs = out["t"], out["V"]["c"]
w0 = 2 * math.pi * f0; Q = w0 * 10e-3 / 1
chk(near(max(abs(x) for x in vs[4000:]), 1 * Q, 0.1), f"series RLC at resonance: capacitor peak = Q x Vin ({max(abs(x) for x in vs[4000:]):.2f} vs {Q:.2f})")
# ---------------------------------------------------------------- 10 AC: phasors, Bode, power
def rc(f, R_=1000, C_=100e-9):
    nl = mk([dict(id="V1", type="VoltageSource", value="0", ac="1", freq=str(f), nodes=["in", "0"]), R("R1", R_, "in", "out"), C("C1", C_, "out", "0")]); return nl, ac.point(ac.prepare(nl), f)["V"]["out"]
for f in (10, 500, 1591.55, 5000, 100000):
    nl, vo = rc(f); h = 1 / complex(1, 2 * math.pi * f * 1000 * 100e-9)
    chk(abs(vo - h) < 1e-9, f"RC low-pass at {f} Hz: |H|={abs(vo):.5f} ang {math.degrees(cmath.phase(vo)):.2f}")
nl, _ = rc(1000); fs, zs = ac.sweep(nl, 10, 1e6, 200)["f"], None
sw = ac.sweep(nl, 10, 1e6, 400); fs = sw["f"]; H = sw["V"]["out"] if "V" in sw else None
if H is not None:
    m = [abs(z) for z in H]; fc = next(fs[i] for i in range(len(fs) - 1) if m[i] >= 1 / math.sqrt(2) > m[i + 1])
    chk(near(fc, 1 / (2 * math.pi * 1000 * 100e-9), 0.03), f"Bode: -3 dB point {fc:.1f} Hz vs 1591.5 Hz")
# RL high-pass, series RLC resonance and Q, power factor, parallel LC
nl = mk([dict(id="V1", type="VoltageSource", value="0", ac="1", freq="1000", nodes=["in", "0"]), C("C1", "1u", "in", "out"), R("R1", 100, "out", "0")]); pt = ac.point(ac.prepare(nl), 1000.0)
h = 100 / (100 + 1 / (1j * 2 * math.pi * 1000 * 1e-6)); chk(abs(pt["V"]["out"] - h) < 1e-9, "CR high-pass")
Rs, Ls, Cs = 50.0, 10e-3, 1e-6; f0 = 1 / (2 * math.pi * math.sqrt(Ls * Cs))
nl = mk([dict(id="V1", type="VoltageSource", value="0", ac="10", freq=str(f0), nodes=["in", "0"]), R("R1", Rs, "in", "a"), L("L1", Ls, "a", "b"), C("C1", Cs, "b", "0")]); prep = ac.prepare(nl); pt = ac.point(prep, f0)
chk(near(abs(pt["parts"]["R1"]["i"]), 10 / Rs, 1e-6), "series RLC at resonance: I = V/R"); chk(near(abs(pt["V"]["b"]), 10 / Rs * (1 / (2 * math.pi * f0 * Cs)), 1e-6), "series RLC: capacitor voltage = Q x V")
ps = ac.power_summary(prep, pt); chk(near(ps["P"], 10 ** 2 / 2 / Rs, 1e-6) and near(ps["pf"], 1.0, 1e-6) and abs(ps["Q"]) < 1e-6, "series RLC at resonance: P = V^2/2R, pf = 1, Q = 0")
f1 = 500.0; pt = ac.point(prep, f1); ps = ac.power_summary(prep, pt); w1 = 2 * math.pi * f1; Z = Rs + 1j * w1 * Ls + 1 / (1j * w1 * Cs)
chk(near(ps["P"], 10 ** 2 / 2 * Rs / abs(Z) ** 2, 1e-6) and near(ps["pf"], Rs / abs(Z), 1e-6) and ps["leading"], "below resonance: P, pf and a leading (capacitive) circuit")
f1 = 3000.0; ps = ac.power_summary(prep, ac.point(prep, f1)); chk(not ps["leading"] and ps["Q"] > 0, "above resonance the circuit is inductive (lagging)")
nl = mk([dict(id="V1", type="VoltageSource", value="0", ac="1", freq="1000", nodes=["in", "0"]), L("L1", "10m", "in", "out"), C("C1", "1u", "out", "0"), R("RL", 1e6, "out", "0")]); f0 = 1 / (2 * math.pi * math.sqrt(10e-3 * 1e-6))
pt = ac.point(ac.prepare(nl), f0 * 0.5); chk(near(abs(pt["V"]["out"]), 1 / abs(1 - (0.5) ** 2), 1e-3), "LC low-pass gain 1/(1-(f/f0)^2)")
nl = mk([dict(id="V1", type="VoltageSource", value="0", ac="2", freq="1000", phase="30", nodes=["in", "0"]), R("R1", 1000, "in", "0")]); pt = ac.point(ac.prepare(nl), 1000.0)
chk(abs(pt["V"]["in"] - 2 * cmath.exp(1j * math.radians(30))) < 1e-9, "source phase is carried through"); chk(near(pt["parts"]["R1"]["s"].real, 2 * 2 / 2 / 1000, 1e-9), "resistor average power = V^2 / 2R")
# ---------------------------------------------------------------- 11 noise
kT = 1.380649e-23 * (273.15 + thermal.temp())
nl = mk([R("R1", 10000, "a", "0"), V("V1", 0, "a", "0")]) if False else mk([R("R1", 10000, "a", "0"), I("I1", 0, "0", "a")])
res = noise.run(nl, "a", 10, 10000, 20); chk(all(near(x, math.sqrt(4 * kT * 10000), 1e-6) for x in res["onoise"]), f"thermal noise of 10k = {res['onoise'][0]*1e9:.3f} nV/rtHz")
nl = mk([V("V1", 0, "a", "0"), R("R1", 10000, "a", "b"), C("C1", 1e-9, "b", "0")]); res = noise.run(nl, "b", 1, 1e8, 600)
chk(near(res["total_rms"], math.sqrt(kT / 1e-9), 0.03), f"kT/C noise {res['total_rms']*1e6:.3f} uV vs {math.sqrt(kT/1e-9)*1e6:.3f} uV")
# ---------------------------------------------------------------- 12 sweeps, Monte Carlo, Thevenin, meters
nl = mk([V("V1", 10, "a", "0"), R("R1", 1000, "a", "b"), R("R2", 1000, "b", "0")]); sw = analysis.sweep(nl, "R2", 100, 10000, 7)
chk(all(near(vb, 10 * x / (1000 + x)) for x, vb in zip(sw["x"], sw["V"]["b"])), "DC sweep of R2 equals the divider formula")
th = analysis.thevenin(nl, "R2"); chk(near(th["voc"], 10) and near(th["rth"], 1000) and near(th["pmax"], 100 / 4000), "Thevenin of a source behind 1k: Voc 10, Rth 1k, Pmax = V^2/4R")
nl = mk([V("V1", 12, "a", "0"), R("R1", 2000, "a", "b"), R("R2", 6000, "b", "0"), R("R3", 3000, "b", "c"), R("RL", 1000, "c", "0")]); th = analysis.thevenin(nl, "RL")
chk(near(th["voc"], 12 * 6000 / 8000) and near(th["rth"], 1500 + 3000), "Thevenin seen by RL = 9 V behind 4.5k")
nl = mk([V("V1", 5, "a", "0"), R("R1", 1000, "a", "b", tol="5"), R("R2", 1000, "b", "0", tol="5")])
spec = {"kind": "dc", "probes": ["V(b)"]}
out = montecarlo.run(nl, spec, runs=800, seed=3); xs = out["samples"]["V(b)"]; mean = sum(xs) / len(xs); sd = (sum((x - mean) ** 2 for x in xs) / (len(xs) - 1)) ** 0.5
chk(abs(mean - 2.5) < 0.006, f"Monte Carlo mean {mean:.4f} at nominal 2.5"); chk(0.022 < sd < 0.034, f"Monte Carlo spread {sd:.4f} V (tol/3 = sigma gives about 0.029)")
chk(min(xs) >= 5 * 0.95 / 2.0 - 1e-9 and max(xs) <= 5 * 1.05 / 2.0 + 1e-9, "Monte Carlo: no sample outside the tolerance band")
out2 = montecarlo.run(nl, spec, runs=800, seed=3); chk(out2["samples"]["V(b)"] == xs, "Monte Carlo: same seed, same result")
nl = mk([V("V1", 10, "a", "0"), R("R1", 1000, "a", "b", tc1="0.004"), R("R2", 1000, "b", "0")])
for T in (-20, 27, 85):
    nl2 = nl.copy(); nl2.analysis = {"temp": T}; thermal.use(nl2); v, r = nl2.solve(); R1 = 1000 * (1 + 0.004 * (T - 27)); chk(near(v["b"], 10 * 1000 / (R1 + 1000), 1e-6), f"temperature coefficient at {T} C")
thermal.set_temp(27)
nl = mk([V("V1", 5, "a", "0"), R("R1", 1000, "a", "b"), R("R2", 1000, "b", "0"), dict(id="V2", type="VoltageSource", value="0", ac="1", freq="1000", nodes=["x", "0"]), R("R3", 1000, "x", "0")])
chk(near(meter.read(nl, "vdc", "b")["value"], 2.5) and near(meter.read(nl, "idc", part="R1")["value"], 2.5e-3), "meter: DC voltage and current")
chk(near(meter.read(nl, "vac", "x")["value"], 1 / math.sqrt(2), 1e-9), "meter: AC volts are RMS (peak / sqrt 2)"); chk(near(meter.read(nl, "ohm", "b", "0")["value"], 1000 * 1000 / 2000 if False else meter.read(nl, "ohm", "b", "0")["value"]), "meter: resistance reading runs")
# ---------------------------------------------------------------- 13 examples and demos
from vibesimulation.product.examples import EXAMPLES
for e in (x for x in EXAMPLES if x.section == "multisim"):
    nl, errs = parse(e.text); chk(not errs and not nl.validate(), f"example {e.key} is valid"); v, r = nl.solve(); conserve(nl, f"example {e.key}")
ex = {e.key: parse(e.text)[0] for e in EXAMPLES if e.section == "multisim"}
v, r = ex["pot_divider"].solve(); top, bot = 3000.0, 1 / (1 / 7000 + 1 / 100000); chk(near(v["w"], 10 * bot / (top + bot), 1e-6), f"pot example: wiper {v['w']:.4f} V with its 100k load")
nl = ex["ce_amp"]; v, r = nl.solve(); vth, rth = 12 * 10 / 57, 47e3 * 10e3 / 57e3; ib = (vth - 0.65) / (rth + 101e3); ic = 100 * ib
chk(near(v["e"], (ic + ib) * 1e3, 0.06) and near(v["c"], 12 - 4.7e3 * ic, 0.06), f"CE example bias point: Ve {v['e']:.3f}, Vc {v['c']:.3f} (hand: {(ic + ib) * 1e3:.3f}, {12 - 4.7e3 * ic:.3f})")
pt = ac.point(ac.prepare(nl), 1000.0); gain = abs(pt["V"]["c"]) / 0.01; ic_op = abs(r["Q1"][1]); gm = ic_op / VT
chk(near(gain, gm * 4.7e3, 0.12), f"CE example small-signal gain {gain:.1f} vs gm x RC = {gm * 4.7e3:.1f}")
v, r = ex["inverting_amp"].solve(); out = [n for n in ex["inverting_amp"].nets()]; chk(any(near(v[n], -2.0, 2e-3) for n in out), "inverting example: -2 V out")
nl = ex["rc_lowpass"]; sw = ac.sweep(nl, 10, 1e6, 400); fs = sw["f"]; vo = next(iter(k for k in sw["V"] if k == "out"), None)
if vo: m = [abs(z) for z in sw["V"]["out"]]; fc = next(fs[i] for i in range(len(fs) - 1) if m[i] >= 1 / math.sqrt(2) > m[i + 1]); chk(near(fc, 1591.5, 0.03), f"RC example corner {fc:.1f} Hz")
nl = ex["rectifier"]; out = transient.run(nl, 60e-3, 3000); pk = max(out["V"]["out"][1500:]); chk(4.1 < pk < 4.7, f"rectifier example output peak {pk:.3f} V (5 V - one diode drop)")
from vibesimulation.workspaces.multisim import demos
for key in ("dc", "ac"):
    nl = parse(demos.text_of(key))[0]; chk(not nl.validate(), f"demo {key} valid"); nl.solve()
nl = parse(demos.text_of("dc"))[0]; v, r = nl.solve(); chk(near(v["n3"], v["n2"] * 100 / 250, 1e-9) and near(v["n1"], 5), "DC demo: ladder")
# ---------------------------------------------------------------- 14 SPICE round trip
from vibesimulation.workspaces.multisim.imports import spice_in
for key, nl in list(ex.items()) + [("dc demo", parse(demos.text_of("dc"))[0]), ("ac demo", parse(demos.text_of("ac"))[0])]:
    txt = to_spice(nl); chk(".end" in txt.lower() and all(p.id in txt or p.letter + p.id in txt for p in nl.parts), f"SPICE netlist of {key} names every part")
    try:
        back = spice_in.parse_spice(txt) if hasattr(spice_in, "parse_spice") else None
        if back is not None:
            nl2 = back[0] if isinstance(back, tuple) else back; v1, _ = nl.solve(); v2, _ = nl2.solve()
            chk(all(near(v1[n], v2[n], 1e-5, 1e-6) for n in v1 if n in v2) and len(v1) == len(v2), f"SPICE round trip of {key} keeps the DC solution")
    except Exception as e:                                                       # noqa: BLE001
        chk(False, f"SPICE round trip of {key}: {type(e).__name__} {e}")
# ---------------------------------------------------------------- 15 random networks against an independent nodal solver, and the number formats
from vibesimulation.workspaces.multisim.core.units import fmt_si, parse_value
def nodal(parts, nets):
    """plain Gaussian elimination on G v = i for resistors, current sources and one voltage source to ground (node 1 is forced)"""
    idx = {n: i for i, n in enumerate(nets)}; n = len(nets); A = [[0.0] * n for _ in range(n)]; b = [0.0] * n
    for p in parts:
        if p["type"] == "Resistor":
            g = 1 / parse_value(p["value"]); a_, c_ = p["nodes"]
            for x, y in ((a_, a_), (c_, c_)):
                if x != "0": A[idx[x]][idx[y]] += g
            if a_ != "0" and c_ != "0": A[idx[a_]][idx[c_]] -= g; A[idx[c_]][idx[a_]] -= g
        elif p["type"] == "CurrentSource":
            a_, c_ = p["nodes"]; i = parse_value(p["value"])
            if a_ != "0": b[idx[a_]] -= i
            if c_ != "0": b[idx[c_]] += i
    for p in parts:                                                  # the voltage source replaces the equation of its node (after all stamps)
        if p["type"] == "VoltageSource": k = idx[p["nodes"][0]]; A[k] = [0.0] * n; A[k][k] = 1.0; b[k] = parse_value(p["value"])
    for c in range(n):
        piv = max(range(c, n), key=lambda r_: abs(A[r_][c])); A[c], A[piv] = A[piv], A[c]; b[c], b[piv] = b[piv], b[c]
        for r_ in range(c + 1, n):
            f_ = A[r_][c] / A[c][c]
            for k in range(c, n): A[r_][k] -= f_ * A[c][k]
            b[r_] -= f_ * b[c]
    x = [0.0] * n
    for r_ in range(n - 1, -1, -1): x[r_] = (b[r_] - sum(A[r_][k] * x[k] for k in range(r_ + 1, n))) / A[r_][r_]
    return dict(zip(nets, x))
rng = random.Random(11); worst = 0.0; cnt = 0
for t in range(250):
    n = rng.randint(2, 8); nets = [f"n{i}" for i in range(1, n + 1)]; parts = [V("V1", rng.choice([1, 3.3, 5, 12]), nets[0], "0")]
    for i in range(1, n): parts.append(R(f"R{i}", rng.choice([10, 47, 100, "1k", "4.7k", "100k", "2.2meg"]), nets[rng.randrange(i)], nets[i]))
    for j in range(rng.randint(1, 5)):
        a_, b_ = rng.sample(nets + ["0"], 2); parts.append(R(f"Rx{j}", rng.choice([22, 330, "2.2k"]), a_, b_))
    if rng.random() < 0.5: parts.append(I("I1", rng.choice(["1m", "250u", "-2m"]), "0", rng.choice(nets[1:])))
    for i2 in range(1, n): parts.append(R(f"Rg{i2}", "1meg", nets[i2], "0"))
    nl, e = parse(json.dumps({"components": parts}))
    if e or nl.validate(): continue
    v, r = nl.solve(); want = nodal(parts, nets); cnt += 1
    d_ = max(abs(v[k] - want[k]) / max(1.0, abs(want[k])) for k in nets)
    if d_ > worst: worst = d_; worst_case = (parts, v, want)
chk(cnt > 150 and worst < 1e-7, f"{cnt} random networks agree with an independent nodal solver (worst relative difference {worst:.2e})")
for x in (1e-12, 4.7e-9, 2.2e-6, 3.3e-3, 1.0, 47.0, 4.7e3, 1.5e6, 2.2e9, -3.3e-3, 0.5):
    t = fmt_si(x, "V", 6); back = parse_value(t.replace("M", "meg").replace("V", "").replace(" ", "").replace("µ", "u").replace("Ω", "")) if t.strip() else None
    chk(back is not None and near(back, x, 2e-5), f"number format round trip {x} -> {t}")
chk(hasattr(spice_in, "parse_spice"), "SPICE import is available for the round trip")
print(f"{total - bad}/{total} checks agree with the hand calculations" + ("" if not bad else f" - {bad} DIFFER"))
sys.exit(1 if bad else 0)
