"""1.5.8: the interaction recorder in the window (off by default; clicks, options, shortcuts, leaving, pages, files), the Interactions tab and Settings > Activity."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.common.interactions import REC
ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
from vibesimulation.ui.window.main_window import MainWindow
root = tk.Tk(); root.geometry("1500x950"); w = MainWindow(root); w.ctx.cfg.clear(); w.ctx.ask = lambda *a, **k: True; w.ctx.say = lambda *a, **k: None
REC.configure({}); REC.clear()
def pump(n=15):
    for _ in range(n): root.update(); time.sleep(0.02)
def click(widget, x=5, y=5):
    widget.event_generate("<ButtonPress-1>", x=x, y=y); widget.event_generate("<ButtonRelease-1>", x=x, y=y); pump(4)
w.show("home"); pump()
chk("recorder is off by default", not REC.on and not w.ctx.cfg.get("rec_on", False))
w.show("logisim"); pump(); click(w.pages["logisim"].views["circuit"].canvas, 200, 200)
chk("nothing is recorded while off", not REC.all())
# switch it on from Settings
w.show("settings"); pump(); st = w.pages["settings"]; st.pick("Activity"); pump(20)
labels = []
def walk(x):
    for c in x.winfo_children():
        if c.winfo_class() == "Label": labels.append(str(c.cget("text")))
        walk(c)
walk(st.rows)
chk("Settings has an Activity category with the recording switch", "Record my interactions" in labels and "Interactions to keep" in labels and "Self-checks" in labels)
chk("...and one switch per kind", all(t in labels for t in ("Record clicks", "Record options changed", "Record keyboard shortcuts", "Record leaving and returning", "Record pages and dialogs", "Record files chosen")))
sw = next(c for c in st.rows.winfo_children() for d in [c] if False) if False else None
def find_switch(x, row_text):
    for row in x.winfo_children():
        txt = []
        def lab(y):
            for c in y.winfo_children():
                if c.winfo_class() == "Label": txt.append(str(c.cget("text")))
                lab(c)
        lab(row)
        if row_text in txt:
            def sw(y):
                for c in y.winfo_children():
                    if hasattr(c, "flip"): return c
                    r = sw(c)
                    if r: return r
            return sw(row)
s = find_switch(st.rows, "Record my interactions"); chk("found the master switch", s is not None)
s.flip(); pump(); chk("switching it on starts recording", REC.on and w.ctx.cfg.get("rec_on") is True)
REC.clear()
w.show("logisim"); pump()
chk("opening a page is recorded", any(i.kind == "page" and "Logisim" in i.what for i in REC.all()))
# a click on a button
b = w.pages["logisim"].views["circuit"].canvas; click(b, 200, 200)
fit = next((c for c in root.winfo_children()), None)
def find_btn(x, text):
    for c in x.winfo_children():
        if getattr(c, "text", None) == text and hasattr(c, "cmd"): return c
        r = find_btn(c, text)
        if r: return r
fb = find_btn(w.pages["logisim"], "Fit"); chk("found the Fit button", fb is not None)
click(fb, 10, 10); chk("a button click is recorded by its name", any(i.kind == "click" and "“Fit”" in i.what for i in REC.all()))
# keys: shortcuts yes, typing no
root.focus_force(); pump(); root.event_generate("<KeyPress>", keysym="k", state=0x4); pump(4); root.event_generate("<KeyPress>", keysym="a"); root.event_generate("<KeyPress>", keysym="F5"); pump(4)
ks = [i.what for i in REC.all() if i.kind == "key"]
chk("Ctrl+K (a command) and F5 (a plain key) are recorded", any(k.startswith("pressed Ctrl+K") for k in ks) and "pressed F5" in ks)
chk("a plain letter is never recorded", not any(k.endswith(" A") or k.endswith(" a") for k in ks))
# menus
m = w.ctx.menu(); m.add_command(label="Open thing…", command=lambda: None); m.tk_popup(300, 300); pump(); m.activate(0); pump()
chk("a menu choice is recorded once, by name", sum(1 for i in REC.all() if "Open thing" in i.what) == 1)
# leaving and returning
root.event_generate("<FocusOut>"); w.tracker.away_since = None; w.tracker._check_left = lambda: None
w.tracker.away_since = time.time() - 125; root.event_generate("<FocusIn>"); pump(4)
chk("coming back is recorded with the time away", any("came back to the program after 2 min" in i.what for i in REC.all()))
# files and dialogs
class D:  # stand-in file dialog
    def __init__(s, *a, **k): s.result = "/home/user/secret/folder/design.v"
    def wait_window(s): pass
import vibesimulation.ui.window.context as C
old = C.FileDialog; C.FileDialog = D; w.ctx.choose_file("open", "Open Verilog", [".v"]); C.FileDialog = old
fi = [i.what for i in REC.all() if i.kind == "file"]
chk("a chosen file is recorded by name only", fi and "design.v" in fi[-1] and "secret" not in fi[-1])
# kinds can be switched off
w.ctx.cfg["rec_click"] = False; w.recording_changed(); n = len(REC.all()); click(fb, 10, 10); chk("a kind switched off stops being recorded", len(REC.all()) == n)
w.ctx.cfg["rec_click"] = True; w.recording_changed()
# the Activity tab
w.show("activity"); pump(); ap = w.pages["activity"]; ap.set_view("inter"); pump(10)
txt = ap.txt.get("1.0", "end")
chk("Interactions tab lists what was recorded", "Recording since" in txt and "opened the Logisim page" in txt and "“Fit”" in txt)
chk("the Activity page offers the tab", any(v == "inter" for _, v in __import__("vibesimulation.workspaces.activity.ui.activity_page", fromlist=["VIEWS"]).VIEWS))
click(ap.seg, 20, 10); pump(10); chk("clicking a tab of the page is recorded", any("tab “Log”" in i.what for i in REC.all())); ap.set_view("inter"); pump(10)
w.show("settings"); pump(); w.show("activity"); pump(40); chk("new events appear in the tab by themselves", "opened the Settings page" in ap.txt.get("1.0", "end"))
from vibesimulation.workspaces.activity.export import report
chk("the report has an Interactions section", "## Interactions" in report.build(w.ctx.cfg))
ap.clear(); pump(); chk("Clear on the tab clears the recording", not REC.all())
# off again
w.ctx.cfg["rec_on"] = False; w.recording_changed(); pump(); w.show("activity"); ap.set_view("inter"); pump(10)
chk("off: the tab explains how to turn it on", "Interaction recording is off" in ap.txt.get("1.0", "end"))
chk("turning it on/off is written to the log", any("interaction recording turned" in e.text for e in __import__("vibesimulation.common.activity", fromlist=["LOG"]).LOG.all()))
print("ALL OK" if ok else "FAILURES"); sys.exit(0 if ok else 1)
