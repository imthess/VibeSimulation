"""The Calculator: one expression box with a live preview, a keypad, a history you can click, variables (a := 5), and a plot for formulas in x.
Understands units (5 km to mi), percent (200 + 10%), bases (255 to hex), exact fractions, equations (x^2 = 4), diff / integrate / sum / limit / solve."""
import re
import tkinter as tk
from tkinter import ttk

from vibesimulation.ui.controls.widgets import Btn
from vibesimulation.workspaces.maths.core.detect import detect
from vibesimulation.workspaces.maths.core import calc
from vibesimulation.workspaces.maths.core.expr import ExprError, Formula
from vibesimulation.workspaces.maths.core.scene import Result, Scene, curve, fit_view
from vibesimulation.workspaces.maths.ui.plot import Plot

KEYS = (("7", "8", "9", "÷", "(", ")", "C"), ("4", "5", "6", "×", "^", "!", "⌫"), ("1", "2", "3", "−", "√", "%", "ans"), ("0", ".", "π", "+", "e", "i", "="),
        ("sin", "cos", "tan", "ln", "log", "abs", "x"), ("asin", "acos", "atan", "exp", "mod", " to ", " of "))
INSERT = {"÷": "/", "×": "*", "−": "-", "√": "sqrt(", "sin": "sin(", "cos": "cos(", "tan": "tan(", "asin": "asin(", "acos": "acos(", "atan": "atan(", "ln": "ln(", "log": "log10(", "abs": "abs(", "exp": "exp(", "mod": " mod "}
HELP = ("Try:\n"
        "  1/3 + 1/6      0.1 + 0.2      2^100      5!      sqrt(2)      e^(i*pi)\n"
        "  200 + 10%      15% of 80      5 km to mi      72 °F to °C      5 km/h to m/s\n"
        "  255 to hex      0xFF + 0b101      1/3 to fraction      12 to roman      1234567 to sci\n"
        "  2x + 1 = 7      solve(x^2 - 4 = 0)      solve(x + y = 3, x - y = 1)\n"
        "  diff(x^3, x)      integrate(x^2, x, 0, 3)      sum(k^2, k, 1, 10)      limit(sin(x)/x, x, 0)\n"
        "  factor(360)      isprime(97)      gcd(12, 18)      mean(1, 2, 3, 4)      binomial(10, 3)\n"
        "Variables: a := 5, then use a.  ans = last result.  Double-click a history line to reuse it.")


class CalcView(tk.Frame):
    def __init__(self, ctx, master, page):
        super().__init__(master, bd=0); self.ctx, self.page = ctx, page
        self.vars, self.history, self.last, self._job, self.plot_text = {}, [], None, None, None
        self.angle = tk.StringVar(value=ctx.cfg.get("calc_angle", "rad")); self.digits = tk.StringVar(value=str(ctx.cfg.get("calc_digits", 12)))
        row = tk.Frame(self, bd=0); row.pack(fill="x", pady=(0, 4)); self.row = row
        self.entry_var = tk.StringVar(); big = ctx.f_title
        self.entry = tk.Entry(row, textvariable=self.entry_var, font=big, bd=0, highlightthickness=1, relief="flat"); self.entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.entry.bind("<Return>", lambda e: self.run()); self.entry.bind("<KP_Enter>", lambda e: self.run()); self.entry.bind("<Up>", lambda e: self.recall(-1)); self.entry.bind("<Down>", lambda e: self.recall(1))
        self.entry_var.trace_add("write", lambda *a: self.preview_soon())
        Btn(ctx, row, "Calculate", self.run, "primary", pady=6, padx=14).pack(side="left", padx=(8, 0))
        self.out = tk.Label(self, text="", font=big, anchor="w", justify="left"); self.out.pack(fill="x", pady=(2, 0))
        self.alt = tk.Label(self, text="", font=ctx.f_small, anchor="w", justify="left"); self.alt.pack(fill="x")
        opt = tk.Frame(self, bd=0); opt.pack(fill="x", pady=(4, 4)); self.opt = opt
        for text, var, vals, w in (("angles", self.angle, ("rad", "deg", "grad"), 6), ("digits", self.digits, ("6", "9", "12", "15", "20"), 4)):
            tk.Label(opt, text=text, font=ctx.f_small).pack(side="left", padx=(0, 4)); c = ttk.Combobox(opt, textvariable=var, values=vals, state="readonly", width=w); c.pack(side="left", padx=(0, 14)); c.bind("<<ComboboxSelected>>", lambda e: self.options_changed())
        self.plot_btn = Btn(ctx, opt, "Plot", self.show_plot, "secondary", pady=3, padx=12); self.plot_btn.pack(side="left", padx=(0, 6)); self.plot_btn.tip("Draw the expression as a graph of x")
        Btn(ctx, opt, "Clear history", self.clear, "ghost", pady=3, padx=12).pack(side="left", padx=(0, 6))
        Btn(ctx, opt, "Examples", self.show_help, "ghost", pady=3, padx=12).pack(side="left")
        mid = tk.Frame(self, bd=0); mid.pack(fill="both", expand=True); self.mid = mid
        pad = tk.Frame(mid, bd=0); pad.pack(side="left", anchor="n", padx=(0, 10)); self.pad = pad
        for r, keys in enumerate(KEYS):
            for c, k in enumerate(keys):
                kind = "primary" if k == "=" else "ghost" if k in ("C", "⌫") else "secondary"
                b = Btn(ctx, pad, k.strip() if k.strip() else k, lambda k=k: self.press(k), kind, pady=4, padx=8); b.grid(row=r, column=c, padx=2, pady=2, sticky="ew")
        self.right = tk.Frame(mid, bd=0); self.right.pack(side="left", fill="both", expand=True)
        self.hist = tk.Text(self.right, wrap="word", bd=0, highlightthickness=0, padx=10, pady=6, font=ctx.f_body, cursor="arrow", height=8); self.hist.pack(fill="both", expand=True)
        self.hist.bind("<Key>", lambda e: None if (e.state & 4 and e.keysym.lower() in "ca") else "break"); self.hist.bind("<Double-Button-1>", self.reuse)
        self.plot = Plot(ctx, self.right)
        ctx.themed.append(self._paint); self._paint(); self.show_help(first=True)
        for h in (ctx.cfg.get("calc_history", [])[-min(80, self.keep()):] if self.keep() else []): self.history.append(tuple(h)); self.log(*h)

    def _paint(self):
        P = self.ctx.P
        for w in (self, self.row, self.opt, self.mid, self.pad, self.right): w.configure(bg=P["card"])
        self.entry.configure(bg=P["field"], fg=P["text"], insertbackground=P["text"], highlightbackground=P["border"], highlightcolor=P["accent"])
        self.out.configure(bg=P["card"], fg=P["text"]); self.alt.configure(bg=P["card"], fg=P["muted"])
        for w in self.opt.winfo_children():
            if isinstance(w, tk.Label): w.configure(bg=P["card"], fg=P["muted"])
        self.hist.configure(bg=P["field"], fg=P["text"], selectbackground=P["sel"], selectforeground=P["text"])
        self.hist.tag_configure("expr", foreground=P["muted"]); self.hist.tag_configure("res", foreground=P["text"], font=self.ctx.f_title); self.hist.tag_configure("err", foreground="#d64545"); self.hist.tag_configure("dim", foreground=P["muted"])

    # ---- input
    def focus_first(self): self.entry.focus_set()

    def press(self, k):
        if k == "=": self.run(); return
        if k == "C": self.entry_var.set(""); self.entry.focus_set(); return
        if k == "⌫": t = self.entry.get(); i = self.entry.index("insert"); self.entry.delete(max(0, i - 1), i) if i else None; return
        self.entry.insert("insert", INSERT.get(k, k)); self.entry.focus_set()

    def recall(self, d):
        if not self.history: return "break"
        ex = [h[0] for h in self.history]; cur = getattr(self, "_ri", len(ex)); cur = max(0, min(len(ex), cur + d)); self._ri = cur
        self.entry_var.set(ex[cur] if cur < len(ex) else ""); self.entry.icursor("end"); return "break"

    def options_changed(self):
        self.ctx.cfg["calc_angle"], self.ctx.cfg["calc_digits"] = self.angle.get(), int(self.digits.get()); self.ctx.save_cfg(); self.preview_soon(now=True)

    # ---- calculating
    def keep(self):
        try: return max(0, int(self.ctx.cfg.get("calc_history_len", 100)))
        except (TypeError, ValueError): return 100

    def evaluate(self, text):
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*:=\s*(.+)$", text)
        name = None
        if m: name, text = m.group(1), m.group(2)
        a = calc.calculate(text, self.angle.get(), int(self.digits.get()), self.vars)
        if name and not a.error and isinstance(a.value, (calc.F, float, complex, calc.Quantity)): self.vars[name] = a.value; a.text = f"{name} = {a.text}"
        return a

    def preview_soon(self, now=False):
        if self._job: self.after_cancel(self._job); self._job = None
        if now: self.preview(); return
        self._job = self.after(250, self.preview)

    def preview(self):
        self._job = None; t = self.entry_var.get().strip()
        if not t: self.out.configure(text=""); self.alt.configure(text=""); return
        a = self.evaluate(t); self.plot_text = getattr(a, "plot", None)
        if a.error:
            self.out.configure(text="", fg=self.ctx.P["text"]); self.alt.configure(text=(("" if a.error.startswith(("the expression ends", "unexpected", "a closing")) else a.error) + self.hint(t)).strip(), fg=self.ctx.P["muted"]); return
        self.out.configure(text="= " + a.text); self.alt.configure(text="    ".join(f"{k}: {v}" for k, v in a.alt) + (f"    ({a.note})" if a.note else "") + self.hint(t))

    def hint(self, t):
        """"  ·  Looks like: Calculus › …" under the answer, when what was typed is not plain arithmetic (Settings > Mathematics > Hint while typing)."""
        if not self.ctx.cfg.get("maths_detect_live", True) or not self.ctx.cfg.get("maths_detect", True): return ""
        g = detect(t, 1)
        return f"    ·  Looks like: {g[0].label()}" if g and g[0].target not in ("topic:calc",) else ""

    def run(self):
        t = self.entry_var.get().strip()
        if not t: return
        a = self.evaluate(t); self._ri = len(self.history) + 1
        if a.error:
            self.log(t, None, a.error); self.out.configure(text=""); self.alt.configure(text=a.error); return
        if not self.history or self.history[-1][:2] != (t, a.text): self.history.append((t, a.text, None))
        self.vars["ans"] = a.value if isinstance(a.value, (calc.F, float, complex, calc.Quantity)) else self.vars.get("ans", 0)
        self.log(t, a.text, None); self.out.configure(text="= " + a.text); self.last = a.text
        self.ctx.cfg["calc_history"] = [list(h) for h in self.history[-self.keep():]] if self.keep() else []; self.ctx.save_cfg()
        self.entry.selection_range(0, "end")

    def log(self, expr, res, err):
        self.hist.configure(state="normal"); self.hist.insert("end", expr + "\n", "expr")
        if err: self.hist.insert("end", "   " + err + "\n", "err")
        else: self.hist.insert("end", "   = " + res + "\n", "res")
        self.hist.configure(state="normal"); self.hist.see("end")

    def reuse(self, e):
        line = int(self.hist.index(f"@{e.x},{e.y}").split(".")[0]); text = self.hist.get(f"{line}.0", f"{line}.end").strip()
        if text.startswith("="): text = self.hist.get(f"{line - 1}.0", f"{line - 1}.end").strip() or text
        self.entry_var.set(text); self.entry.focus_set(); self.entry.icursor("end")

    def clear(self):
        self.history.clear(); self.hist.configure(state="normal"); self.hist.delete("1.0", "end"); self.ctx.cfg["calc_history"] = []; self.ctx.save_cfg(); self.show_help(first=True)

    def show_help(self, first=False):
        self.hist.configure(state="normal")
        if not first: self.hist.insert("end", HELP + "\n\n", "dim")
        else: self.hist.insert("1.0", HELP + "\n\n", "dim")
        self.hist.configure(state="normal"); self.hist.see("end")

    # ---- plot
    def show_plot(self):
        if self.plot.winfo_manager(): self.hide_plot(); return
        t = self.entry_var.get().strip().split(":=")[-1].strip()
        if not t: self.page.ctx.toast("Type a formula in x first, e.g. sin(x)/x"); return
        try: f = Formula(t, ("x",), **{k: float(v.v if hasattr(v, "v") else v) for k, v in self.vars.items() if isinstance(v, (calc.F, float, int)) or hasattr(v, "v") and not isinstance(v.v, complex) and k != "ans"})
        except ExprError as e: self.page.ctx.toast(str(e), "error"); return
        ys = [y for _, y in curve(f, -10, 10, 300)]
        def build(view): return Scene().line(curve(f, view[0], view[1]), "c1", 3)
        self.hist.pack_forget(); self.plot.pack(fill="both", expand=True)
        self.plot.show(Result(build, (-10, 10, *fit_view(ys, lo=-1e4, hi=1e4)), "", [(f"y = {f.text}", "c1")]), fresh=True)
        self.plot_open = True

    def hide_plot(self):
        self.plot.pack_forget(); self.hist.pack(fill="both", expand=True)
