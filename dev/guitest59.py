"""Wire colours and the hover trace in the IC view and the X-ray view."""
import sys, os, json, tkinter as tk
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.ui.window.main_window import MainWindow
from vibesimulation.workspaces.logisim.ic.view import open_ic_view
from vibesimulation.workspaces.logisim.ic import colors as WC, schematic as S
from vibesimulation.common.render import Renderer
root = tk.Tk(); root.geometry("1300x820"); w = MainWindow(root); ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
doc = w.doc
doc.load_text(json.dumps({"inputs": ["A", "B", "C"], "outputs": ["Y"], "gates": [
    {"id": "g1", "type": "NAND", "in": ["A", "B", "C"], "out": "n1"}, {"id": "g2", "type": "NOT", "in": ["C"], "out": "n2"},
    {"id": "g3", "type": "AND", "in": ["A", "n2"], "out": "n3"}, {"id": "g4", "type": "NOR", "in": ["n1", "n3"], "out": "Y"}]}))
w.show("logisim"); root.update()
win = open_ic_view(w.ctx, doc, w.pages["logisim"]); root.update(); win.refresh(); root.update()
sess = win.sess

class Rec:                                           # a renderer that remembers the colour of every line
    def __init__(self): self.lines = []
    def line(self, pts, width, col, tags=()): self.lines.append((width, col, tuple(tags)))
    def __getattr__(self, n): return lambda *a, **k: None
def wire_cols(sch, colors=None, focus=None):
    r = Rec(); S.draw(r, sch, sess.value, None, None, colors, focus); return r.lines
# --- default: nothing changes
base = wire_cols(win.sch)
chk("default colours: only live colours (green / dark green / blue)", {c for _w, c, t in base if "wire" in t} <= {S.ON, S.OFF, S.UNK})
# --- colouring a whole wire
name = win.signal_of(next(iter(win.sch.nid_of.values())), False)
sess.set_wire_color(name, "#ef4444"); root.update()
nid = next(i for n, i in win.sch.nid_of.items() if win.plan.name(n) == name)
cols = wire_cols(win.sch, sess.wire_colors)
mine = [c for _w, c, t in cols if f"net:{nid}" in t]
chk("every segment of the coloured wire uses the new colour", "#ef4444" in mine and not ({S.ON, S.OFF, S.UNK} & set(mine)))
others = {c for _w, c, t in cols if "wire" in t and f"net:{nid}" not in t}
chk("other wires keep their live colour", others <= {S.ON, S.OFF, S.UNK, S.WIRE_EDGE})
chk("colour is shared with the X-ray view", "#ef4444" in [c for _w, c, t in wire_cols(win.xsch, sess.wire_colors) if t])
chk("breadboard jumper wires and the wiring list use it", any(wb.color == "#ef4444" and wb.name == name for wb in win.board.wires) and any(row[4] == "red" and row[1] == name for row in __import__("vibesimulation.workspaces.logisim.ic.report", fromlist=["x"]).wire_rows(win.board)))
chk("the circuit text is untouched", "red" not in doc.text and "#ef4444" not in doc.text)
sess.set_wire_color(name, None); root.update()
chk("'Live colour' brings the default back", name not in sess.wire_colors and wire_cols(win.sch, sess.wire_colors) == base)
# --- hover trace
other = next(i for i in win.sch.nid_of.values() if i != nid)
fc = wire_cols(win.sch, None, nid)
chk("traced wire keeps its colour, thicker", all(wd > 2.4 for wd, c, t in fc if f"net:{nid}" in t and c in (S.ON, S.OFF, S.UNK)))
chk("every other wire is greyed out", all(c == WC.DIM for wd, c, t in fc if "wire" in t and f"net:{nid}" not in t))
# in the window: hover with the switch on / off
win.show("ic"); win.update(); root.update(); win.ic_zoom.fit(); win.update()
win.hover_on = True
win.trace(False, [f"net:{nid}"]); chk("hover sets the traced wire", win.focus_nid == nid)
win.trace_off(False); chk("leaving the wire clears it", win.focus_nid is None)
win.toggle_trace(); chk("switch turns hover trace off", win.hover_on is False)
win.trace(False, [f"net:{nid}"]); chk("no tracing while the switch is off", win.focus_nid is None)
win.toggle_trace(); chk("switch turns it on again", win.hover_on is True)
# pin hover traces its wire too
ch = win.plan.chips[0]; pin = next(p for p, n in ch.pins.items() if n is not None and n not in __import__("vibesimulation.workspaces.logisim.ic.mapper", fromlist=["x"]).TIES)
chk("hovering a chip pin traces its wire", win.net_of_tags([f"pin:{ch.ref}:{pin}"], False) is not None)
# --- colour from the window (popup) and right-click path
win.sel_net = nid
win.colour_selected(False); root.update()
pops = [c for c in win.winfo_children() if c.winfo_class() == "Toplevel"]
chk("Wire colour… opens the palette", len(pops) == 1)
pops[0].pick("#2563eb"); root.update()
chk("picking a colour colours the wire", sess.wire_colors.get(name) == "#2563eb")
sess.clear_wire_colors(); chk("clear all", not sess.wire_colors)
win.destroy(); root.update()
print("PASS" if ok else "FAILED"); root.destroy(); sys.exit(0 if ok else 1)
