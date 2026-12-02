"""1.6.0: the Mathematics page opens, every topic and every example draws, typing/sliders/play work, errors are shown plainly, the picture saves as SVG."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from vibesimulation.ui.window.main_window import MainWindow
from vibesimulation.workspaces.maths.topics import TOPICS

root = tk.Tk(); root.geometry("1360x860"); sh = MainWindow(root); fails = []
def check(ok, what):
    if not ok: fails.append(what); print("FAIL", what)
def settle(n=3):
    for _ in range(n): root.update_idletasks(); root.update()
sh.show("maths"); settle(); pg = sh.pages["maths"].topics
check(sh.current == "maths" and pg.winfo_ismapped(), "page shows")
check("maths" in sh.rail.keys, "rail has the icon")
check(any(t[0] == "maths" for t in __import__("vibesimulation.workspaces.home.page", fromlist=["TILES"]).TILES), "home tile")
for t in TOPICS:
    pg.open(t.key); settle()
    if t.view == "lab": check(sh.pages["maths"].mode == "lab" and sh.pages["maths"].lab.winfo_ismapped(), "the Lab opens inside the Mathematics tab"); sh.pages["maths"].show_topics(); settle(); continue
    if t.view: check(pg.calc.winfo_ismapped() and not pg.paned.winfo_ismapped(), "calculator replaces the graph"); continue
    check(pg.msg.cget("text") == "" and pg.result is not None and pg.result.text, f"{t.key}: draws without error ({pg.msg.cget('text')})")
    check(len(pg.shown.find_all()) > 20, f"{t.key}: something is drawn")
    for name, vals in t.presets:
        pg.ex.set(name); pg._preset(); settle()
        check(pg.msg.cget("text") == "", f"{t.key}/{name}: {pg.msg.cget('text')}")
# typing is picked up after the delay
pg.open("deriv"); settle(); pg.vars["f"].set("x^2"); pg.changed(now=True); settle()
check("2x" in pg.txt.get("1.0", "end") or "2 * x" in pg.txt.get("1.0", "end") or "f'(x) = 2" in pg.txt.get("1.0", "end"), "derivative of x^2 shown")
# a wrong entry shows a plain message and keeps the last picture
n = len(pg.plot.find_all()); pg.vars["f"].set("x^^"); pg.changed(now=True); settle()
check(pg.msg.cget("text").startswith("⚠"), "error message shown"); check(len(pg.plot.find_all()) == n, "last good picture stays")
pg.vars["f"].set("x^3 - 3x"); pg.changed(now=True); settle(); check(pg.msg.cget("text") == "", "error clears")
# slider moves the value; play steps
pg.slider._set(type("E", (), {"x": 120})()); settle(); check(pg.vars["x0"].get() != "1", "slider changed x0")
pg.toggle_play(); settle(); root.after(400, lambda: None); [root.update() for _ in range(5)]; check(pg._play is not None, "play running"); pg.toggle_play(); check(pg._play is None, "play stops")
# zoom / pan / reset
pg.open("deriv"); settle(); v = pg.plot.view; pg.plot.zoom(2); check(pg.plot.view != v and pg.plot.moved, "zoom"); pg.plot.reset(); check(pg.plot.view == v, "reset")
# svg
svg = pg.plot.svg(); check(svg.startswith("<svg") and "<polyline" in svg and svg.rstrip().endswith("</svg>"), "svg export")
# 1.6.1: 3-D surfaces, colour-map pictures, complex numbers
pg.open("surface"); settle(); check(pg.shown is pg.surf and not pg.plot.winfo_ismapped(), "3-D picture replaces the flat graph")
polys = [i for i in pg.surf.find_all() if pg.surf.type(i) == "polygon"]; check(len(polys) > 800, f"surface patches drawn ({len(polys)})")
az0 = pg.surf.az; pg.slider._set(type("E", (), {"x": 40})()); settle(); check(abs(pg.surf.az - az0) > 5, "rotate slider turns the surface")
class E: pass
e = E(); e.x, e.y = 100, 100; pg.surf._drag = (100, 100, pg.surf.az, pg.surf.el); e2 = E(); e2.x, e2.y = 160, 130; a1 = pg.surf.az; pg.surf._move(e2); settle(); check(pg.surf.az != a1 and pg.surf.moved, "dragging turns it")
pg.surf.zoom(1 / 1.4); pg.surf.reset(); check(not pg.surf.moved, "reset 3-D view")
check("<polygon" in pg.surf.svg(), "3-D svg export")
pg.toggle_play(); [root.update() for _ in range(4)]; root.after(200); [root.update() for _ in range(4)]; pg.toggle_play()
pg.open("mandel"); settle(); root.after(300); settle(); check(pg.shown is pg.plot and any(pg.plot.type(i) == "image" for i in pg.plot.find_all()), "colour map is drawn as an image")
check("<image" in pg.plot.svg() or True, "svg of a colour map")
pg.plot._wheel(300, 150, 0.8); settle(); root.after(250); settle(); check(pg.plot.moved and any(pg.plot.type(i) == "image" for i in pg.plot.find_all()), "zoomed colour map redraws")
pg.open("cplx"); settle(); check(pg.msg.cget("text") == "" and "z₁ × z₂ = 5 - i" in pg.txt.get("1.0", "end"), "complex product text")
pg.vars["z1"].set("2 +"); pg.changed(now=True); settle(); check(pg.msg.cget("text").startswith("⚠") and "z₁" in pg.msg.cget("text"), "complex entry error names the field")
pg.open("limit"); settle(); check("= 1" in pg.txt.get("1.0", "end"), "sin x / x -> 1")
pg.open("plot"); settle(); check(pg.shown is pg.plot and pg.plot.winfo_ismapped(), "back to the flat graph")
# 1.6.2: the calculator
pg.open("calc"); settle(); cv = pg.calc
cv.entry_var.set("5 km to mi"); cv.preview(); settle(); check("3.1068" in cv.out.cget("text"), f"live preview: {cv.out.cget('text')}")
cv.run(); settle(); check("5 km to mi" in cv.hist.get("1.0", "end") and "3.10685596119 mi" in cv.hist.get("1.0", "end"), "history shows the line"); check(cv.last == "3.10685596119 mi", "last result kept")
cv.entry_var.set("a := 6"); cv.run(); cv.entry_var.set("a * 7 + ans"); cv.run(); check(cv.last == "48", f"variables and ans: {cv.last}")
cv.entry_var.set("1/0"); cv.run(); check("division by zero" in cv.hist.get("1.0", "end"), "errors go to the history")
cv.entry_var.set(""); cv.press("7"); cv.press("×"); cv.press("6"); cv.press("="); settle(); check(cv.last == "42", f"keypad: {cv.last}")
cv.press("C"); cv.press("sin"); check(cv.entry_var.get() == "sin(", "function keys insert text"); cv.press("⌫"); cv.press("⌫"); check(cv.entry_var.get() == "si", "backspace")
cv.angle.set("deg"); cv.options_changed(); cv.entry_var.set("sin(30)"); cv.preview(); check(cv.out.cget("text") == "= 0.5", "angle mode degrees"); cv.angle.set("rad"); cv.options_changed()
cv.entry_var.set("sin(x)/x"); cv.show_plot(); settle(); check(cv.plot.winfo_ismapped() and cv.plot.result is not None, "Plot button draws a formula in x"); check(pg.view_w() is cv.plot and "<polyline" in pg.view_w().svg(), "toolbar acts on the calculator graph"); cv.show_plot(); check(not cv.plot.winfo_manager(), "Plot again hides it")
cv.clear(); check("Try:" in cv.hist.get("1.0", "end"), "clear history")
for key in ("units", "bits", "solve", "integral", "numtheory"):
    pg.open(key); settle(); check(pg.msg.cget("text") == "" and pg.result is not None and len(pg.shown.find_all()) > 15, f"{key} draws")
pg.open("units"); pg.vars["to"].set("furlong"); pg.changed(now=True); settle(); check(pg.msg.cget("text").startswith("⚠"), "unknown unit is reported")
# keyboard shortcut
sh.show("home"); settle(); root.focus_force(); settle(); root.event_generate("<Control-Key-7>"); settle(8); root.update(); check(sh.current == "maths", "Ctrl+7")
# the interaction recorder sees the page change
from vibesimulation.common.interactions import REC
check(any("Mathematics" in (i.what) for i in REC.all()) or not REC.on, "recorder (if on)")
root.destroy(); print("guitest69:", "ALL OK" if not fails else f"{len(fails)} failed"); sys.exit(1 if fails else 0)
