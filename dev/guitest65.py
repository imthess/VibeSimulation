"""1.5.7: the AI box sizes itself on every Tk/Python (Text.count answers), crashes and broken widgets reach the Activity log by themselves."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.common import activity
from vibesimulation.ui.controls.textfit import display_lines
ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
from vibesimulation.ui.window.main_window import MainWindow
from vibesimulation.ui.window import health
root = tk.Tk(); root.geometry("1400x900"); w = MainWindow(root); w.ctx.cfg.clear(); w.ctx.ask = lambda *a, **k: None; w.ctx.say = lambda *a, **k: None
def pump(n=20):
    for _ in range(n): root.update(); time.sleep(0.02)
w.show("logisim"); pump(); a = w.assist; a.show(); pump(30)
ls = w.ctx.f_body.metrics("linespace")
chk("empty prompt box is one line high", a.field.winfo_height() <= ls + 40)
chk("panel is small", a.panel.winfo_height() < 300)
a.field.txt.insert("1.0", "line one\nline two\nline three"); pump(); chk("grows with the text", a.field.winfo_height() > ls * 2)
# a Text.count that answers an int / a tuple / nothing / raises -> still a sane number
t = tk.Text(root, height=5); t.pack(); t.insert("1.0", "a\nb"); pump(5)
chk("display_lines counts", display_lines(t) == 2)
class Fake:
    def __init__(s, r): s.r = r; s.tk = s
    def call(s, *a):
        if isinstance(s.r, Exception): raise s.r
        return s.r
    def __str__(s): return ".x"
    def index(s, i): return "3.0"
chk("tk answers an int", display_lines(Fake(4)) == 4); chk("tk answers a tuple", display_lines(Fake((5,))) == 5)
chk("tk answers nothing", display_lines(Fake(())) == 1); chk("tk raises -> logical lines", display_lines(Fake(tk.TclError("x"))) == 3)
# crashes reach the log
n0 = len(activity.LOG.all())
root.after(1, lambda: 1 / 0); pump(10)
chk("a crashed callback is logged", any(e.source == "ui" and e.level == "error" and "ZeroDivision" in e.text for e in activity.LOG.all()[n0:]))
# the self-check sees a broken bar by itself
a.panel.configure(height=700); root.update_idletasks()
pr = health.problems(w)
chk("self-check flags a tall prompt bar", "ai-bar" in pr and pr["ai-bar"][0] == "error")
w.health.tick(); chk("...and logs it", any(e.source == "check" and "prompt bar" in e.text for e in activity.LOG.all()))
from vibesimulation.workspaces.activity.core.findings import analyze
f = analyze(activity.LOG.all(), {}); chk("Findings list the internal error and the self-check", any("internal error" in r[1] for r in f) and any(r[1].startswith("Self-check") for r in f))
chk("startup line with Python and Tk versions", any(e.source == "system" and "Tk" in e.text for e in activity.LOG.all()))
print("ALL OK" if ok else "FAILURES"); sys.exit(0 if ok else 1)
