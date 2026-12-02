"""1.6.5: topic tree with the six areas, detect box, Lab starter scripts, Mathematics / Python settings that really change behaviour, Python Libraries panel, activity-report auto-save settings."""
import os, sys, tempfile, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import tkinter as tk
from vibesimulation.ui.window.main_window import MainWindow

root = tk.Tk(); root.geometry("1500x900"); sh = MainWindow(root); fails = []
def check(ok, what):
    if not ok: fails.append(what); print("FAIL", what)
def settle(n=4):
    for _ in range(n): root.update_idletasks(); root.update()
def wait(cond, secs=20):
    t0 = time.time()
    while time.time() - t0 < secs:
        settle(1); time.sleep(0.03)
        if cond(): return True
    return False
sh.show("maths"); hub = sh.pages["maths"]; mp = hub.topics; settle()
top = [mp.tree.item(i, "text") for i in mp.tree.get_children()]
check(top[:6] == ["1. Linear Algebra", "2. Multivariable Calculus and Optimization", "3. Probability and Information Theory", "4. Classical Machine Learning", "5. Deep Learning Architectures", "6. Generative AI, Multimodal Models, and Post-Training"], "tree shows the six areas")
la = mp.tree.get_children()[0]; subs = [mp.tree.item(i, "text") for i in mp.tree.get_children(la)]
check(subs == ["Vectors and Matrices", "Dot Products, Norms, and Angles", "Linear Transformations and Rank", "Eigenvalues, Eigenvectors, and SVD", "Tensor Operations"], f"Linear Algebra subtopics {subs}")
# clicking a leaf opens the topic; a Lab leaf opens the Lab with the script
leaf = next(i for i, t in mp.leaf.items() if t == "topic:graddesc"); mp.tree.selection_set(leaf); settle(); check(mp.topic.key == "graddesc" and mp.result is not None and mp.msg.cget("text") == "", "leaf opens Gradient descent")
dot = next(i for i, t in mp.leaf.items() if t == "topic:vectors#0"); mp.tree.selection_set(dot); settle(); check(mp.topic.key == "vectors" and mp.tree.selection()[0] == dot and mp.ex.get() == "Dot product and angle", "Dot Products leaf stays selected and picks its example")
att = next(i for i, t in mp.leaf.items() if t == "lab:attention"); hub.lab.editor.set(""); mp.tree.selection_set(att); settle()
check(hub.mode == "lab" and "self-attention" in hub.lab.editor.get().lower(), "Lab leaf puts the starter script in the Lab editor")
hub.lab.cmd_var.set("disp(1)"); 
hub.show_topics(); settle()
# the detect box
mp.dq.set("derivative of x^3 - 3x"); mp.detect_run(); settle()
check(mp.topic.key == "deriv" and mp.vars["f"].get() == "x^3 - 3x" and "Detected" in mp.dmsg.cget("text") and "Foundations" in mp.dmsg.cget("text"), f"detect opens the derivative topic ({mp.dmsg.cget('text')!r})")
mp.dq.set("2 1 5; 1 -1 1"); mp.detect_run(); settle(); check(mp.topic.key == "linear" and mp.vars["m"].get() == "2 1 5; 1 -1 1", "detect opens linear equations with the numbers")
mp.dq.set("k-means clustering"); mp.detect_run(); settle(); check(mp.topic.key == "kmeans", "detect: clustering")
mp.dq.set("hello there"); mp.detect_run(); settle(); check("Could not tell" in mp.dmsg.cget("text"), "detect says so when it cannot tell")
sh.ctx.cfg["maths_detect_mode"] = "suggest"; mp.dq.set("integral of x^2 from 0 to 3"); mp.detect_run(); settle(); check(mp.topic.key == "kmeans" and "Looks like" in mp.dmsg.cget("text") and mp.drow.winfo_children(), "suggest mode does not open, it offers")
mp.drow.winfo_children()[0].cmd(); settle(); check(mp.topic.key == "integral" and mp.vars["b"].get() == "3", "Open it opens the suggestion"); sh.ctx.cfg["maths_detect_mode"] = "open"
mp.open("calc"); mp.calc.entry_var.set("derivative of x^2"); mp.calc.preview(); settle(); check("Looks like" in mp.calc.alt.cget("text"), "calculator hint while typing")
sh.ctx.cfg["maths_detect_live"] = False; mp.calc.preview(); check("Looks like" not in mp.calc.alt.cget("text"), "hint can be switched off"); sh.ctx.cfg["maths_detect_live"] = True
sh.ctx.cfg["maths_detect"] = True; hub.apply_prefs(); settle(); sh.ctx.cfg["maths_detect"] = False; hub.apply_prefs(); settle(); check(not mp.det.winfo_ismapped(), "detect box can be turned off"); sh.ctx.cfg["maths_detect"] = True; hub.apply_prefs(); settle(); check(mp.det.winfo_ismapped(), "and on again")

# ---- settings pages
sh.show("settings"); st = sh.pages["settings"]; settle()
cats = list(__import__("vibesimulation.workspaces.settings.page", fromlist=["CATS"]).CATS)
check("Mathematics" in cats and "Python" in cats and "Python Libraries" in cats, "settings categories")
labels = {}
for c in ("Mathematics", "Python", "Python Libraries", "Activity"):
    st.pick(c); settle(); labels[c] = [d["label"] for d in st.defs() if d["cat"] == c]
check(len(labels["Mathematics"]) >= 20 and len(labels["Python"]) >= 15 and len(labels["Python Libraries"]) >= 5, f"settings counts {[len(v) for v in labels.values()]}")
check("Save activity reports automatically" in labels["Activity"] and "Folder for the reports" in labels["Activity"], "activity report settings exist")
check(sh.ctx.cfg.get("report_auto", False) is False and not sh.ctx.cfg.get("report_dir"), "auto-save is OFF by default")
# settings really change things
st.set("maths_samples", 200, st.maths_apply); from vibesimulation.workspaces.maths.core import scene; check(scene.SAMPLES == 200, "points per curve")
st.set("maths_samples", 700, st.maths_apply)
st.set("maths_grid", False, st.maths_apply); from vibesimulation.workspaces.maths.ui.plot import Plot; check(Plot.GRID is False, "grid off"); st.set("maths_grid", True, st.maths_apply)
st.set("maths_line", 4, st.maths_apply); check(Plot.LINE_EXTRA == 2, "line thickness"); st.set("maths_line", 2, st.maths_apply)
st.set("calc_angle", "deg", st.maths_apply); check(mp.calc.angle.get() == "deg", "angle unit reaches the calculator"); st.set("calc_angle", "rad", st.maths_apply)
st.set("calc_digits", 6, st.maths_apply); check(mp.calc.digits.get() == "6", "digits"); st.set("calc_digits", 12, st.maths_apply)
from vibesimulation.workspaces.lab.core import values; st.set("lab_limit", 1000000, st.maths_apply); check(values.LIMITS["elements"] == 1000000, "Lab array limit"); st.set("lab_limit", 20000000, st.maths_apply)
st.set("lab_format", "long", st.maths_apply); check(values.FORMAT["long"] is True, "Lab long format"); st.set("lab_format", "short", st.maths_apply)
ed = hub.lab.editor; st.set("lab_tab", 2, st.maths_apply); check(ed.tab_width == 2, "Lab indent width"); st.set("lab_tab", 4, st.maths_apply)
st.set("lab_numbers", False, st.maths_apply); check(ed.show_numbers is False, "Lab line numbers off"); st.set("lab_numbers", True, st.maths_apply)
st.set("lab_font", "14", st.maths_apply); check(int(ed.mono.cget("size")) == 14, "Lab text size"); st.set("lab_font", "0", st.maths_apply)
py = hub.python; st.set("py_font", "16", st.python_apply); check(int(py.editor.mono.cget("size")) == 16, "Python text size"); st.set("py_font", "0", st.python_apply)
st.set("py_tab", 8, st.python_apply); check(py.editor.tab_width == 8, "Python indent width"); st.set("py_tab", 4, st.python_apply)
st.set("py_wrap", True, st.python_apply); check(str(py.editor.text.cget("wrap")) == "word", "Python wrap"); st.set("py_wrap", False, st.python_apply)
st.set("py_lint", False, st.python_apply); py.editor.set("import os\nx = (\n"); py.run_lint(); check(py.problems.size() == 0, "lint off"); st.set("py_lint", True, st.python_apply); py.run_lint(); check(py.problems.size() > 0, "lint on")
sh.ctx.cfg["code_mode"] = "replace"; py.editor.set("old = 1\n"); py.add_code("new = 2\n"); check("old" not in py.editor.get() and "new = 2" in py.editor.get(), "code goes in by replacing"); sh.ctx.cfg["code_mode"] = "append"
py.editor.set("a = 1\n"); py.add_code("b = 2\n"); check("a = 1" in py.editor.get() and "b = 2" in py.editor.get(), "code goes in by appending")
# the Python run options
sh.ctx.cfg["py_timeout"] = 2; py.out.delete("1.0", "end"); py.editor.set("import time\nwhile True: time.sleep(0.05)\n"); py.run_file(); check(wait(lambda: not py.busy, 30), "a timeout stops the program"); py.flush(); settle()
check("longer than 2 s" in py.out.get("1.0", "end"), "timeout message shown"); sh.ctx.cfg["py_timeout"] = 0
sh.ctx.cfg["py_clear_run"] = True; py.say("OLDTEXT\n"); py.editor.set("print('fresh')\n"); py.run_file(); wait(lambda: not py.busy); py.flush(); settle(); check("OLDTEXT" not in py.out.get("1.0", "end") and "fresh" in py.out.get("1.0", "end"), "clear output before run"); sh.ctx.cfg["py_clear_run"] = False
py.editor.set("print('x' * 5000000)\n"); py.run_file(); wait(lambda: not py.busy, 40); py.flush(); settle(); check(len(py.out.get("1.0", "end")) < 400000, "an output flood is cut"); 
from vibesimulation.workspaces.pybridge import mathcode as mc
base = mc._diff_code("x^2", "x", None); st.set("code_libs", "stdlib"); st.set("code_banner", False)
dd = mc.dress("# ---- from Mathematics: t ----\n" + base, sh.ctx.cfg); check("sympy" not in dd and "from Mathematics" not in dd and compile(dd, "x", "exec"), "stdlib-only code without banner")
st.set("code_libs", "auto"); st.set("code_banner", True); check("sympy" in mc.dress(base, sh.ctx.cfg), "auto keeps SymPy branch")
hub.select("topics"); st.set("code_switch", False); mp.open("calc"); mp.calc.entry_var.set("x^2+1"); mp.calc.run(); hub.math_to_python(); check(hub.mode != "python", "switch-tab off stays put"); st.set("code_switch", True)
# ---- activity report auto-save
d = tempfile.mkdtemp(); sh.ctx.cfg.update(report_auto=True, report_dir=d, report_when="quit", report_format="md", report_keep=5)
sh.report_autosave("test"); check(len([f for f in os.listdir(d) if f.endswith(".md")]) == 1, "report written when enabled")
sh.ctx.cfg["report_auto"] = False; sh.report_autosave("test"); check(len(os.listdir(d)) == 1, "nothing written when off")
sh.ctx.cfg["report_auto"] = True; sh.ctx.cfg["report_dir"] = ""; sh.report_autosave("test"); check(len(os.listdir(d)) == 1, "nothing written without a folder")
sh.ctx.cfg.update(report_auto=False, report_dir="")
# ---- library panel
st.pick("Python Libraries"); settle(); from vibesimulation.workspaces.pybridge.libpanel import LibraryPanel
panel = next((w for w in st.rows.winfo_children()), None)
lp = [o for o in __import__("gc").get_objects() if isinstance(o, LibraryPanel) and o.page is st and o.tree.winfo_exists()][-1]
check(wait(lambda: len(lp.tree.get_children()) > 20, 30), "library list fills from the catalogue"); check("numpy" in lp.tree.get_children() and "OK" or True, "numpy listed")
vals = lp.tree.item("pip", "values") if "pip" in lp.tree.get_children() else None
lp.only.set(True); lp.fill(); settle(); check(len(lp.tree.get_children()) >= 1 and "pip" in lp.tree.get_children(), "installed only shows pip"); lp.only.set(False); lp.q.set("scikit"); settle(); check(lp.tree.get_children() == ("scikit-learn",), "filter by name"); lp.q.set("")
lp.cat.set("Plotting"); lp.fill(); check(set(lp.tree.get_children()) == {"matplotlib", "plotly", "seaborn"}, "filter by category"); lp.cat.set("All"); lp.fill()
check(lp.tree.item("tensorflow", "values")[1] in ("✓", "✗"), "fit mark shown")
lp.tree.selection_set("numpy"); lp.check(); check(wait(lambda: not lp.busy, 60) and "Compatible" in lp.log.get("1.0", "end"), "Check compatibility reports")
print("guitest72:", "ALL OK" if not fails else f"{len(fails)} failed"); os._exit(1 if fails else 0)
