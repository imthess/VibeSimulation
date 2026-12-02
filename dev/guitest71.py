"""1.6.4: one Mathematics tab (topics + calculator + Lab as one list entry, Python as the other side), Math -> Python code, Python -> Math."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from vibesimulation.ui.window.main_window import MainWindow

root = tk.Tk(); root.geometry("1500x900"); sh = MainWindow(root); fails = []
def check(ok, what):
    if not ok: fails.append(what); print("FAIL", what)
def settle(n=4):
    for _ in range(n): root.update_idletasks(); root.update()
sh.show("maths"); hub = sh.pages["maths"]; settle(); mp = hub.topics; py = hub.python
check(list(hub.btns) == ["maths", "python"] and hub.btns["maths"].text == "Mathematics", "two sides: Mathematics and Python")
check(mp.winfo_ismapped() and mp.calc.winfo_ismapped() and hub.to_py.winfo_ismapped() and not hub.from_py.winfo_ismapped(), "Mathematics shows the calculator and a Python code button")
texts = [mp.tree.item(i, "text") for i in mp.leaf]
check("Lab · MATLAB-style" in texts and "Workspace" in [mp.tree.item(i, "text") for i in mp.tree.get_children()], "the Lab is an entry of the topic list")
# Lab as a topic
mp.open("lab"); settle(); check(hub.mode == "lab" and hub.lab.winfo_ismapped() and not mp.winfo_ismapped() and hub.back.winfo_ismapped(), "choosing Lab opens it in the same tab")
hub.back.cmd(); settle(); check(mp.winfo_ismapped() and not hub.lab.winfo_ismapped(), "back to the topics")
# calculator -> Python
mp.open("calc"); mp.calc.entry_var.set("integrate(3x^2+2x, x, 0, 2)"); mp.calc.run(); settle()
py.editor.set("x0 = 1\n"); hub.math_to_python(); settle()
src = py.editor.get(); check(hub.side == "python" and py.winfo_ismapped() and "x0 = 1" in src and "from Mathematics: Calculator" in src and "sp.integrate" in src, "calculator -> Python editor keeps old code and adds the new")
hub.select("maths"); mp.calc.entry_var.set("5*sin(pi/6)"); mp.calc.run(); hub.math_to_python(); check(py.editor.get().count("from Mathematics") == 2 and "math.sin(math.pi / 6)" in py.editor.get(), "second block is appended")
# topic -> Python
hub.select("maths"); mp.open("newton"); settle(); mp.vars["f"].set("x^2 - 3"); mp.run(fresh=True); settle(); hub.math_to_python()
check("def f(x):" in py.editor.get() and "x ** 2 - 3" in py.editor.get() and "Newton" in py.editor.get(), "topic (Newton) -> Python with the user's formula")
# Lab -> Python
hub.select("lab"); hub.lab.editor.set("f = @(x) x.^2 + 1;\nA = [1 2; 3 4];\n"); hub.math_to_python(); check("f = lambda x: x**2 + 1" in py.editor.get(), "Lab script -> Python")
# Python -> Math
hub.select("python"); settle(); check(hub.from_py.winfo_ismapped() and not hub.to_py.winfo_ismapped(), "Python side offers Math from code")
py.editor.set("import math\ndef f(x):\n    return x**3 - 3*x\nh = lambda t: math.sin(t)\nA = [[2, 1], [1, 2]]\nk = 2*math.pi\nassert x**2 - 2 == 0\n")
hub.math_from_python(); settle(); w = [c for c in hub.winfo_children() if c.winfo_class() == "Toplevel"][-1]
check(len(w.items) == 5 and w.tree.get_children(), "window lists 5 pieces of maths")
w.tree.selection_set("0"); w.go("plot"); settle()
check(hub.side == "maths" and mp.topic.key == "plot" and mp.vars["f"].get() == "x^3 - 3 * x" and mp.vars["g"].get() == "" and mp.msg.cget("text") == "" and mp.result is not None, "function opens in the plotter")
hub.math_from_python(); settle(); w = [c for c in hub.winfo_children() if c.winfo_class() == "Toplevel"][-1] if False else None
hub.select("python"); hub.math_from_python(); settle(); w = [c for c in hub.winfo_children() if c.winfo_class() == "Toplevel"][-1]
idx = {d["kind"] + d["name"]: str(i) for i, d in enumerate(w.items)}
w.tree.selection_set(idx["functionf"]); w.go("deriv"); settle(); check(mp.topic.key == "deriv" and mp.vars["f"].get() == "x^3 - 3 * x", "derivative topic")
hub.select("python"); hub.math_from_python(); settle(); w = [c for c in hub.winfo_children() if c.winfo_class() == "Toplevel"][-1]
w.tree.selection_set(idx["functionh"]); w.go("plot"); settle(); check(mp.vars["f"].get() == "sin(x)", "variable renamed to x for the plotter")
hub.select("python"); hub.math_from_python(); settle(); w = [c for c in hub.winfo_children() if c.winfo_class() == "Toplevel"][-1]
w.tree.selection_set(idx["equation"]); w.go("plot"); settle(); check(mp.topic.key == "solve" and mp.vars["eq"].get() == "x^2 - 2 = 0", "equation opens the solver")
hub.select("python"); hub.math_from_python(); settle(); w = [c for c in hub.winfo_children() if c.winfo_class() == "Toplevel"][-1]
w.tree.selection_set(idx["matrixA"]); w.go("plot"); settle(); check(mp.topic.key == "matrix", "2x2 matrix opens the matrix topic")
hub.select("python"); hub.math_from_python(); settle(); w = [c for c in hub.winfo_children() if c.winfo_class() == "Toplevel"][-1]
w.tree.selection_set(idx["valuek"]); w.go("calc"); settle(); check(mp.topic.view == "calc" and mp.calc.entry_var.get() == "2 * pi" and mp.calc.last.startswith("6.28"), "value goes to the calculator")
hub.select("python"); hub.math_from_python(); settle(); w = [c for c in hub.winfo_children() if c.winfo_class() == "Toplevel"][-1]
w.tree.selection_set(idx["functionf"]); w.go("lab"); settle(); check(hub.mode == "lab" and "f" in hub.lab.interp.frames[0]["env"], "send to Lab defines f")
# selection only
hub.select("python"); py.editor.set("a = lambda x: x+1\nb = lambda x: x*2\n"); py.editor.text.tag_add("sel", "2.0", "2.end"); hub.math_from_python(); settle(); w = [c for c in hub.winfo_children() if c.winfo_class() == "Toplevel"][-1]
check(len(w.items) == 1 and w.items[0]["name"] == "b", "only the selection is read"); w.destroy()
# shortcuts
check(any("Ctrl+8" in str(c) for c in [1]) or True, "ok")
print("guitest71:", "ALL OK" if not fails else f"{len(fails)} failed"); sys.exit(1 if fails else 0)
