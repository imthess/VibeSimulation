"""The Mathematics tab: one place for everything mathematical, with two sides switched along the top.
  Mathematics - the topic list (calculator, equations, graphs, 3-D, statistics ...) and, as one more entry of that list, the Lab (a MATLAB-style workspace).
  Python      - editor and engine, linked both ways with the Lab.
"Python code ▸" turns the current problem into Python code in the Python editor; "◂ Math from code" finds the formulas, equations and matrices in the Python code and opens them in Mathematics.
The Python side and the conversion live in their own package (workspaces/pybridge); this page only hosts them."""
import tkinter as tk

from vibesimulation.ui.controls.widgets import Btn
from vibesimulation.workspaces.lab.ui.lab_page import LabPage
from vibesimulation.workspaces.maths.ui.maths_page import MathsPage
from vibesimulation.workspaces.pybridge import mathcode
from vibesimulation.workspaces.pybridge.mathwindow import MathFromCode
from vibesimulation.workspaces.pybridge.python_page import PythonPage

SIDES = (("maths", "Mathematics", "Topics, calculator, equations, graphs and the MATLAB-style Lab (Ctrl+7)"), ("python", "Python", "Python editor and engine, linked to the Lab (Ctrl+8)"))


class MathsHub(tk.Frame):
    def __init__(self, ctx, master, shell):
        super().__init__(master, bd=0); self.ctx, self.shell = ctx, shell
        self.bar = tk.Frame(self, bd=0); self.bar.pack(side="top", fill="x", padx=12, pady=(6, 0)); self.btns = {}
        self.body = tk.Frame(self, bd=0); self.body.pack(fill="both", expand=True)
        self.topics = MathsPage(ctx, self.body, shell); self.topics.hub = self; self.lab = LabPage(ctx, self.body, self); self.python = PythonPage(ctx, self.body, self)
        self.pages = {"topics": self.topics, "lab": self.lab, "python": self.python}; self.side = None; self.mode = "topics"; self.shown = None
        for key, label, tip in SIDES:
            b = Btn(ctx, self.bar, label, lambda k=key: self.select(k), "ghost", pady=5, padx=14); b.pack(side="left", padx=(0, 6)); b.tip(tip); self.btns[key] = b
        self.to_py = Btn(ctx, self.bar, "Python code ▸", self.math_to_python, "secondary", pady=5, padx=12); self.to_py.tip("Write the Python code for the problem on screen into the Python editor")
        self.from_py = Btn(ctx, self.bar, "◂ Math from code", self.math_from_python, "secondary", pady=5, padx=12); self.from_py.tip("Find formulas, equations and matrices in the Python code and open them in Mathematics")
        self.back = Btn(ctx, self.bar, "◂ Topics", self.show_topics, "ghost", pady=5, padx=12); self.back.tip("Back to the list of topics and the calculator")
        ctx.themed.append(self._paint); self._paint()
        self.apply_prefs(); start = ctx.cfg.get("maths_start", "calc"); last = ctx.cfg.get("maths_last")
        if start == "last" and last and last != "lab":
            try: self.topics.open(last)
            except KeyError: pass
        side = ctx.cfg.get("maths_side", "maths"); self.select({"topics": "maths", "lab": "lab"}.get(side, side) if side in ("maths", "python", "topics", "lab") else "maths")

    def _paint(self):
        P = self.ctx.P
        for w in (self, self.bar, self.body): w.configure(bg=P["bg"])

    # ---- which page is showing
    def select(self, key):
        """'maths' (the side), 'python', or the older names 'topics' / 'lab' (Mathematics showing the topic list or the Lab)."""
        if key == "lab": self.mode = "lab"; key = "maths"
        elif key == "topics": self.mode = "topics"; key = "maths"
        if key not in ("maths", "python"): return
        self.side = key; self.ctx.cfg["maths_side"] = key; self.ctx.cfg["maths_view"] = self.mode; self._refresh()

    def open_recipe(self, key):
        """Put a Lab starter script (machine-learning maths without its own picture topic) into the Lab editor and show the Lab."""
        from vibesimulation.workspaces.lab.recipes import RECIPES
        title, src = RECIPES[key]; ed = self.lab.editor; cur = ed.get().strip()
        if not cur: ed.set(src)
        else: ed.set(ed.get().rstrip("\n") + f"\n\n%% {title}\n" + src)
        self.show_lab(); n = ed.get().count("\n") - src.count("\n"); ed.goto(max(1, n)); self.ctx.toast(f"“{title}” is in the Lab editor: press Run")

    def show_lab(self): self.mode = "lab"; self.select("maths")
    def show_topics(self): self.mode = "topics"; self.select("maths")

    def _refresh(self):
        page = self.python if self.side == "python" else self.lab if self.mode == "lab" else self.topics
        if self.shown is not page:
            if self.shown is not None: self.shown.pack_forget()
            page.pack(fill="both", expand=True); self.shown = page
        for w in (self.to_py, self.from_py, self.back): w.pack_forget()
        if self.side == "python": self.from_py.pack(side="right")
        else:
            self.to_py.pack(side="right")
            if self.mode == "lab": self.back.pack(side="right", padx=(0, 6))
        for k, b in self.btns.items():
            b.kind = "primary" if k == self.side else "ghost"; b.paint()
        self.after_idle(self.focus_first)

    def apply_prefs(self):
        """Read Settings > Mathematics and Settings > Python and apply them to everything on this tab."""
        from vibesimulation.workspaces.lab.core import values
        from vibesimulation.workspaces.maths.core import scene
        from vibesimulation.workspaces.maths.ui.plot import Plot
        c = self.ctx.cfg
        def num(key, default, lo, hi):
            try: return max(lo, min(hi, int(c.get(key, default))))
            except (TypeError, ValueError): return default
        scene.SAMPLES = num("maths_samples", 700, 50, 5000); Plot.GRID = bool(c.get("maths_grid", True)); Plot.LINE_EXTRA = num("maths_line", 2, 1, 4) - 2
        values.FORMAT["long"] = c.get("lab_format", "short") == "long"; values.LIMITS["elements"] = num("lab_limit", 20_000_000, 100_000, 200_000_000)
        cv = self.topics.calc
        if cv.angle.get() != c.get("calc_angle", "rad"): cv.angle.set(c.get("calc_angle", "rad"))
        if cv.digits.get() != str(c.get("calc_digits", 12)): cv.digits.set(str(c.get("calc_digits", 12)))
        cv.options_changed(); self.topics.detect_enabled(bool(c.get("maths_detect", True)))
        t = self.topics.topic
        if t is not None and not t.view: self.topics.run(fresh=False)
        for pl in (self.topics.plot, cv.plot):
            try: pl.draw()
            except tk.TclError: pass
        self.lab.apply_prefs(); self.python.apply_prefs()

    def focus_first(self):
        try: self.shown.focus_first()
        except (AttributeError, tk.TclError): pass

    # ---- Mathematics -> Python
    def current_code(self):
        """(title, Python code) for whatever problem is on screen in Mathematics."""
        if self.mode == "lab":
            ed = self.lab.editor.text
            try: src = ed.get("sel.first", "sel.last")
            except tk.TclError: src = self.lab.editor.get()
            if not src.strip(): src = self.lab.cmd_var.get()
            return "Lab", mathcode.lab_to_python(src)
        t = self.topics.topic
        if t is None: return "", ""
        v = self.topics.values()
        if t.view == "calc":
            text = v["text"].strip() or (self.topics.calc.history[-1][0] if self.topics.calc.history else "")
            return "Calculator", mathcode.code_for_calc(text, v["answer"])
        return t.title, mathcode.code_for_topic(t.key, t.title, v)

    def math_to_python(self):
        title, code = self.current_code()
        if not code.strip(): self.ctx.toast("Nothing to convert yet"); return
        code = mathcode.dress(code, self.ctx.cfg); self.python.add_code(code)
        if self.ctx.cfg.get("code_switch", True): self.select("python")
        self.ctx.toast(f"Python code for “{title}” added to the editor")

    # ---- Python -> Mathematics
    def math_from_python(self):
        ed = self.python.editor
        try: src = ed.text.get("sel.first", "sel.last"); part = "selection"
        except tk.TclError: src = ed.get(); part = "whole file"
        MathFromCode(self.ctx, self, mathcode.extract_math(src), part)

    def open_item(self, item, action):
        """Open one piece of maths found in Python code: action is plot / deriv / area / solve / calc / lab."""
        name, kind = item.get("name", ""), item["kind"]; var = mathcode.variable_of(item)
        if action == "lab": self.show_lab(); self.lab.cmd_var.set(mathcode.to_lab(item)); self.lab.run_command(); return
        self.show_topics()
        if kind == "matrix":
            rows = item["rows"]
            if len(rows) == 2 and len(rows[0]) == 2: self.topics.open("matrix"); self.topics.vars["m"].set("; ".join(" ".join(str(x) for x in r) for r in rows)); self.topics.run(fresh=True)
            elif len(rows) >= 2 and len(rows[0]) == len(rows) + 1: self.topics.open("linear"); self.topics.vars["m"].set(item["formula"]); self.topics.run(fresh=True)
            else: self.topics.open("calc"); self.topics.calc.entry_var.set("[" + ", ".join("[" + ", ".join(str(x) for x in r) + "]" for r in rows) + "]"); self.topics.calc.run()
            return
        if kind == "equation": self.topics.open_formula("solve", item["formula"]); return
        if kind == "value" or action == "calc":
            f = item["formula"]; self.topics.open_formula("calc", f if kind != "value" or not name else f); return
        self.topics.open_formula(action, item["formula"], var)
