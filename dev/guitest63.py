"""1.5.5: Logisim <-> Verilog interchange from the UI (menus, commands, page switch, Verilog download)."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from vibesimulation.workspaces.logisim.components import load_all; load_all()
ok = True
def chk(n, c):
    global ok; print(("ok  " if c else "FAIL"), n); ok = ok and bool(c)
from vibesimulation.ui.window.main_window import MainWindow
root = tk.Tk(); root.geometry("1400x900"); w = MainWindow(root); w.ctx.cfg.clear(); w.ctx.ask = lambda *a, **k: None
said = []; w.ctx.say = lambda *a, **k: said.append(a)
def pump(n=3):
    for _ in range(n): root.update(); time.sleep(0.02)
V = "module m(input a, input b, output y, output z); assign y = a & b; assign z = a ^ b; endmodule\n"
w.show("vlsi"); pump(); chk("sample errors none", w.vdoc.set_verilog(V) == [])
chk("to_logisim succeeds", w.to_logisim()); pump()
chk("the page switched to Logisim", w.current == "logisim")
w.doc.set_inputs({"a": 1, "b": 1}); out = {p.name: v for p, v in [(p, w.doc.outputs_now().get(p.name)) for p in w.doc.circuit.outputs]} if hasattr(w.doc, "outputs_now") else None
chk("the circuit has the pins a b y z", [p.name for p in w.doc.circuit.inputs] == ["a", "b"] and [p.name for p in w.doc.circuit.outputs] == ["y", "z"])
text = w.logisim_as_verilog(); chk("Logisim -> Verilog text", text and "module" in text and "endmodule" in text)
d = tempfile.mkdtemp(); p = os.path.join(d, "out.v"); w.actions._save = lambda t, ext, name, body: (open(p, "w").write(body), p)[1]
w.logisim_verilog_save(); chk("Download Verilog writes a .v file", os.path.exists(p) and "module" in open(p).read())
w.vdoc.new_blank("module x; endmodule\n"); chk("to_verilog succeeds", w.to_verilog()); pump()
chk("the page switched to VLSI and holds the module", w.current == "vlsi" and "module" in w.vdoc.verilog_project())
labels = []
class M:
    def add_command(self, **k): labels.append(k.get("label"))
    def add_separator(self, *a, **k): pass
    def add_cascade(self, **k): pass
    def add_checkbutton(self, **k): pass
from vibesimulation.workspaces.verilog import menus as vm
vm.file_menu.__globals__  # imported fine
w.show("vlsi"); vm.export_menu(w, M()); chk("Verilog export menu lists Logisim project", "Logisim project (.json)" in labels)
cmds = [c.title for c in w.commands]
chk("command palette has the three interchange entries", all(t in cmds for t in ("Open this project in the Logisim workspace", "Open this project in the Verilog workspace", "Download Verilog (.v) from this circuit")))
print("ALL OK" if ok else "FAILURES"); sys.exit(0 if ok else 1)
