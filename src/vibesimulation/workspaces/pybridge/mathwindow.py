"""'Math from code': a small window listing the formulas, equations and matrices found in Python code, each with buttons to open it in Mathematics."""
import tkinter as tk
from tkinter import ttk

from vibesimulation.ui.controls.widgets import Btn

ACTIONS = (("Plot", "plot", "Draw the function in the Function plotter"), ("Derivative", "deriv", "Derivative and tangent"), ("Area", "area", "Area under the curve"), ("Solve = 0", "solve", "Find where it equals zero"),
           ("Calculator", "calc", "Put the formula in the Calculator"), ("Send to Lab", "lab", "Create it in the Lab, e.g. f = @(x) x.^2 + 1"))


class MathFromCode(tk.Toplevel):
    def __init__(self, ctx, hub, items, part):
        super().__init__(hub); self.ctx, self.hub, self.items = ctx, hub, items; self.title("Math from code"); self.transient(hub.winfo_toplevel()); P = ctx.P; self.configure(bg=P["bg"]); self.geometry("640x400"); hub.update_idletasks(); self.geometry(f"640x400+{hub.winfo_rootx() + 120}+{hub.winfo_rooty() + 90}")
        tk.Label(self, text=f"Formulas, equations and matrices found in the {part}", font=ctx.f_body, bg=P["bg"], fg=P["text"], anchor="w").pack(fill="x", padx=12, pady=(10, 4))
        self.tree = ttk.Treeview(self, columns=("kind", "line"), show="tree headings", selectmode="browse", style="Lab.Treeview", height=10)
        for c, t, w in (("#0", "Maths", 400), ("kind", "Kind", 90), ("line", "Line", 50)): self.tree.heading(c, text=t); self.tree.column(c, width=w, stretch=(c == "#0"))
        self.tree.pack(fill="both", expand=True, padx=12)
        for i, d in enumerate(items): self.tree.insert("", "end", iid=str(i), text=d["label"], values=(d["kind"], d["line"]))
        if not items: tk.Label(self, text="Nothing found. Write a function that returns a formula (def f(x): return x**2 - 1), a lambda, y = x**2 + 3, an equation (assert x**2 == 2) or a matrix.", font=ctx.f_small, bg=P["bg"], fg=P["muted"], wraplength=600, justify="left").pack(fill="x", padx=12, pady=6)
        row = tk.Frame(self, bg=P["bg"]); row.pack(fill="x", padx=12, pady=10); self.row = row; self.btns = {}
        for text, act, tip in ACTIONS:
            b = Btn(ctx, row, text, lambda a=act: self.go(a), "primary" if act == "plot" else "secondary", pady=4, padx=10); b.pack(side="left", padx=(0, 5)); b.tip(tip); self.btns[act] = b
        Btn(ctx, row, "Close", self.destroy, "ghost", pady=4, padx=10).pack(side="right")
        self.tree.bind("<Double-Button-1>", lambda e: self.go("plot")); self.tree.bind("<<TreeviewSelect>>", lambda e: self.sync())
        if items: self.tree.selection_set("0")
        self.sync()

    def chosen(self):
        s = self.tree.selection(); return self.items[int(s[0])] if s else None

    def sync(self):
        it = self.chosen()
        for act, b in self.btns.items():
            ok = it is not None and (act in ("lab", "calc") or (it["kind"] in ("function", "expression") and act != "x") or (it["kind"] in ("equation", "matrix") and act == "plot"))
            if it is not None and it["kind"] in ("equation", "matrix") and act in ("plot", "deriv", "area"): ok = act == "plot"
            if it is not None and it["kind"] == "value" and act in ("plot", "deriv", "area", "solve"): ok = False
            b.kind = "primary" if ok and act == "plot" else "secondary" if ok else "ghost"; b.paint()

    def go(self, act):
        it = self.chosen()
        if it is None: return
        if it["kind"] in ("equation", "matrix") and act in ("deriv", "area", "solve"): return
        if it["kind"] == "value" and act in ("plot", "deriv", "area", "solve"): act = "calc"
        if it["kind"] == "equation" and act == "plot": act = "solve"
        self.hub.open_item(it, act); self.destroy()
