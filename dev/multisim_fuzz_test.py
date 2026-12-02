"""Multisim robustness: size caps, junk JSON / SPICE input (must give a clear error, never an unhandled exception), PJFET SPICE round trip, IGBT convergence.
Fixed random seed, so a failure can be repeated."""
import sys, os, json, random, copy
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.workspaces.multisim.core.netlist import parse, to_spice
from vibesimulation.workspaces.multisim.core.solver import SolveError
from vibesimulation.workspaces.multisim.imports.spice_in import spice_to_json
import vibesimulation.workspaces.multisim.analysis.ac as AC
import vibesimulation.workspaces.multisim.analysis.analysis as AN
import vibesimulation.workspaces.multisim.analysis.transient as TR
fails = []; n = 0
def check(ok, what):
    global n; n += 1
    if not ok: fails.append(what); print("FAIL", what)
def mk(c):
    nl, e = parse(json.dumps({"components": c})); assert not e, e; return nl
def V(i, v, a, b, **k): return dict(id=i, type="VoltageSource", value=str(v), nodes=[a, b], **k)
def R(i, v, a, b): return dict(id=i, type="Resistor", value=str(v), nodes=[a, b])

# 1. size caps
nl = mk([V("V1", 1, "a", "0", ac="1"), R("R1", "1k", "a", "0")])
def raises(f, exc=ValueError):
    try: f()
    except exc: return True
    except Exception: return False
    return False
check(raises(lambda: AC.sweep(nl, 1, 1e3, 10**6)), "AC sweep refuses a million points")
check(raises(lambda: AN.points(0, 1, 10**7)), "parameter sweep refuses ten million points")
check(raises(lambda: TR.run(nl, 1e-3, 200000)) is False and len(TR.run(nl, 1e-3, 2000)["t"]) == 2001, "a normal transient still runs")
big = mk([V("V1", 1, "n0", "0")] + [R(f"R{k}", "1k", f"n{k}", f"n{k + 1}") for k in range(400)] + [R("RL", "1k", "n400", "0")])
check(raises(lambda: TR.run(big, 1e-3, 100000)), "transient refuses steps x signals beyond the sample budget")

# 2. PJFET export and import keep the operating point
for vto in ("2", "1.5"):
    nl = mk([V("V1", 12, "vdd", "0"), R("Rd", "2k", "d", "0"), R("Rs", "1k", "vdd", "s"), R("Rg", "1meg", "g", "vdd"), dict(id="J1", type="PJFET", vto=vto, nodes=["d", "g", "s"])])
    v0, _ = nl.solve(); txt, notes = spice_to_json(to_spice(nl)); nl2, e = parse(txt); v1, _ = nl2.solve()
    check(not e and abs(v0["d"] - v1["d"]) < 1e-6 and v0["d"] > 0.5, f"PJFET vto={vto}: SPICE export and import give the same drain voltage ({v0['d']:.4f} V)")

# 3. IGBT converges across drive levels
for vg, rc in ((8, 10), (8, 100), (10, 1), (6, 10), (8, 1000), (20, 5), (3, 10)):
    nl = mk([V("V1", 20, "vcc", "0"), V("Vg", vg, "g", "0"), R("Rc", rc, "vcc", "c"), dict(id="Q1", type="IGBT", nodes=["c", "g", "0"])])
    try: v, _ = nl.solve(); ok = -0.1 < v["c"] <= 20.001
    except SolveError: ok = False
    check(ok, f"IGBT solves (Vg={vg} V, Rc={rc} ohm)")

# 4. junk input: only clear errors are allowed
rnd = random.Random(165)
base = [V("V1", 5, "in", "0", ac="1"), R("R1", "1k", "in", "out"), dict(id="C1", type="Capacitor", value="100n", nodes=["out", "0"]),
        dict(id="D1", type="Diode", nodes=["out", "k"]), R("R2", "1k", "k", "0"), dict(id="Q1", type="NPN", nodes=["out", "in", "0"]), dict(id="L1", type="Inductor", value="1m", nodes=["in", "x"]), R("R3", "10", "x", "0")]
JUNK = [None, "", "abc", "1e999", "-1", "0", "1k", "nan", [], {}, 12345678901234567890, "1" * 400, "\u0000", True]
bad_json = 0
for t in range(400):
    c = copy.deepcopy(base); p = rnd.choice(c); k = rnd.choice(["value", "nodes", "type", "id", "ac", "freq", "vto", "is"])
    if rnd.random() < 0.15: del c[rnd.randrange(len(c))]
    p[k] = rnd.choice(JUNK) if k != "nodes" else rnd.choice([[], ["a"], None, ["a", "b", "c", "d", "e"], [1, 2], ["0", "0"]])
    try:
        nl, errs = parse(json.dumps({"components": c}))
        if nl is not None and not errs and not nl.validate():
            try: nl.solve()
            except (SolveError, ValueError): pass
    except Exception as e:
        bad_json += 1; import traceback; tb = traceback.extract_tb(e.__traceback__)[-1]; print("  unhandled", type(e).__name__, str(e)[:60], k, p.get(k), "at", os.path.basename(tb.filename), tb.lineno)
check(bad_json == 0, f"400 mutated netlists: no unhandled exception ({bad_json} found)")
bad_sp = 0
JUNKSP = ["", "R1 a", "R1 a b", "R1 a b zz", "M1 a b", ".model", ".model x", "V1 a 0 PULSE(", "V1 a 0 SIN(0 1 1k", "X1 a b sub", ".subckt", ".include /etc/passwd", ".lib x y", ".control\nshell id\n.endc", "Q1 a b c", "D1 a b nomodel", "\u0000\u0001", "R1 a b 1k\n+", "* only a comment", "E1 a b c d", "L1 a b -1", "C1 a b 1e400", "K1 L1 L2 2", ".param x="]
for t in range(300):
    lines = ["title"] + [rnd.choice(JUNKSP) for _ in range(rnd.randint(1, 6))] + ["R9 a 0 1k", ".end"]
    try:
        txt, notes = spice_to_json("\n".join(lines)); parse(txt)
    except ValueError: pass
    except Exception as e: bad_sp += 1; print("  unhandled", type(e).__name__, str(e)[:80], lines)
check(bad_sp == 0, f"300 junk SPICE decks: no unhandled exception ({bad_sp} found)")
txt, _ = spice_to_json("t\nR1 a 0 1k\n.include /etc/passwd\n.control\nshell echo hi\n.endc\n.end")
check("passwd" not in txt and "shell" not in txt, "SPICE import never follows .include or runs .control commands")
print("multisim_fuzz_test:", "ALL OK" if not fails else f"{len(fails)} failed", f"({n} checks)"); sys.exit(1 if fails else 0)
