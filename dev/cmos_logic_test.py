"""Multisim: digital logic built from CMOS transistors (an XOR from NOT/AND/OR and a JK flip-flop from four NAND gates) solves to the right logic levels,
the wiring check accepts nets that only touch transistor channels (this used to be refused: "no DC path to ground"), and, when ngspice is installed, agrees with it."""
import sys, os, json, itertools, shutil, subprocess, tempfile, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.workspaces.multisim.core.netlist import parse, to_spice
from vibesimulation.workspaces.multisim.core.document import AnalogDocument
fails = []
def check(ok, what):
    if not ok: fails.append(what); print("FAIL", what)
def mk(c):
    nl, e = parse(json.dumps({"components": c})); assert not e, e; return nl
def ng_op(nl):
    txt = to_spice(nl); lines = [l for l in txt.splitlines() if not l.strip().lower().startswith((".end", ".op", ".dc", ".ac", ".tran"))]
    nets = sorted({n for p in nl.parts for n in p.nodes if str(n) != "0"})
    deck = "\n".join(lines) + "\n.control\nop\nprint " + " ".join(f"v({n})" for n in nets) + "\n.endc\n.end\n"
    f = tempfile.NamedTemporaryFile("w", suffix=".cir", delete=False); f.write(deck); f.close()
    out = subprocess.run(["ngspice", "-b", f.name], capture_output=True, text=True).stdout; os.unlink(f.name)
    return {m.group(1).lower(): float(m.group(2)) for m in re.finditer(r"v\(([^)]+)\)\s*=\s*([-+0-9.eE]+)", out)}
HAVE_NG = shutil.which("ngspice") is not None
VDD = 5
class B:
    def __init__(s): s.c = [{"id": "Vdd", "type": "VoltageSource", "value": str(VDD), "nodes": ["vdd", "0"]}]; s.k = 0
    def part(s, t, nodes, **kw): s.k += 1; s.c.append(dict(id=f"{t[0]}{s.k}", type=t, nodes=nodes, **kw))
    def src(s, name, v): s.c.append({"id": "V" + name, "type": "VoltageSource", "value": str(v), "nodes": [name, "0"]})
    def inv(s, a, y): s.part("PMOS", [y, a, "vdd"], vto="-1", kp="2m"); s.part("NMOS", [y, a, "0"], vto="1", kp="2m")
    def nand(s, ins, y):                      # parallel PMOS up, series NMOS down
        for a in ins: s.part("PMOS", [y, a, "vdd"], vto="-1", kp="2m")
        prev = y
        for i, a in enumerate(ins):
            nxt = "0" if i == len(ins) - 1 else f"{y}_m{i}"; s.part("NMOS", [prev, a, nxt], vto="1", kp="2m"); prev = nxt
    def nor(s, ins, y):
        prev = "vdd"
        for i, a in enumerate(ins):
            nxt = y if i == len(ins) - 1 else f"{y}_p{i}"; s.part("PMOS", [nxt, a, prev], vto="-1", kp="2m"); prev = nxt
        for a in ins: s.part("NMOS", [y, a, "0"], vto="1", kp="2m")
    def and_(s, ins, y): s.nand(ins, y + "_n"); s.inv(y + "_n", y)
    def or_(s, ins, y): s.nor(ins, y + "_n"); s.inv(y + "_n", y)
    def load(s, y): s.c.append({"id": "R_" + y, "type": "Resistor", "value": "10meg", "nodes": [y, "0"]})
def xor(x, y):
    b = B(); b.src("x", VDD * x); b.src("y", VDD * y); b.inv("x", "nx"); b.inv("y", "ny"); b.and_(["nx", "y"], "t1"); b.and_(["x", "ny"], "t2"); b.or_(["t1", "t2"], "o"); b.load("o"); return b.c
def jk(J, K, C):
    b = B(); b.src("J", VDD * J); b.src("K", VDD * K); b.src("Clock", VDD * C)
    b.nand(["J", "Clock", "Qn"], "s"); b.nand(["K", "Clock", "Q"], "r"); b.nand(["s", "Qn"], "Q"); b.nand(["r", "Q"], "Qn"); b.load("Q"); b.load("Qn"); return b.c

for x, y in itertools.product((0, 1), repeat=2):
    c = xor(x, y); nl = mk(c); check(nl.connectivity() == [], f"XOR x={x} y={y}: wiring check accepts transistor-only nets: {nl.connectivity()[:1]}")
    v, _ = nl.solve(); want = x ^ y; check((v["o"] > 0.9 * VDD) == bool(want) and (v["o"] < 0.1 * VDD) == (not want), f"XOR x={x} y={y}: o = {v['o']:.3f} V")
    if HAVE_NG: check(abs(v["o"] - ng_op(nl)["o"]) < 5e-3, f"XOR x={x} y={y} agrees with ngspice")
d = AnalogDocument(); d.load_text(json.dumps({"components": xor(1, 0)})); check(d.valid and not d.errors, f"the app's Multisim document accepts the CMOS XOR: {d.errors[:1]}")
for name, J, K, q in (("set", 1, 0, 1), ("reset", 0, 1, 0)):
    nl = mk(jk(J, K, 1)); check(nl.connectivity() == [], f"JK {name}: wiring check")
    v, _ = nl.solve(); check((v["Q"] > 0.9 * VDD) == bool(q) and (v["Qn"] > 0.9 * VDD) == (not q), f"JK {name}: Q={v['Q']:.3f} Qn={v['Qn']:.3f}")
    if HAVE_NG: g = ng_op(nl); check(abs(v["Q"] - g["q"]) < 5e-3 and abs(v["Qn"] - g["qn"]) < 5e-3, f"JK {name} agrees with ngspice")
nl = mk(jk(1, 1, 1)); v, _ = nl.solve(); check(v["Q"] > 0.9 * VDD and v["Qn"] > 0.9 * VDD, "JK with J=K=1 and the clock high leaves both outputs high (the invalid state of this textbook circuit)")
print("cmos_logic_test:", "ALL OK" if not fails else f"{len(fails)} failed", "(ngspice compared)" if HAVE_NG else "(ngspice not installed: comparison skipped)"); sys.exit(1 if fails else 0)
