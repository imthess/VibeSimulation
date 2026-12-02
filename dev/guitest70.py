"""1.6.4: the Lab (MATLAB-style) page and the Python page: running, output, variables, figures, debugger, the two-way bridge, linting, reports."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from vibesimulation.ui.window.main_window import MainWindow

root = tk.Tk(); root.geometry("1500x900"); sh = MainWindow(root); fails = []
def check(ok, what):
    if not ok: fails.append(what); print("FAIL", what)
def settle(n=3):
    for _ in range(n): root.update_idletasks(); root.update()
def wait(cond, secs=15):
    t0 = time.time()
    while time.time() - t0 < secs:
        settle(1); time.sleep(0.02)
        if cond(): return True
    return False
def idle(pg, secs=20):
    ok = wait(lambda: not pg.busy if hasattr(pg, "busy") else (not pg.running and not pg.done), secs); settle(4); pg.flush() if hasattr(pg, "flush") else None; settle(3); return ok
def out(pg): return pg.out.get("1.0", "end")

sh.show("maths"); hub = sh.pages["maths"]; hub.select("lab"); settle(); lab = hub.lab
check(sh.current == "maths" and lab.winfo_ismapped() and "lab" not in sh.rail.keys and "python" not in sh.rail.keys, "one tab holds Topics, Lab and Python")
hub.select("topics"); settle(); check(hub.topics.winfo_ismapped() and not lab.winfo_ismapped(), "Topics side"); hub.select("lab"); settle()
# the command window
lab.cmd_var.set("A = [1 2; 3 4]; x = A \\ [5; 6]"); lab.run_command(); check(idle(lab), "command finishes")
lab.cmd_var.set("x"); lab.run_command(); idle(lab)
check("-4.0000" in out(lab) and "4.5000" in out(lab), "x = A\\b shown: " + out(lab)[-200:])
check("A" in lab.tree.get_children() and "x" in lab.tree.get_children(), "variables listed")
lab.tree.selection_set("A"); settle(); check("1     2" in lab.detail.get("1.0", "end"), "variable detail")
# an error is plain, with the line
lab.cmd_var.set("[1 2 3] * [4 5 6]"); lab.run_command(); idle(lab)
check("Error: Incorrect dimensions" in out(lab), "error message")
# the sample script: runs, makes two figures
lab.run_all(); check(idle(lab, 30), "sample script ends")
check("Error" not in out(lab).split("Incorrect dimensions")[-1], "sample script has no error: " + out(lab)[-300:])
check(len(lab.interp.figs.figs) == 2, f"two figures: {len(lab.interp.figs.figs)}"); check(len(lab.plots) == 1 and len(lab.plots[0].find_all()) > 30, "figure drawn")
svg = lab.plots[0].svg(); check("<polyline" in svg, "figure exports as svg")
# debugger: breakpoint, step, call stack
lab.editor.set("function r = sq(v)\n    r = v * v;\nend\na = 3;\nb = sq(a);\nc = b + 1;\n"); lab.editor.breakpoints = {5}; lab.set_breakpoints({5}); lab.editor.number()
lab.run_all(); check(wait(lambda: lab.paused and lab._shown_pause), "stops at the breakpoint"); settle(6)
check(lab.editor.marker_line == 5, f"marker on line 5: {lab.editor.marker_line}"); check("a" in lab.tree.get_children(), "variables visible while paused")
lab.step("in"); check(wait(lambda: lab.paused and lab._pause_frames[-1][0] == "sq"), "steps into the function"); wait(lambda: lab._shown_pause or True, 1); settle(6)
check(wait(lambda: lab.stack.size() == 2, 3), f"call stack has two frames: {lab.stack.size()}"); check(wait(lambda: "v" in lab.tree.get_children(), 3), "function variables shown")
lab.cmd_var.set("v + 1"); lab.run_command(); settle(4); lab.flush(); check("ans = 4" in out(lab), "command runs while paused")
lab.step("out"); check(wait(lambda: lab.paused and lab._pause_frames[-1][0] != "sq"), "steps out"); settle(6)
lab.step(None); check(idle(lab), "continues to the end")
check("c" in lab.tree.get_children(), "script finished after debugging")
lab.editor.breakpoints = set(); lab.set_breakpoints(set()); lab.interp.debugging = False
# stop an endless loop
lab.editor.set("k = 0;\nwhile true\n  k = k + 1;\nend\n"); lab.run_all(); wait(lambda: lab.running, 3); time.sleep(0.2); lab.stop(); check(idle(lab, 5), "stop ends an endless loop"); check("Stopped" in out(lab), "says stopped")
# errors inside a script mark the line
lab.editor.set("x = 1;\ny = undefined_thing + 1;\n"); lab.run_all(); idle(lab)
check(lab.editor.error_lines.get(2), "error line marked"); check("Unrecognized function or variable 'undefined_thing'" in out(lab), "message names the thing")
# sections
lab.editor.set("%% one\na1 = 1;\n%% two\nb1 = 2;\n"); lab.editor.goto(4); lab.run_section(); idle(lab)
check("b1" in lab.tree.get_children() and "a1" not in lab.tree.get_children(), "run section runs only that section")
# subplots / 3-D / bar / hist
lab.cmd_var.set("clf; close all; subplot(1,2,1); bar([3 1 2]); title('b'); subplot(1,2,2); [X,Y]=meshgrid(-2:0.5:2); surf(X,Y,X.^2+Y.^2);"); lab.run_command(); idle(lab)
check(len(lab.plots) == 2, f"two axes shown: {len(lab.plots)}"); check(type(lab.plots[1]).__name__ == "Surface3D", "surf is 3-D")
lab.cmd_var.set("close all; hist(randn(1,500), 12); xlabel('v')"); lab.run_command(); idle(lab); check(len(lab.plots) == 1, "histogram")
# real-time update in a loop
lab.editor.set("figure; h = 0;\nfor k = 1:30\n  plot(1:k, (1:k).^2); drawnow; pause(0.01);\nend\n"); lab.run_all(); check(idle(lab, 20), "animation loop runs")
# workspace save / load
tmp = tempfile.mkdtemp(); p = os.path.join(tmp, "w.mat").replace("\\", "/")
lab.cmd_var.set(f"save('{p}', 'A', 'x')"); lab.run_command(); wait(lambda: not lab.running); lab.clear_all(); settle(); lab.cmd_var.set(f"load('{p}'); A"); lab.run_command(); idle(lab)
check("x" in lab.tree.get_children(), "mat file round trip")
# autocompletion list
check("polyfit" in lab.complete_lab("polyf", ""), "completion offers functions")
# report
from vibesimulation.workspaces.lab.ui.report import build_report
lab.editor.set("%% a\nx = 2+2\nplot(1:3)\n%% b\ndisp('hello')\n"); rp = os.path.join(tmp, "r.html")
lab.ctx.choose_file = lambda *a, **k: rp; lab.export_report(); check(wait(lambda: os.path.exists(rp), 20), "report written"); settle(4)
txt = open(rp, encoding="utf-8").read(); check("x = 4" in txt and "hello" in txt and "<svg" in txt, "report has code, output and figure")
rp2 = os.path.join(tmp, "r.md"); lab.ctx.choose_file = lambda *a, **k: rp2; lab.export_report(); check(wait(lambda: os.path.exists(rp2), 20), "markdown report written"); settle(6)
check("```matlab" in open(rp2, encoding="utf-8").read() and os.path.exists(os.path.join(tmp, "r_figure1.svg")), "markdown report with figure files")

# ---------- the Python page
hub.select("python"); settle(); py = hub.python; check(py.winfo_ismapped(), "python page shows")
py.editor.set("import math\nx = math.sqrt(49)\nprint('seven is', x)\nlab.set('fromPy', [1, 2, 3])\nlab.eval('total = sum(fromPy)')\ny = lab.get('total')\nprint('lab total', y)\n")
py.run_file(); check(idle(py, 30), "python run ends")
check("seven is 7.0" in out(py) and "lab total 6.0" in out(py), "python output and bridge: " + out(py)[-300:])
check(wait(lambda: "x" in py.tree.get_children(), 5), "python variables listed")
check("total" in lab.interp.frames[0]["env"] and "fromPy" in lab.interp.frames[0]["env"], "python wrote into the Lab")
# errors and linting
py.editor.set("a = 1\nb = a + undefined_name\nimport os\n"); py.run_lint(); settle()
check(any("Undefined name" in m for _, _, _, m in py._lint_items) and any("never used" in m for _, _, _, m in py._lint_items), "lint finds undefined name and unused import")
py.editor.set("def f(:\n  pass\n"); py.run_lint(); check(py._lint_items and py._lint_items[0][2] == "error", "lint finds syntax error")
py.editor.set("x = 1\nraise ValueError('boom')\n"); py.run_file(); idle(py)
check("ValueError: boom" in out(py) and "line 2" in out(py), "traceback shown"); check(wait(lambda: py.editor.error_lines.get(2), 3), "error line marked in Python")
# console
py.cmd_var.set("2 ** 10"); py.run_console(); idle(py); check("1024" in out(py), "console evaluates expressions")
# Lab calls Python
hub.select("lab"); settle(); lab.cmd_var.set("r = py.call('math.hypot', 3, 4); s = py.eval('[i*i for i in range(4)]')"); lab.run_command(); check(idle(lab, 20), "py call from Lab ends")
env = lab.interp.frames[0]["env"]; check(env["r"].d[0] == 5.0 and env["s"].d == [0.0, 1.0, 4.0, 9.0], "Lab calls Python and gets values")
lab.cmd_var.set("py.exec('print(\"printed in python\")')"); lab.run_command(); idle(lab); check("printed in python" in out(lab), "python output reaches the Lab window")
# Send to Lab / Get from Lab
hub.select("python"); settle(); py.tree.selection_set("x"); py.to_lab(); idle(py); check("x" in lab.interp.frames[0]["env"], "send to Lab button")
lab.interp.frames[0]["env"]["M2"] = lab.interp.frames[0]["env"]["A"]; py.lab_var.set("M2"); py.from_lab(); idle(py)
py.cmd_var.set("M2"); py.run_console(); idle(py); check("[[4.0, -2.0]" in out(py) or "array" in out(py), "Get from Lab button: " + out(py)[-150:])
# completion
check("print" in py.complete("pri", "") and "sqrt" in py.complete("math.sq", "import math\nmath.sq"), "python completion (names and module members)")
py.svc.stop()
print("guitest70:", "ALL OK" if not fails else f"{len(fails)} FAILED")
sys.exit(1 if fails else 0)
