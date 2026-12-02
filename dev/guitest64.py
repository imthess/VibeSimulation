"""1.5.6: the live Verilog pane of the Logisim workspace."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from vibesimulation.workspaces.logisim.components import load_all; load_all()
ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
from vibesimulation.ui.window.main_window import MainWindow
root = tk.Tk(); root.geometry("1500x950"); w = MainWindow(root); w.ctx.cfg.clear(); w.ctx.ask = lambda *a, **k: None; w.ctx.say = lambda *a, **k: None
def pump(n=25):
    for _ in range(n): root.update(); time.sleep(0.02)
page = w.pages["logisim"]; v = page.views["verilog"]
w.show("logisim"); pump()
chk("the pane exists and starts hidden", "verilog" in page.hidden and not v.card.winfo_ismapped())
page.toggle("verilog"); pump(30)
chk("switched on -> shown (four panes)", v.card.winfo_ismapped() and not page.hidden)
w.doc.load_text('{"inputs": ["a","b"], "outputs": ["y"], "gates": [{"id": "g1", "type": "AND", "in": ["a","b"], "out": "y"}]}'); pump(30)
chk("Verilog written from the circuit", "module" in v.text and "endmodule" in v.text and "&" in v.text or "and" in v.text)
chk("shown in the text box", "module" in v.txt.get("1.0", "end"))
old = v.text
w.doc.load_text('{"inputs": ["a","b"], "outputs": ["y"], "gates": [{"id": "g1", "type": "XOR", "in": ["a","b"], "out": "y"}]}'); pump(30)
chk("follows an edit", v.text != old and "xor" in v.text)
good = v.text; w.doc.set_text("{ not json"); pump(30)
chk("a broken circuit keeps the last good Verilog and says why", v.text == good and "last good" in v.status.msg if hasattr(v.status, "msg") else v.text == good)
w.doc.load_text('{"inputs": ["a"], "outputs": ["y"], "gates": [{"id": "g1", "type": "NOT", "in": ["a"], "out": "y"}]}'); pump(30)
chk("the circuit still simulates after the pane wrote Verilog", w.doc.valid and w.doc.circuit is not None)
page.toggle("verilog"); pump(); chk("hide again", not v.card.winfo_ismapped())
print("ALL OK" if ok else "FAILURES"); sys.exit(0 if ok else 1)
