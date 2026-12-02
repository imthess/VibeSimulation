"""The Mathematics page (the ∑ icon): pick a topic on the left, change its numbers, and watch the graph and the working-out update.

Layout:  title bar  /  [ topic list | one card: blurb, inputs, example + slider + play, the graph, the worked answer ].
Typing waits a moment and then redraws by itself; a wrong entry shows a plain message under the graph and keeps the last good picture."""
import time
import re
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from vibesimulation.common import activity
from vibesimulation.ui.controls.widgets import Btn, Card, Slider as SliderWidget
from vibesimulation.workspaces.maths.core.expr import ExprError
from vibesimulation.workspaces.maths.core.detect import detect
from vibesimulation.workspaces.maths.topics import BY_KEY
from vibesimulation.workspaces.maths.topics.outline import OUTLINE, parse
from vibesimulation.workspaces.maths.topics.base import Values
from vibesimulation.workspaces.maths.ui.calc_view import CalcView
from vibesimulation.workspaces.maths.ui.plot import Plot
from vibesimulation.workspaces.maths.ui.surface3d import Surface3D

DELAY = 320          # ms of quiet after typing before the picture is redrawn
PLAY_MS = 70


class MathsPage(tk.Frame):
    def __init__(self, ctx, master, shell):
        super().__init__(master, bd=0); self.ctx, self.shell = ctx, shell
        self.topic, self.vars, self.widgets, self._job, self._play, self._busy, self.result = None, {}, {}, None, None, False, None; self.hub = None
        self.top = tk.Frame(self, bd=0); self.top.pack(side="top", fill="x", padx=6, pady=(5, 3))
        self.title = tk.Label(self.top, text="Mathematics", font=ctx.f_title, anchor="w"); self.title.pack(side="left", padx=(20, 18), pady=7)
        self.chip = tk.Label(self.top, text="", font=ctx.f_body, anchor="w"); self.chip.pack(side="left", fill="x", expand=True)
        self.holder = tk.Frame(self, bd=0); self.holder.pack(fill="both", expand=True, pady=(0, 5))
        self.left = Card(ctx, self.holder, 0, "Topics"); self.left.pack(side="left", fill="y", padx=(0, 6))
        self.card = Card(ctx, self.holder, 0, "Pick a topic"); self.card.pack(side="left", fill="both", expand=True)
        # topic list (group headings are rows that cannot be chosen)
        # the detect box: describe or paste a problem and the tab names its kind and opens the matching topic
        self.det = tk.Frame(self.left.body, bd=0); self.det.pack(fill="x", pady=(0, 6))
        self.dq = tk.StringVar(); self.dentry = ttk.Entry(self.det, textvariable=self.dq, style="Modern.TEntry"); self.dentry.pack(fill="x", ipady=3)
        self.dph = tk.Label(self.dentry, text="⌕  Describe or paste a problem", font=ctx.f_small, cursor="xterm"); self.dph.place(x=8, rely=0.5, anchor="w"); self.dph.bind("<Button-1>", lambda e: self.dentry.focus_set())
        self.dq.trace_add("write", lambda *a: self.dph.place_forget() if self.dq.get() else self.dph.place(x=8, rely=0.5, anchor="w")); self.dentry.bind("<Return>", lambda e: self.detect_run()); self.dentry.bind("<Escape>", lambda e: self.dq.set(""))
        self.dmsg = tk.Label(self.det, text="Kind of maths is detected from what you type (Enter).", font=ctx.f_small, anchor="w", justify="left", wraplength=230); self.dmsg.pack(fill="x", pady=(4, 0))
        self.drow = tk.Frame(self.det, bd=0); self.drow.pack(fill="x", pady=(2, 0)); self.guesses = []; self.gi = 0
        lbw = tk.Frame(self.left.body, bd=0); lbw.pack(fill="both", expand=True); self.lbw = lbw
        self.tree = ttk.Treeview(lbw, show="tree", selectmode="browse", style="Lab.Treeview", height=18); self.tree.column("#0", width=250, stretch=True)
        lsb = ttk.Scrollbar(lbw, command=self.tree.yview, style="Thin.Vertical.TScrollbar"); self.tree.configure(yscrollcommand=lsb.set); lsb.pack(side="right", fill="y"); self.tree.pack(side="left", fill="both", expand=True)
        self.leaf = {}; self.parent_of = {}; self._marked = None; self._fill_tree()
        self.tree.bind("<<TreeviewSelect>>", self._pick); self.tree.bind("<Double-Button-1>", lambda e: self._toggle())
        # tools in the card header
        for text, tip, fn in (("Copy results", "Copy the written answer", self.copy), ("Save picture", "Save the graph as an .svg picture (opens in any browser or editor)", self.save_svg), ("Reset view", "Back to the starting zoom (or double-click the graph)", lambda: self.view_w().reset()),
                              ("Zoom out", "Zoom out (or turn the mouse wheel)", lambda: self.view_w().zoom(1.4)), ("Zoom in", "Zoom in (or turn the mouse wheel)", lambda: self.view_w().zoom(1 / 1.4))):
            b = Btn(ctx, self.card.tools, text, fn, "secondary", pady=5, padx=12); b.pack(side="right", padx=(6, 0)); b.tip(tip)
        body = self.card.body
        self.blurb = tk.Label(body, text="", font=ctx.f_body, anchor="w", justify="left"); self.blurb.pack(fill="x", pady=(0, 8))
        self.form = tk.Frame(body, bd=0); self.form.pack(fill="x", pady=(0, 6))
        self.ctl = tk.Frame(body, bd=0); self.ctl.pack(fill="x", pady=(0, 6))
        self.paned = tk.PanedWindow(body, orient="vertical", sashwidth=6, bd=0, sashrelief="flat", opaqueresize=True); self.paned.pack(fill="both", expand=True)
        self.pic = tk.Frame(self.paned, bd=0); self.paned.add(self.pic, minsize=180, stretch="always")
        self.plot = Plot(ctx, self.pic); self.surf = Surface3D(ctx, self.pic); self.plot.pack(fill="both", expand=True); self.shown = self.plot          # the flat graph, or the turnable 3-D picture
        self.lower = tk.Frame(self.paned, bd=0); self.paned.add(self.lower, minsize=70, height=170, stretch="never")
        self.msg = tk.Label(self.lower, text="", font=ctx.f_body, anchor="w", justify="left"); self.msg.pack(fill="x")
        wrap = tk.Frame(self.lower, bd=0); wrap.pack(fill="both", expand=True); self.wrap = wrap
        mono = tkfont.nametofont("TkFixedFont").copy(); mono.configure(size=max(9, int(ctx.f_small.cget("size")) if hasattr(ctx.f_small, "cget") else 10)); self.mono = mono
        self.txt = tk.Text(wrap, wrap="word", bd=0, highlightthickness=0, padx=10, pady=6, font=mono, cursor="arrow", height=5)
        self.sb = ttk.Scrollbar(wrap, command=self.txt.yview, style="Thin.Vertical.TScrollbar"); self.txt.configure(yscrollcommand=self.sb.set); self.sb.pack(side="right", fill="y"); self.txt.pack(side="left", fill="both", expand=True)
        self.txt.bind("<Key>", lambda e: None if (e.state & 4 and e.keysym.lower() in "ca") or e.keysym in ("Up", "Down", "Prior", "Next", "Home", "End") else "break")
        self.calc = CalcView(ctx, body, self)           # the Calculator topic shows this instead of the graph
        body.bind("<Configure>", lambda e: self.blurb.configure(wraplength=max(300, e.width - 20)), add="+")
        ctx.themed.append(self._paint); self._paint(); self.open("calc")

    # ---- look
    def _paint(self):
        P = self.ctx.P
        for w in (self, self.top, self.holder, self.title, self.chip): w.configure(bg=P["bg"])
        self.lbw.configure(bg=P["card"])
        self.title.configure(fg=P["text"]); self.chip.configure(fg=P["muted"])
        for w in (self.blurb, self.form, self.ctl, self.lower, self.wrap, self.paned, self.pic, self.calc): w.configure(bg=P["card"])
        self.blurb.configure(fg=P["muted"]); self.msg.configure(bg=P["card"], fg="#d64545")
        self.paned.configure(bg=P["card"]); self.txt.configure(bg=P["field"], fg=P["text"], selectbackground=P["sel"], selectforeground=P["text"], insertbackground=P["text"])
        self.det.configure(bg=P["card"]); self.drow.configure(bg=P["card"]); self.dmsg.configure(bg=P["card"], fg=P["muted"]); self.dph.configure(bg=P["input"] if "input" in P else P["soft"], fg=P["muted"])
        for w in self.form.winfo_children() + self.ctl.winfo_children():
            if isinstance(w, tk.Label): w.configure(bg=P["card"], fg=P["muted"])

    # ---- choosing a topic and building its inputs
    def _fill_tree(self):
        n = [0]
        def add(parent, nodes, depth):
            for title, rest in nodes:
                n[0] += 1; iid = f"n{n[0]}"
                if isinstance(rest, str):
                    self.tree.insert(parent, "end", iid, text=title); self.leaf[iid] = rest
                else:
                    self.tree.insert(parent, "end", iid, text=title, open=False); add(iid, rest, depth + 1)
                self.parent_of[iid] = parent
        add("", OUTLINE, 0)
        # a subtopic with one picture topic is a leaf; with several it is a branch; both kinds are reached by the same code

    def _toggle(self):
        s = self.tree.selection()
        if s and s[0] not in self.leaf: self.tree.item(s[0], open=not self.tree.item(s[0], "open"))

    def _pick(self, e=None):
        s = self.tree.selection()
        if not s: return
        if s[0] == self._marked: self._marked = None; return                   # the tree was only following the topic (see _mark), nobody clicked
        if s[0] in self.leaf: self.go(self.leaf[s[0]]); return
        self.tree.item(s[0], open=not self.tree.item(s[0], "open"))               # an area or subtopic: open / close it, and stay on the current topic
        self._mark()

    def go(self, target, fields=None):
        """Open a leaf of the outline: a picture topic (with an example number and/or fields to fill in), a Lab starter script, or the Python side."""
        kind, key, ex = parse(target)
        if kind == "lab":
            if self.hub is not None: self.hub.open_recipe(key)
            return
        if kind == "python":
            if self.hub is not None: self.hub.select("python"); self.ctx.toast("Open ◂ Math from code to pull the formulas out of your Python code")
            return
        self.open(key)
        if self.topic is None or self.topic.key != key or self.topic.view: return
        if ex is not None and ex < len(self.topic.presets): self.ex.set(self.topic.presets[ex][0]); self._preset(); fields = fields or {}
        if fields:
            for k, val in fields.items():
                if k in self.vars: self.vars[k].set(str(val))
            self.run(fresh=True)

    # ---- detecting the kind of maths
    def detect_enabled(self, on):
        if on: self.det.pack(fill="x", pady=(0, 6), before=self.lbw)
        else: self.det.pack_forget()

    def detect_run(self):
        text = self.dq.get().strip()
        if not text: return
        self.guesses = detect(text); self.gi = 0; self._show_guess(auto=self.ctx.cfg.get("maths_detect_mode", "open") == "open")

    def _show_guess(self, auto=False):
        for w in self.drow.winfo_children(): w.destroy()
        if not self.guesses: self.dmsg.configure(text="Could not tell what kind of maths this is. Try a formula (x^2 - 3x), a matrix (2 1; 1 2) or a few words (“derivative of sin(x)”)."); return
        g = self.guesses[self.gi]; more = f"   ({self.gi + 1} of {len(self.guesses)})" if len(self.guesses) > 1 else ""
        if auto: self.dmsg.configure(text=f"Detected: {g.label()}\n{g.reason}{more}"); self.go(g.target, g.fields)
        else:
            self.dmsg.configure(text=f"Looks like: {g.label()}\n{g.reason}{more}"); b = Btn(self.ctx, self.drow, "Open it", lambda: self.go(g.target, g.fields), "primary", pady=3, padx=10); b.pack(side="left", padx=(0, 4))
        if len(self.guesses) > 1:
            Btn(self.ctx, self.drow, "Next guess", self._next_guess, "ghost", pady=3, padx=8).pack(side="left")

    def _next_guess(self):
        self.gi = (self.gi + 1) % len(self.guesses); self._show_guess(auto=self.ctx.cfg.get("maths_detect_mode", "open") == "open")

    def _mark(self):
        """Select the tree entry of the current topic, unless the entry already selected is one of its entries (a click on 'Dot Products' stays there)."""
        if self.topic is None: return
        sel = self.tree.selection()
        if sel and sel[0] in self.leaf and parse(self.leaf[sel[0]])[:2] == ("topic", self.topic.key): return
        for iid, tg in self.leaf.items():
            if parse(tg)[:2] == ("topic", self.topic.key):
                p = self.parent_of.get(iid)
                while p: self.tree.item(p, open=True); p = self.parent_of.get(p)
                self._marked = iid; self.tree.selection_set(iid); self.tree.see(iid); break

    def open(self, key):
        self.ctx.cfg["maths_last"] = key
        if BY_KEY[key].view == "lab" and self.hub is not None: self.hub.show_lab(); self._mark(); return
        self.stop(); t = BY_KEY[key]; self.topic = t; self._mark()
        for w in self.form.winfo_children() + self.ctl.winfo_children(): w.destroy()
        self.card.title.configure(text=t.title); self.chip.configure(text=t.group); self.blurb.configure(text=t.blurb)
        for w in (self.form, self.ctl, self.paned, self.calc): w.pack_forget()
        if t.view == "calc":
            self.vars, self.widgets, self.slider = {}, {}, None; self.calc.pack(fill="both", expand=True); self.calc.focus_first(); self.result = None; activity.log("maths", "opened Calculator", "info"); return
        self.form.pack(fill="x", pady=(0, 6)); self.ctl.pack(fill="x", pady=(0, 6)); self.paned.pack(fill="both", expand=True)
        self.vars, self.widgets, self.slider = {}, {}, None; ctx = self.ctx
        self.card.title.configure(text=t.title); self.chip.configure(text=t.group); self.blurb.configure(text=t.blurb)
        for f in t.fields:
            var = tk.StringVar(value=f.default); self.vars[f.key] = var
            if f.kind == "hidden": continue
            tk.Label(self.form, text=f.label, font=ctx.f_small, bg=ctx.P["card"], fg=ctx.P["muted"]).pack(side="left", padx=(0, 4))
            if f.kind == "choice":
                w = ttk.Combobox(self.form, textvariable=var, values=f.choices, state="readonly", width=f.width); w.bind("<<ComboboxSelected>>", lambda e: self.changed(now=True))
            else:
                w = ttk.Entry(self.form, textvariable=var, width=f.width); w.bind("<Return>", lambda e: self.changed(now=True))
                var.trace_add("write", lambda *a: self.changed())
            w.pack(side="left", padx=(0, 14)); self.widgets[f.key] = w
        if t.presets:
            tk.Label(self.ctl, text="Examples", font=ctx.f_small, bg=ctx.P["card"], fg=ctx.P["muted"]).pack(side="left", padx=(0, 4))
            self.ex = ttk.Combobox(self.ctl, values=[n for n, _ in t.presets], state="readonly", width=26); self.ex.set("choose one…"); self.ex.pack(side="left", padx=(0, 16)); self.ex.bind("<<ComboboxSelected>>", self._preset)
        if t.slider:
            tk.Label(self.ctl, text=t.slider.label, font=ctx.f_small, bg=ctx.P["card"], fg=ctx.P["muted"]).pack(side="left", padx=(0, 6))
            self.slider = SliderWidget(ctx, self.ctl, t.slider.pos(self.vars[t.slider.key].get()), self._slid, width=220); self.slider.pack(side="left", padx=(0, 10))
            self.read = tk.Label(self.ctl, text=self.vars[t.slider.key].get(), font=ctx.f_small, bg=ctx.P["card"], fg=ctx.P["text"], width=7, anchor="w"); self.read.pack(side="left", padx=(0, 10))
        if t.play: self.play_btn = Btn(ctx, self.ctl, "▶ Play", self.toggle_play, "secondary", pady=4, padx=12); self.play_btn.pack(side="left")
        activity.log("maths", f"opened {t.title}", "info"); self.run(fresh=True)

    def values(self):
        """What is typed in the current topic, as {field: text}; for the calculator, its entry line."""
        if self.topic is not None and self.topic.view == "calc": return {"text": self.calc.entry_var.get(), "answer": self.calc.last or ""}
        return {k: v.get() for k, v in self.vars.items()}

    def open_formula(self, kind, formula, var="x"):
        """Open a formula (for example one found in Python code) in the right topic: plot, deriv, area, solve, taylor, limit, newton or calc."""
        f = re.sub(rf"\b{re.escape(var)}\b", "x", formula) if var != "x" else formula
        if kind == "calc": self.open("calc"); self.calc.entry_var.set(formula); self.calc.run(); return
        key = {"plot": "plot", "deriv": "deriv", "area": "area", "integral": "area", "solve": "solve", "newton": "newton", "taylor": "taylor", "limit": "limit"}.get(kind, "plot")
        self.open(key)
        if key == "solve": self.vars["eq"].set(formula if "=" in formula else f"{f} = 0")
        else:
            self.vars["f"].set(f)
            if key == "plot":
                for k in ("g", "h"): self.vars[k].set("")
        self.run(fresh=True)

    def _preset(self, e=None):
        name = self.ex.get(); vals = dict(self.topic.presets)[name]; self._busy = True
        try:
            for k, v in vals.items():
                if k in self.vars: self.vars[k].set(v)
        finally: self._busy = False
        self._sync_slider(); self.run(fresh=True)

    def _slid(self, pos):
        s = self.topic.slider; val = s.value(pos); self._busy = True; self.vars[s.key].set(val); self._busy = False; self.read.configure(text=val); self.run()

    def _sync_slider(self):
        s = self.topic.slider
        if s and self.slider is not None:
            self.slider.value = s.pos(self.vars[s.key].get()); self.slider.draw(); self.read.configure(text=self.vars[s.key].get())

    # ---- computing
    def changed(self, now=False):
        if self._busy: return
        if self._job: self.after_cancel(self._job); self._job = None
        if now: self._sync_slider(); self.run()
        else: self._job = self.after(DELAY, lambda: (self._sync_slider(), self.run()))

    def run(self, fresh=False):
        self._job = None
        if self.topic is None or self.topic.view: return
        try:
            res = self.topic.compute(Values(self.topic, {k: v.get() for k, v in self.vars.items()}))
            self.display(res, fresh)
        except (ExprError, ValueError, ZeroDivisionError, OverflowError) as e:
            self.msg.configure(text="⚠ " + str(e)); return                  # keep the last good picture and answer
        self.result = res; self.msg.configure(text=""); self.write(res.text)

    def display(self, res, fresh):
        """Flat graph or 3-D picture, whichever this result is."""
        want = self.surf if res.surface else self.plot
        if want is not self.shown: self.shown.pack_forget(); want.pack(fill="both", expand=True); self.shown = want
        if res.surface: self.surf.show(res.surface, fresh=fresh)
        else: self.plot.show(res, fresh=fresh)

    def write(self, text):
        self.txt.configure(state="normal"); self.txt.delete("1.0", "end"); self.txt.insert("end", text); self.txt.configure(state="normal")

    # ---- animation
    def toggle_play(self):
        if self._play: self.stop(); return
        self._play = True; self.play_btn.configure(text="■ Stop"); self._step()

    def stop(self):
        if self._play:
            try: self.after_cancel(self._play)
            except (tk.TclError, ValueError): pass
        self._play = None
        try:
            if getattr(self, "play_btn", None) is not None and self.play_btn.winfo_exists(): self.play_btn.configure(text="▶ Play")
        except tk.TclError: pass

    def _step(self):
        if not self.slider or not self.winfo_ismapped(): self._play = None; return
        pos = (self.slider.value + 2) % 101; self.slider.value = pos; self.slider.draw(); self._slid(pos); self._play = self.after(PLAY_MS, self._step)

    # ---- output
    def view_w(self):
        """The picture the toolbar buttons act on: the calculator's graph while it is open, else the flat or 3-D picture."""
        return self.calc.plot if self.topic is not None and self.topic.view == "calc" else self.shown

    def copy(self):
        if self.topic is not None and self.topic.view == "calc":
            if self.calc.last: self.clipboard_clear(); self.clipboard_append(self.calc.last); self.ctx.toast("Copied")
            return
        if not self.result: return
        self.clipboard_clear(); self.clipboard_append(f"{self.topic.title}\n\n{self.result.text}"); self.ctx.toast("Copied")

    def save_svg(self):
        if self.topic is not None and self.topic.view == "calc" and not self.calc.plot.winfo_manager(): self.ctx.toast("Press Plot in the calculator first"); return
        if not self.result and not (self.topic is not None and self.topic.view == "calc"): return
        p = self.ctx.choose_file("save", "Save the graph as a picture", [".svg"], f"{self.topic.key}-{time.strftime('%Y%m%d-%H%M%S')}.svg")
        if not p: return
        try:
            with open(p, "w", encoding="utf-8") as fh: fh.write(self.view_w().svg())
            self.ctx.toast("Picture saved")
        except OSError as e: self.ctx.say("Save", f"The file could not be saved:\n{e}")

    def focus_first(self):
        if self.topic is not None and self.topic.view == "calc": self.calc.focus_first(); return
        w = next(iter(self.widgets.values()), None)
        if w is not None: w.focus_set()
