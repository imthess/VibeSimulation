"""1.5.4: the Waveform tab's external viewer button, and the viewer helper (a fake 'gtkwave' script stands in for the real one)."""
import os, stat, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from vibesimulation.workspaces.logisim.components import load_all; load_all()
from vibesimulation.workspaces.verilog.export import viewers
from vibesimulation.workspaces.verilog.export.vcd import parse_vcd
ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
saved = {k: os.environ.pop(k, None) for k in ("VIBE_GTKWAVE",)}
d = tempfile.mkdtemp(); log = os.path.join(d, "called.txt"); fake = os.path.join(d, "fakeviewer")
open(fake, "w").write(f'#!/bin/sh\necho "$1" > {log}\n'); os.chmod(fake, os.stat(fake).st_mode | stat.S_IEXEC)
path_before = os.environ["PATH"]; os.environ["PATH"] = d                                   # a PATH with no viewer
chk("no viewer on the PATH -> find_viewer is None", viewers.find_viewer() is None)
try: viewers.open_in_viewer("x"); chk("open without a viewer raises", False)
except OSError as e: chk("open without a viewer raises a clear error", "gtkwave" in str(e))
os.environ["VIBE_GTKWAVE"] = fake
chk("VIBE_GTKWAVE finds the viewer", viewers.find_viewer() == ("gtkwave", fake))
name, p = viewers.open_in_viewer("$timescale 1ns $end\n$enddefinitions $end\n#0\n"); time.sleep(0.6)
chk("the viewer is started on a .vcd file", name == "gtkwave" and p.endswith(".vcd") and os.path.exists(log) and open(log).read().strip() == p)
os.environ["PATH"] = path_before
from vibesimulation.ui.window.main_window import MainWindow
root = tk.Tk(); root.geometry("1400x900"); w = MainWindow(root); w.ctx.cfg.clear(); w.ctx.ask = lambda *a, **k: None; w.ctx.say = lambda *a, **k: None
def pump(n=3):
    for _ in range(n): root.update(); time.sleep(0.02)
w.show("vlsi"); pump(); wt = w.pages["vlsi"].dock.tab["wave"]
from vibesimulation.workspaces.verilog.core.tb import run_testbench
res = run_testbench("module tb; reg c; initial begin c = 0; #5 c = 1; #5 $finish; end endmodule", top="tb")
os.environ["VIBE_GTKWAVE"] = fake; wt.show(res); pump()
chk("the button appears when a viewer exists", wt.vbtn.winfo_manager() == "pack" and "GTKWave" in wt.vbtn.text)
os.environ.pop("VIBE_GTKWAVE"); os.environ["PATH"] = d; wt.show(res); pump()
chk("the button is hidden when there is no viewer", wt.vbtn.winfo_manager() == "")
os.environ["PATH"] = path_before; os.environ["VIBE_GTKWAVE"] = fake; wt.show(res); wt.doc = w.vdoc; os.remove(log); wt.open_external(); time.sleep(0.6); pump()
chk("pressing it starts the viewer on the run's VCD", os.path.exists(log) and "c" in parse_vcd(open(open(log).read().strip()).read())[1])
print("ALL OK" if ok else "FAILURES"); sys.exit(0 if ok else 1)
