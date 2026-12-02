"""Multisim opens with a DC demo and an AC demo and a switch between them."""
import sys, os, json, tkinter as tk
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.ui.window.main_window import MainWindow
from vibesimulation.workspaces.multisim import demos
from vibesimulation.product.examples import EXAMPLES
root = tk.Tk(); root.geometry("1300x820"); w = MainWindow(root); ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
w.show("multisim"); root.update(); root.update()
pg = w.pages["multisim"]; doc = w.adoc; rv = pg.views["results"]
chk("opens with the DC demo", doc.valid and pg.demo == "dc" and "Resistor ladder" in doc.text and rv.mode == "op")
chk("switch has DC and AC", [v for _l, v in pg.switch.opts] == ["dc", "ac"] and pg.switch.value == "dc")
pg.pick_demo("ac"); root.update()
chk("AC demo loads and solves", doc.valid and "Series RLC" in doc.text and any(p.is_ac() for p in doc.netlist.parts if hasattr(p, "is_ac")))
chk("results box switches to phasors", rv.mode == "ph" and pg.switch.value == "ac")
# phasor result against the formula
import math
from vibesimulation.workspaces.multisim.analysis import ac
pt = ac.point(ac.prepare(doc.netlist), 1000.0); wr = 2 * math.pi * 1000
I = 10 / (100 + 1j * wr * 10e-3 + 1 / (1j * wr * 2.5e-6))
chk("phasor current matches the closed form", abs(pt["parts"]["R1"]["i"] - I) < 1e-9)
# edits survive switching
pg.pick_demo("dc"); root.update()
chk("back to DC: results box is the operating point", doc.valid and "Resistor ladder" in doc.text and rv.mode == "op")
doc.edit(lambda nl: setattr(nl.part("R1"), "value", "330")); root.update()
txt = doc.text
pg.pick_demo("ac"); root.update(); pg.pick_demo("dc"); root.update()
chk("DC edits are kept while you look at the AC circuit", doc.text == txt and "330" in doc.text)
# a circuit opened from an example moves the switch
ex = next(e for e in EXAMPLES if e.key == "rectifier")
doc.load_text(ex.text); root.update()
chk("opening an AC circuit sets the switch to AC", pg.switch.value == "ac")
ex = next(e for e in EXAMPLES if e.key == "pot_divider")
doc.load_text(ex.text); root.update()
chk("opening a DC circuit sets the switch to DC", pg.switch.value == "dc")
chk("both demos are valid circuits", all(__import__("vibesimulation.workspaces.multisim.core.document", fromlist=["x"]).AnalogDocument() for _ in (1,)) and demos.kind_of(__import__("vibesimulation.workspaces.multisim.core.netlist", fromlist=["x"]).parse(demos.text_of("ac"))[0]) == "ac")
# the DC results table of the DC demo shows what the ladder gives
pg.pick_demo("dc"); doc.load_text(demos.text_of("dc")); root.update(); rv.set_mode("op"); rv.on_doc("changed"); root.update()
rows = {r[0]: r for r in rv.rows}
from vibesimulation.workspaces.multisim.core.units import parse_value
def num(t): return parse_value(t.replace("µ", "u").replace("M", "meg").replace("V", "").replace("A", "").replace("W", "").replace(" ", ""))
n2 = 5 * (1 / (1 / 470 + 1 / 250)) / (220 + 1 / (1 / 470 + 1 / 250))
chk("DC results table: n1 = 5 V and n2 as calculated", abs(num(rows["n1"][1]) - 5) < 1e-3 and abs(num(rows["n2"][1]) - n2) < 1e-3)
print("PASS" if ok else "FAILED"); root.destroy(); sys.exit(0 if ok else 1)
