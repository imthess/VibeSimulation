"""1.5.7: scrolling every zoomable view, and the IC library (numbering, search, IC view and X-ray view of the chip you click)."""
import sys, os, json, time, tkinter as tk
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.ui.window.main_window import MainWindow
from vibesimulation.workspaces.logisim.ic.view import open_ic_view
root = tk.Tk(); root.geometry("1300x820"); w = MainWindow(root); w.ctx.cfg.clear(); ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
def pump(n=6):
    for _ in range(n): root.update(); time.sleep(0.02)
text = json.dumps({"inputs": ["A", "B", "C"], "outputs": ["Y"], "gates": [
    {"id": "g1", "type": "NAND", "in": ["A", "B", "C"], "out": "n1"}, {"id": "g2", "type": "NOT", "in": ["C"], "out": "n2"},
    {"id": "g3", "type": "AND", "in": ["A", "n2"], "out": "n3"}, {"id": "g4", "type": "NOR", "in": ["n1", "n3"], "out": "Y"}]})
w.show("logisim"); w.doc.load_text(text); pump()
win = open_ic_view(w.ctx, w.doc, w.pages["logisim"]); pump(); win.refresh(); pump()
class E:                                                              # a fake mouse-wheel event
    def __init__(s, state=0, x=300, y=300): s.state, s.x, s.y = state, x, y
for key, z in (("gate", win.gate_zoom), ("ic", win.ic_zoom), ("xray", win.x_zoom)):
    win.show(key); pump(); z.fit(); pump()
    chk(f"{key}: no scrollbars when everything fits", not any(z.bars.shown))
    for _ in range(6): z.zoom_by(1.5)
    pump(); chk(f"{key}: zoomed in -> scrollbars appear", all(z.bars.shown))
    v0 = list(z.view); z.wheel(E(), -1); z.wheel(E(), -1); pump()
    chk(f"{key}: wheel scrolls up/down", z.view[2] < v0[2] and z.view[1] == v0[1])
    v0 = list(z.view); z.wheel(E(state=1), 1); pump(); chk(f"{key}: Shift+wheel scrolls sideways", z.view[1] > v0[1])
    s0 = z.view[0]; z.wheel(E(state=4), -1); pump(); chk(f"{key}: Ctrl+wheel zooms", z.view[0] < s0)
    v0 = list(z.view); z.bars._cmd(0, "moveto", 0.0); pump(); chk(f"{key}: dragging the bar moves the view", z.view[1] != v0[1])
    # every part of the drawing can be brought into view
    z.bars._cmd(1, "moveto", 1.0); z.bars._cmd(0, "moveto", 1.0); pump(); x0, y0, x1, y1 = z.extent(); s, ox, oy = z.view
    chk(f"{key}: the far corner can be reached", x1 * s + ox <= z.c.winfo_width() + 1 and y1 * s + oy <= z.c.winfo_height() + 1)
# the main circuit view
cv = w.pages["logisim"].views["circuit"]; w.show("logisim"); pump(); cv.fit(); pump()
for _ in range(5): cv.zoom_by(1.5)
pump(); chk("circuit view: scrollbars appear when zoomed", any(cv.bars.shown))
v0 = cv.view; cv.wheel(E(), -1); pump(); chk("circuit view: wheel scrolls", cv.view[2] != v0[2] and cv.view[0] == v0[0])
# Chips tab has no blank band after the content shrinks
win.show("chips"); pump(); win.draw_chips(); pump(); chk("chips: scroll position resets when everything fits", win.chip_canvas.yview()[0] == 0.0)
# IC library
win.show("lib"); pump(); n_all = len(win.lib_tree.get_children()); chk("library lists many chips, numbered 1..n", n_all > 50 and win.lib_tree.set(win.lib_tree.get_children()[0], "n") == "1" and win.lib_tree.set(win.lib_tree.get_children()[-1], "n") == str(n_all))
chk("count label", f"{n_all} of {n_all} chips" in win.lib_count.cget("text"))
win.lib_q.set("7411"); pump(); kids = win.lib_tree.get_children(); chk("search '7411' finds it, renumbered from 1", kids == ("7411",) and win.lib_tree.set("7411", "n") == "1")
win.lib_q.set("hex inverter"); pump(); chk("search by description (two words)", len(win.lib_tree.get_children()) >= 2 and all("inverter" in win.lib_tree.set(k, "title") for k in win.lib_tree.get_children()))
win.lib_q.set("zzzz"); pump(); chk("no match -> empty list and 0 of n", not win.lib_tree.get_children() and f"0 of {n_all}" in win.lib_count.cget("text"))
win.lib_q.set(""); win.lib_only.set(True); pump(); chk("only chips this circuit uses", set(win.lib_tree.get_children()) == {"7402", "7404", "7408", "7410"})
win.lib_only.set(False); pump(); win.lib_tree.selection_set("7411"); pump(10)
chk("clicking a chip names it", "7411" in win.lib_head.cget("text"))
chk("...and draws its IC view and X-ray view inline", len(win.lib_zoom[0].c.find_all()) > 20 and len(win.lib_zoom[1].c.find_all()) > 20)
a = len(win.lib_zoom[1].c.find_all()); win.lib_tree.selection_set("7400"); pump(10); chk("a different chip redraws them", "7400" in win.lib_head.cget("text") and len(win.lib_zoom[1].c.find_all()) > 20)
print("ALL OK" if ok else "FAILURES"); sys.exit(0 if ok else 1)
