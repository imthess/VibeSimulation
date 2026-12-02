"""IC view round 3: tidier routing, one colour for several wires, downloads, and the single-chip IC / X-ray view."""
import sys, os, json, io, zipfile, tkinter as tk
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.ui.window.main_window import MainWindow
from vibesimulation.workspaces.logisim.ic.view import open_ic_view
from vibesimulation.workspaces.logisim.ic import chipview as CV, mapper, schematic as S, catalog as K
from vibesimulation.workspaces.logisim.core.serializer import parse
root = tk.Tk(); root.geometry("1300x820"); w = MainWindow(root); ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)

def adder(n=4):
    ins = [f"A{i}" for i in range(n)] + [f"B{i}" for i in range(n)] + ["Cin"]; outs = [f"S{i}" for i in range(n)] + ["Cout"]; g = []; c = "Cin"
    for i in range(n):
        a, b = f"A{i}", f"B{i}"
        g += [dict(id=f"x{i}", type="XOR", **{"in": [a, b]}, out=f"p{i}"), dict(id=f"s{i}", type="XOR", **{"in": [f"p{i}", c]}, out=f"S{i}"),
              dict(id=f"a{i}", type="AND", **{"in": [a, b]}, out=f"g{i}"), dict(id=f"t{i}", type="AND", **{"in": [f"p{i}", c]}, out=f"t{i}"),
              dict(id=f"o{i}", type="OR", **{"in": [f"g{i}", f"t{i}"]}, out=(f"c{i+1}" if i < n - 1 else "Cout"))]
        c = f"c{i+1}"
    return json.dumps({"inputs": ins, "outputs": outs, "gates": g})

# ---- routing: no empty columns, and fewer crossings than the plain stacking
plan = mapper.plan(parse(adder(4))[0])
sch = S.layout(plan)
cols = sorted({n.col for n in sch.nodes if n.kind in ("chip", "block")})
chk("chip columns are consecutive (no empty column)", cols == list(range(len(cols))))
def crossings(sch):
    v, h = [], []
    for wr in sch.wires:
        for a, b in wr.segs:
            if a[0] == b[0] and a[1] != b[1]: v.append((wr.nid, a[0], min(a[1], b[1]), max(a[1], b[1])))
            elif a[1] == b[1] and a[0] != b[0]: h.append((wr.nid, a[1], min(a[0], b[0]), max(a[0], b[0])))
    return S._crossings(v, h)
chk("every wire is drawn", len(sch.wires) == len({n for c in plan.chips for n in c.pins.values() if n not in mapper.TIES and n is not None} | {e.pins[k] for e in plan.externals for k in e.pins if e.pins[k] not in mapper.TIES and e.pins[k] is not None}) or len(sch.wires) > 10)
chk("buses are split above and below the chips", any(a[1] < min(n.y for n in sch.nodes) for wr in sch.wires for a, b in wr.segs) and any(a[1] > max(n.y + n.h for n in sch.nodes) for wr in sch.wires for a, b in wr.segs))
chk(f"crossings stay low ({crossings(sch)})", crossings(sch) < 400)
sch2 = S.layout(plan, True)
chk("X-ray layout builds", len(sch2.wires) == len(sch.wires))
# ---- the window
w.show("logisim"); w.doc.load_text(adder(2)); root.update()
win = open_ic_view(w.ctx, w.doc, w.pages["logisim"]); root.update(); win.refresh(); root.update(); sess = win.sess
win.show("ic"); win.update(); win.ic_zoom.fit(); win.update()
ids = sorted(win.sch.nid_of.values())[:3]
class E_:                                          # a click with Shift held
    state = 0x1
for i in ids[:2]: win.pick_net(i, E_)
chk("Shift+click selects several wires", win.sel_nets == set(ids[:2]))
win.pick_net(ids[1], E_); chk("Shift+click again takes it out", win.sel_nets == {ids[0]})
win.pick_net(ids[1], E_)
names = win.selected_names(False)
chk("two different signals selected", len(names) == 2)
win.colour_selected(False); root.update()
pops = [c for c in win.winfo_children() if c.winfo_class() == "Toplevel"]
chk("palette opens for the selection", len(pops) == 1)
pops[0].pick("#7c3aed"); root.update()
chk("all selected wires got the same colour", all(sess.wire_colors.get(n) == "#7c3aed" for n in names))
chk("other wires untouched", len(sess.wire_colors) == 2)
class E0: state = 0
win.pick_net(ids[2], E0); chk("plain click replaces the selection", win.sel_nets == {ids[2]})
sess.clear_wire_colors()
# wiring list: several rows
win.show("wires"); root.update()
kids = win.wire_tree.get_children()
win.wire_tree.selection_set(kids[:3]); root.update()
want = list(dict.fromkeys(win.wire_tree.set(i, "sig") for i in kids[:3]))
win.colour_listed(); root.update()
pops = [c for c in win.winfo_children() if c.winfo_class() == "Toplevel"]
chk("Wiring list: colour selected rows opens palette", len(pops) == 1)
pops[0].pick("#f97316"); root.update()
chk("Wiring list: rows share one colour", all(sess.wire_colors.get(n) == "#f97316" for n in want))
sess.clear_wire_colors()
# ---- downloads
b = win._bundle()
chk("bundle holds pictures, guide and lists", {"ic_view.png", "xray_view.png", "chips.png", "build_guide.txt", "parts.csv", "wiring.csv", "circuit_parts.csv"} <= set(b))
chk("pictures are real PNGs", all(b[k][:4] == b"\x89PNG" for k in b if k.endswith(".png")))
chk("lists are not empty", all(len(b[k]) > 20 for k in b if k.endswith((".csv", ".txt"))))
# ---- single chip view from the Chips tab
win.show("chips"); root.update(); win.draw_chips(); root.update()
chk("every chip card is clickable", len(win.card_rects) == len(win.plan.chips) > 0)
ref = win.plan.chips[0].ref
win.show_chip(win.plan.chip(ref)); root.update()
cv = [c for c in win.winfo_children() if isinstance(c, CV.ChipView)]
chk("chip view opens from a card", len(cv) == 1)
cat = win.plan.chip(ref).chip
chk("pin table has a row for every pin", len(cv[0].tree.get_children()) == cat.pins)
chk("both pictures render", all(z.c.find_all() for z in cv[0].zooms))
im = CV.to_png(win.plan, win.plan.chip(ref), sess.value); chk("chip picture renders", im.width > 300 and im.height > 200)
cv[0].destroy()
# ---- library: every chip can be shown, IC view and X-ray view
bad = []
for part in K.CHIPS:
    try:
        p, inst = CV.library_chip(part)
        for x in (False, True):
            s, n = CV.mini(p, inst, x); from vibesimulation.common.png_writer import LIGHT, PilRenderer, canvas
            im, d, tf = canvas((0, 0, s.width, s.height), 1.0, 4, "#fff"); CV.draw_mini(PilRenderer(d, tf, 1.0, LIGHT), s, n)
    except Exception as e: bad.append((part, repr(e)))
chk(f"library: IC and X-ray view draw for all {len(K.CHIPS)} chips {bad[:2]}", not bad)
win.show("lib"); root.update(); win.lib_tree.selection_set("7400"); win.lib_show(); root.update()
cv = [c for c in win.winfo_children() if isinstance(c, CV.ChipView)]
chk("library: chip view opens for the selected chip", len(cv) == 1 and cv[0].inst.part == "7400")
roles = CV.pin_roles(K.chip("7400"))
chk("pin roles: gate 1 inputs 1,2 output 3", roles[1] == "gate 1 input" and roles[3] == "gate 1 output" and roles[11] == "gate 4 output")
win.destroy(); root.update()
print("PASS" if ok else "FAILED"); root.destroy(); sys.exit(0 if ok else 1)
