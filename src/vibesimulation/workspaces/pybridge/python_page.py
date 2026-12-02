"""The Python page: an editor and console for a separate Python engine, with package management and a two-way bridge to the Lab workspace."""
import os
import re
import subprocess
import threading
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from vibesimulation.ui.controls.widgets import Btn, Card
from vibesimulation.workspaces.lab.core import convert as CV
from vibesimulation.workspaces.lab.ui.codeedit import CodeEditor, PY_BUILTINS, PY_KW
from vibesimulation.workspaces.pybridge.lint import lint
from vibesimulation.workspaces.pybridge.service import PyError, find_interpreters, get_service

SAMPLE = '''# Python workspace. Run with F5 (whole file) or Ctrl+Enter (current line / selection).
# The `lab` module reaches the Lab workspace:  lab.get("A")  lab.set("A", ...)  lab.eval("B = A*2")  lab.call("det", A)
import math

try:
    import numpy as np          # optional: matrices arrive as numpy arrays when numpy is installed
except ImportError:
    np = None

def energy(m, v):
    return 0.5 * m * math.pow(v, 2)

values = [energy(2.0, v) for v in range(1, 6)]
print("kinetic energies:", values)
if np is not None:
    lab.set("identity", np.eye(3))        # a numpy array becomes a Lab matrix
lab.set("energies", values)               # now a row vector in the Lab: try   plot(energies)
lab.eval("total = sum(energies)")         # run Lab code from Python
print("Lab says the total is", lab.get("total"))
'''


class PythonPage(tk.Frame):
    def __init__(self, ctx, master, shell):
        super().__init__(master, bd=0); self.ctx, self.shell = ctx, shell
        self.svc = get_service(); self.svc.opts = ctx.cfg; self.svc.python = ctx.cfg.get("py_python") or self.svc.python; self.svc.sink = self.emit; self.svc.on_state = lambda: None
        self.outq, self.qlock, self.ui_calls = [], threading.Lock(), []; self.path = ctx.cfg.get("py_path") or None; self.busy = False; self.done = False; self.stop_flag = False; self.hist, self.hpos = [], 0; self._lintjob = None; self._lint_items = []; self.imports = {}
        self.top = tk.Frame(self, bd=0); self.top.pack(side="top", fill="x", padx=6, pady=(5, 3))
        self.title = tk.Label(self.top, text="Python", font=ctx.f_title, anchor="w"); self.title.pack(side="left", padx=(20, 18), pady=7)
        self.chip = tk.Label(self.top, text="", font=ctx.f_body, anchor="w"); self.chip.pack(side="left", fill="x", expand=True)
        self.holder = tk.PanedWindow(self, orient="horizontal", sashwidth=6, bd=0, sashrelief="flat", opaqueresize=True); self.holder.pack(fill="both", expand=True, pady=(0, 5))
        self.card = Card(ctx, self.holder, 0, "Editor"); self.holder.add(self.card, minsize=420, width=760, stretch="always")
        self.side = Card(ctx, self.holder, 0, "Engine"); self.holder.add(self.side, minsize=250, width=330, stretch="never")
        self.build(); ctx.themed.append(self._paint); self._paint(); self.editor.set(ctx.cfg.get("py_script") or SAMPLE); self.after(80, self.poll); self.after(400, self.run_lint)

    def mono(self):
        f = tkfont.nametofont("TkFixedFont").copy(); f.configure(size=max(9, int(self.ctx.f_small.cget("size")) if hasattr(self.ctx.f_small, "cget") else 10)); return f

    def build(self):
        ctx = self.ctx; self.btns = {}
        for key, text, tip, fn, kind in (("run", "Run", "Run the whole file in the Python engine (F5)", self.run_file, "primary"), ("line", "Run line", "Run the selection, or the current line (Ctrl+Enter)", self.run_line, "secondary"),
                                         ("restart", "Restart", "Start a fresh Python engine (forgets all variables)", self.restart, "secondary"), ("stop", "Stop", "Stop a running program (restarts the engine)", self.stop, "secondary")):
            b = Btn(ctx, self.card.tools, text, fn, kind, pady=5, padx=10); b.pack(side="left", padx=(0, 4)); b.tip(tip); self.btns[key] = b
        for text, tip, fn in (("Packages", "Install or remove Python packages (pip) for the chosen interpreter", self.packages), ("Save", "Save (Ctrl+S)", self.save), ("Open", "Open a .py file", self.open_file), ("New", "Start an empty file", self.new_file)):
            b = Btn(ctx, self.card.tools, text, fn, "ghost", pady=5, padx=10); b.pack(side="right", padx=(4, 0)); b.tip(tip)
        body = self.card.body
        self.pane = tk.PanedWindow(body, orient="vertical", sashwidth=6, bd=0, sashrelief="flat", opaqueresize=True); self.pane.pack(fill="both", expand=True)
        self.editor = CodeEditor(ctx, self.pane, "python", self.complete, self.changed); self.pane.add(self.editor, minsize=140, stretch="always")
        low = tk.Frame(self.pane, bd=0); self.pane.add(low, minsize=110, height=210, stretch="never"); self.low = low
        wrap = tk.Frame(low, bd=0); wrap.pack(fill="both", expand=True); self.owrap = wrap
        self.out = tk.Text(wrap, wrap="word", bd=0, highlightthickness=0, padx=8, pady=4, font=self.mono(), height=7, cursor="arrow"); sb = ttk.Scrollbar(wrap, command=self.out.yview, style="Thin.Vertical.TScrollbar")
        self.out.configure(yscrollcommand=sb.set); sb.pack(side="right", fill="y"); self.out.pack(side="left", fill="both", expand=True)
        self.out.bind("<Key>", lambda e: None if (e.state & 4 and e.keysym.lower() in "ca") or e.keysym in ("Up", "Down", "Prior", "Next", "Home", "End") else "break")
        cl = tk.Frame(low, bd=0); cl.pack(fill="x", pady=(4, 0)); self.cl = cl
        self.prompt = tk.Label(cl, text=">>>", font=self.mono()); self.prompt.pack(side="left", padx=(6, 4))
        self.cmd_var = tk.StringVar(); self.cmd = tk.Entry(cl, textvariable=self.cmd_var, font=self.mono(), bd=0, highlightthickness=1, relief="flat"); self.cmd.pack(side="left", fill="x", expand=True, ipady=4)
        self.cmd.bind("<Return>", lambda e: self.run_console()); self.cmd.bind("<Up>", lambda e: self.recall(-1)); self.cmd.bind("<Down>", lambda e: self.recall(1))
        for w in (self, self.editor.text, self.cmd):
            w.bind("<F5>", lambda e: self.run_file() or "break"); w.bind("<Control-s>", lambda e: self.save() or "break")
        self.editor.text.bind("<Control-Return>", lambda e: self.run_line() or "break")
        # side panel
        sb_ = self.side.body
        self.lbl_a = tk.Label(sb_, text="Interpreter", font=ctx.f_small, anchor="w"); self.lbl_a.pack(fill="x")
        self.interps = find_interpreters(); labels = [l for l, p in self.interps]
        self.interp_var = tk.StringVar(); cur = next((l for l, p in self.interps if p == self.svc.python), None)
        if cur is None and self.svc.python: self.interps.append((f"Chosen: {self.svc.python}", self.svc.python)); labels.append(self.interps[-1][0]); cur = self.interps[-1][0]
        self.interp_var.set(cur or (labels[0] if labels else "")); self.combo = ttk.Combobox(sb_, textvariable=self.interp_var, values=labels + ["Browse…", "Create virtual environment…"], state="readonly"); self.combo.pack(fill="x", pady=(0, 4))
        self.combo.bind("<<ComboboxSelected>>", self.pick_interpreter)
        self.status = tk.Label(sb_, text="Engine not started", font=ctx.f_small, anchor="w", justify="left", wraplength=300); self.status.pack(fill="x", pady=(0, 6))
        self.lbl_b = tk.Label(sb_, text="Python variables", font=ctx.f_small, anchor="w"); self.lbl_b.pack(fill="x")
        wrap2 = tk.Frame(sb_, bd=0); wrap2.pack(fill="both", expand=True); self.vwrap = wrap2
        self.tree = ttk.Treeview(wrap2, columns=("type", "size", "val"), show="tree headings", selectmode="browse", style="Lab.Treeview", height=8)
        for c, t, w in (("#0", "Name", 70), ("type", "Type", 56), ("size", "Size", 44), ("val", "Value", 100)): self.tree.heading(c, text=t); self.tree.column(c, width=w, stretch=(c == "val"))
        vsb = ttk.Scrollbar(wrap2, command=self.tree.yview, style="Thin.Vertical.TScrollbar"); self.tree.configure(yscrollcommand=vsb.set); vsb.pack(side="right", fill="y"); self.tree.pack(side="left", fill="both", expand=True)
        self.lbl_c = tk.Label(sb_, text="Bridge to the Lab", font=ctx.f_small, anchor="w"); self.lbl_c.pack(fill="x", pady=(8, 0))
        row = tk.Frame(sb_, bd=0); row.pack(fill="x"); self.brow = row
        b = Btn(ctx, row, "Send to Lab →", self.to_lab, "secondary", pady=3, padx=9); b.pack(side="left", padx=(0, 4)); b.tip("Copy the selected Python variable into the Lab workspace")
        row2 = tk.Frame(sb_, bd=0); row2.pack(fill="x", pady=(4, 0)); self.brow2 = row2
        self.lab_var = tk.StringVar(); self.lab_combo = ttk.Combobox(row2, textvariable=self.lab_var, values=[], width=10, postcommand=self.refresh_lab_names); self.lab_combo.pack(side="left", padx=(0, 4))
        b = Btn(ctx, row2, "← Get from Lab", self.from_lab, "secondary", pady=3, padx=9); b.pack(side="left"); b.tip("Copy a Lab variable into the Python engine under the same name")
        self.lbl_d = tk.Label(sb_, text="Problems", font=ctx.f_small, anchor="w"); self.lbl_d.pack(fill="x", pady=(8, 0))
        self.problems = tk.Listbox(sb_, height=6, bd=0, highlightthickness=0, activestyle="none", font=self.mono(), exportselection=False); self.problems.pack(fill="x"); self.problems.bind("<<ListboxSelect>>", self.goto_problem)

    def _paint(self):
        P = self.ctx.P
        for w in (self, self.top, self.title, self.chip): w.configure(bg=P["bg"])
        self.holder.configure(bg=P["bg"]); self.title.configure(fg=P["text"]); self.chip.configure(fg=P["muted"])
        for w in (self.card.body, self.side.body, self.low, self.owrap, self.cl, self.vwrap, self.brow, self.brow2): w.configure(bg=P["card"])
        for w in (self.lbl_a, self.lbl_b, self.lbl_c, self.lbl_d, self.status): w.configure(bg=P["card"], fg=P["muted"])
        self.pane.configure(bg=P["card"]); self.prompt.configure(bg=P["card"], fg=P["accent"]); self.out.configure(bg=P["field"], fg=P["text"], selectbackground=P["sel"], insertbackground=P["text"], selectforeground=P["text"])
        self.problems.configure(bg=P["field"], fg=P["text"], selectbackground=P["accent"], selectforeground=P["accent_fg"]); self.cmd.configure(bg=P["field"], fg=P["text"], insertbackground=P["text"], highlightbackground=P["border"], highlightcolor=P["accent"])
        self.out.tag_configure("err", foreground="#d64545"); self.out.tag_configure("dim", foreground=P["muted"]); self.out.tag_configure("cmd", foreground=P["accent"])

    # ---------- output
    def emit(self, s, tag="out"):
        lab = self.shell.pages.get("lab") if hasattr(self.shell, "pages") else None
        if lab is not None and lab.running and not self.busy: lab.emit(s, tag); return           # output of Python code started from a Lab script belongs in the Lab's command window
        with self.qlock: self.outq.append((s, tag))

    def say(self, s, tag="out"): self.out.insert("end", s, tag); self.out.see("end")

    def ui(self, fn):
        """run fn on the Tk thread (the next poll); safe to call from worker threads"""
        with self.qlock: self.ui_calls.append(fn)

    def flush(self):
        with self.qlock: items, self.outq, calls, self.ui_calls = self.outq, [], self.ui_calls, []
        for c in calls:
            try: c()
            except tk.TclError: pass
        budget = 200_000          # a program that prints without end must not fill the memory: at most this many characters per refresh, the rest is dropped with a note
        for s, tag in items:
            if budget <= 0: continue
            if len(s) > budget: s = s[:budget] + "\n… output cut (too much at once)\n"; tag = "dim"
            budget -= len(s); self.say(s, tag)
        if budget <= 0 and items: self.say("… (output was too fast, some was dropped)\n", "dim")
        if int(self.out.index("end-1c").split(".")[0]) > 4000: self.out.delete("1.0", "1000.0")

    def poll(self):
        try:
            self.flush()
            if self.done:
                self.done = False; self.update_state(); self.refresh_vars()
            if int(time.time() * 2) % 4 == 0: self.update_state(light=True)
        except tk.TclError: pass
        self.after(80, self.poll)

    def update_state(self, light=False):
        r = self.svc.running(); txt = f"Python {self.svc.info.get('version', '')} running" if r else "Engine not started (it starts when you run something)"
        if self.busy: txt = "Running…"
        if self.status.cget("text") != txt: self.status.configure(text=txt)
        for k, b in self.btns.items():
            on = (not self.busy) if k in ("run", "line") else (self.busy if k == "stop" else True)
            try: b.configure(state="normal" if on else "disabled")
            except tk.TclError: pass
        self.chip.configure(text=(os.path.basename(self.path) if self.path else "unsaved file") + "  ·  " + os.path.basename(self.svc.python))

    # ---------- running
    def work(self, fn, label=None):
        if self.busy: return
        self.busy, self.stop_flag = True, False; self.update_state()
        def go():
            try: fn()
            except PyError as e:
                msg = str(e).strip()
                self.emit((msg if msg != "Stopped." else "Stopped (the Python engine was restarted).") + "\n", "err")
                m = re.findall(r'File "([^"]+)", line (\d+)', msg); self._err_line = int(m[-1][1]) if m and m[-1][0] in ("<editor>", self.path or "") else None
            except Exception as e: self.emit(f"{type(e).__name__}: {e}\n", "err")
            finally: self.busy = False; self.done = True
        self._err_line = None; threading.Thread(target=go, daemon=True).start(); self.after(300, self._after_error)

    def _after_error(self):
        if self.busy: self.after(300, self._after_error); return
        if getattr(self, "_err_line", None): self.editor.mark_errors({self._err_line: True}); self.editor.goto(self._err_line)

    def attach(self):
        self.svc.sink = self.emit
        if self.svc.lab is None and "lab" in self.shell.pages: self.svc.lab = self.shell.pages["lab"].interp

    def cancel_after(self):
        """cancel() function for a run: true when Stop was pressed or the time limit of Settings > Python is over."""
        try: limit = int(self.ctx.cfg.get("py_timeout", 0))
        except (TypeError, ValueError): limit = 0
        t0 = time.time()
        def cancel():
            if limit and time.time() - t0 > limit and not self.stop_flag: self.stop_flag = True; self.emit(f"Stopped: the run took longer than {limit} s (Settings > Python > Stop a run after).\n", "err")
            return self.stop_flag
        return cancel

    def run_file(self):
        if self.busy: return
        cfg = self.ctx.cfg
        if cfg.get("py_save_run") and self.path: self.save()
        if cfg.get("py_clear_run"): self.out.delete("1.0", "end")
        if self.path: self.svc.cwd = os.path.dirname(os.path.abspath(self.path))
        if cfg.get("py_fresh") and self.svc.running(): self.svc.sink = self.emit; self.svc.stop(quiet=True)
        self.attach(); src = self.editor.get(); self.editor.mark_errors({}); fname = self.path or "<editor>"
        self.say(f">>> run {os.path.basename(self.path) if self.path else 'editor'}\n", "cmd")
        cancel = self.cancel_after(); self.work(lambda: self.svc.request("exec", code=src, filename=fname, cancel=cancel))

    def run_line(self):
        self.attach(); t = self.editor.text
        try: src = t.get("sel.first", "sel.last")
        except tk.TclError: src = t.get("insert linestart", "insert lineend")
        if not src.strip(): return
        self.say(">>> " + src.strip().split("\n")[0] + ("  …" if "\n" in src.strip() else "") + "\n", "cmd")
        cancel = self.cancel_after(); self.work(lambda: self.svc.request("exec", code=src, filename="<editor>", cancel=cancel))

    def run_console(self):
        line = self.cmd_var.get().strip()
        if not line or self.busy: return
        self.attach(); self.hist.append(line); self.hist = self.hist[-self.hist_len():]; self.hpos = len(self.hist); self.cmd_var.set(""); self.say(">>> " + line + "\n", "cmd")
        def go():
            try: ast_mode = compile(line, "<console>", "eval") and True
            except SyntaxError: ast_mode = False
            if ast_mode:
                self.svc.request("exec", code=f"__r = ({line})\nif __r is not None: print(repr(__r))\ndel __r", filename="<console>", cancel=lambda: self.stop_flag)
            else: self.svc.request("exec", code=line, filename="<console>", cancel=lambda: self.stop_flag)
        self.work(go)

    def recall(self, d):
        if not self.hist: return "break"
        self.hpos = max(0, min(len(self.hist), self.hpos + d)); self.cmd_var.set(self.hist[self.hpos] if self.hpos < len(self.hist) else ""); self.cmd.icursor("end"); return "break"

    def stop(self):
        if self.busy: self.stop_flag = True

    def restart(self):
        if self.busy: return
        self.svc.sink = self.emit
        try: self.svc.stop(quiet=True); self.svc.start(); self.say("Python engine restarted.\n", "dim")
        except PyError as e: self.say(str(e) + "\n", "err")
        self.refresh_vars(); self.update_state()

    def refresh_vars(self):
        if not self.svc.running(): self.tree.delete(*self.tree.get_children()); return
        def go():
            try: rows = self.svc.request("vars", timeout=5)
            except PyError: return
            self.ui(lambda: self._fill(rows))
        threading.Thread(target=go, daemon=True).start()

    def _fill(self, rows):
        try:
            sel = self.tree.selection(); self.tree.delete(*self.tree.get_children())
            for n, t, s, v in rows: self.tree.insert("", "end", iid=n, text=n, values=(t, s, v))
            if sel and self.tree.exists(sel[0]): self.tree.selection_set(sel[0])
        except tk.TclError: pass

    # ---------- bridge
    def lab_interp(self):
        self.attach(); return self.svc.lab

    def refresh_lab_names(self):
        it = self.lab_interp()
        if it: self.lab_combo.configure(values=sorted(k for k in it.frames[0]["env"] if not k.startswith("__")))

    def to_lab(self):
        sel = self.tree.selection(); it = self.lab_interp()
        if not sel or it is None: self.ctx.toast("Pick a Python variable first"); return
        name = sel[0]
        def go():
            wire = self.svc.request("get", name=name); it.frames[0]["env"][name] = CV.from_wire(wire); self.emit(f"Sent {name} to the Lab workspace.\n", "dim")
        self.work(go)

    def from_lab(self):
        it = self.lab_interp(); name = self.lab_var.get().strip()
        if it is None or name not in it.frames[0]["env"]: self.ctx.toast("Pick the name of a Lab variable"); return
        wire = CV.to_wire(it.frames[0]["env"][name])
        self.work(lambda: (self.svc.request("set", name=name, value=wire), self.emit(f"Python variable {name} set from the Lab.\n", "dim")))

    # ---------- interpreter and packages
    def pick_interpreter(self, e=None):
        v = self.interp_var.get()
        if v == "Browse…":
            p = self.ctx.choose_file("open", "Choose a Python interpreter (python or python.exe)", [""])
            if p: self.use_python(p)
            else: self.reset_combo()
        elif v == "Create virtual environment…": self.make_venv()
        else:
            p = next((p for l, p in self.interps if l == v), None)
            if p: self.use_python(p)

    def reset_combo(self): self.interp_var.set(next((l for l, p in self.interps if p == self.svc.python), ""))

    def use_python(self, p):
        self.svc.python = p; self.ctx.cfg["py_python"] = p; self.ctx.save_cfg(); self.svc.stop(quiet=True)
        if not any(pp == p for l, pp in self.interps): self.interps.append((f"Chosen: {p}", p)); self.combo.configure(values=[l for l, _ in self.interps] + ["Browse…", "Create virtual environment…"])
        self.reset_combo(); self.say(f"Using {p}  (the engine restarts with the next run)\n", "dim"); self.update_state(); self.tree.delete(*self.tree.get_children())

    def make_venv(self):
        target = self.ctx.choose_file("save", "Name a new folder for the virtual environment", [""], "myenv")
        if not target: self.reset_combo(); return
        self.say(f"Creating the virtual environment {target} …\n", "dim")
        def go():
            r = subprocess.run([self.svc.python, "-m", "venv", target], capture_output=True, text=True)
            from vibesimulation.workspaces.pybridge.service import venv_python
            p = venv_python(target)
            if r.returncode or not p: self.emit("Could not create it: " + (r.stderr or r.stdout) + "\n", "err"); return
            self.emit("Created. Switching to it.\n", "dim"); self.ui(lambda: self.use_python(p))
        threading.Thread(target=go, daemon=True).start()

    def packages(self):
        PackagesWindow(self.ctx, self, self.svc)

    # ---------- files and editing
    def add_code(self, code):
        """Append generated code (for example from the Mathematics tab) to the editor, under its own banner, and put the cursor there."""
        if self.ctx.cfg.get("code_mode", "append") == "replace": self.editor.set(code.rstrip("\n") + "\n"); self.editor.goto(1); self.changed(); return
        cur = self.editor.get().rstrip("\n"); line = cur.count("\n") + 3 if cur.strip() else 1
        self.editor.set((cur + "\n\n" if cur.strip() else "") + code.rstrip("\n") + "\n"); self.editor.goto(line); self.changed()

    def hist_len(self):
        try: return max(10, int(self.ctx.cfg.get("py_history_len", 200)))
        except (TypeError, ValueError): return 200

    def apply_prefs(self):
        """Settings > Python changed: editor look, output size, lint on/off, engine options (used at its next start)."""
        self.editor.apply(); self.hist = self.hist[-self.hist_len():]
        try: size = int(self.ctx.cfg.get("py_out_font", 0) or 0)
        except (TypeError, ValueError): size = 0
        f = self.mono()
        if 6 <= size <= 40: f.configure(size=size)
        self.out.configure(font=f); self.run_lint()
        if self.svc.running() and (self.svc.memory_limit_mb() or self.ctx.cfg.get("py_env")): self.say("Engine settings apply the next time the engine starts (press Restart).\n", "dim")

    def new_file(self): self.path = None; self.ctx.cfg["py_path"] = ""; self.editor.set("# new Python file\n"); self.editor.mark_errors({})

    def open_file(self):
        p = self.ctx.choose_file("open", "Open a Python file", [".py", ".txt"])
        if p:
            try: self.editor.set(open(p, encoding="utf-8").read()); self.path = p; self.ctx.cfg["py_path"] = p; self.svc.cwd = os.path.dirname(p); self.changed()
            except OSError as e: self.ctx.say("Could not open", str(e))

    def save(self):
        p = self.path or self.ctx.choose_file("save", "Save the Python file", [".py"], "program.py")
        if not p: return
        try: open(p, "w", encoding="utf-8", newline="\n").write(self.editor.get()); self.path = p; self.ctx.cfg["py_path"] = p; self.ctx.toast("Saved " + os.path.basename(p)); self.changed()
        except OSError as e: self.ctx.say("Could not save", str(e))

    def changed(self):
        self.ctx.cfg["py_script"] = self.editor.get()
        if self._lintjob: self.after_cancel(self._lintjob)
        self._lintjob = self.after(500, self.run_lint); self.update_state()

    def run_lint(self):
        self._lintjob = None; src = self.editor.get(); items = lint(src) if self.ctx.cfg.get("py_lint", True) else []; self._lint_items = items; self.problems.delete(0, "end")
        for ln, col, kind, msg in items: self.problems.insert("end", f"{'✖' if kind == 'error' else '⚠'} line {ln}: {msg}")
        self.editor.mark_errors({ln: True for ln, c, k, m in items if k == "error"})
        self.imports = {}
        for m in re.finditer(r"^\s*import\s+([\w.]+)(?:\s+as\s+(\w+))?", src, re.M): self.imports[m.group(2) or m.group(1).split(".")[0]] = m.group(1)
        for m in re.finditer(r"^\s*from\s+([\w.]+)\s+import\s+([\w, ]+)", src, re.M): pass

    def goto_problem(self, e=None):
        s = self.problems.curselection()
        if s and s[0] < len(self._lint_items): self.editor.goto(self._lint_items[s[0]][0])

    def complete(self, word, src):
        if not self.ctx.cfg.get("py_complete", True): return []
        base, _, last = word.rpartition(".")
        if not base:
            names = set(PY_KW) | set(PY_BUILTINS) | set(re.findall(r"\b[A-Za-z_]\w{2,}\b", src)) | set(self.imports)
            return sorted(n for n in names if n.startswith(last) and n != word)[:60]
        try:
            if not self.svc.running():
                self.svc.sink = self.emit; self.svc.start()
            r = self.svc.request("complete", prefix=word, imports=self.imports, timeout=4)
        except PyError: return []
        return [x for x in (r or []) if x != last]


class PackagesWindow(tk.Toplevel):
    def __init__(self, ctx, page, svc):
        super().__init__(page); self.ctx, self.svc, self.page = ctx, svc, page; P = ctx.P; self.title("Python packages"); self.configure(bg=P["card"]); self.geometry("720x560")
        tk.Label(self, text=f"Interpreter: {svc.python}", bg=P["card"], fg=P["muted"], anchor="w", font=ctx.f_small).pack(fill="x", padx=10, pady=(8, 2))
        wrap = tk.Frame(self, bg=P["card"]); wrap.pack(fill="both", expand=True, padx=10)
        self.tree = ttk.Treeview(wrap, columns=("ver",), show="tree headings", style="Lab.Treeview"); self.tree.heading("#0", text="Package"); self.tree.heading("ver", text="Version"); self.tree.column("ver", width=120, stretch=False)
        sb = ttk.Scrollbar(wrap, command=self.tree.yview, style="Thin.Vertical.TScrollbar"); self.tree.configure(yscrollcommand=sb.set); sb.pack(side="right", fill="y"); self.tree.pack(side="left", fill="both", expand=True)
        row = tk.Frame(self, bg=P["card"]); row.pack(fill="x", padx=10, pady=6)
        self.var = tk.StringVar(); e = tk.Entry(row, textvariable=self.var, font=ctx.f_body, bd=0, highlightthickness=1, bg=P["field"], fg=P["text"], insertbackground=P["text"], highlightbackground=P["border"], highlightcolor=P["accent"]); e.pack(side="left", fill="x", expand=True, ipady=4)
        e.bind("<Return>", lambda ev: self.install())
        for text, fn in (("Install", self.install), ("Upgrade", lambda: self.install("--upgrade")), ("Uninstall", self.uninstall), ("Refresh", self.refresh)): Btn(ctx, row, text, fn, "secondary", pady=4, padx=10).pack(side="left", padx=(6, 0))
        self.log = tk.Text(self, height=9, bd=0, font=page.mono(), bg=P["field"], fg=P["text"], wrap="word"); self.log.pack(fill="x", padx=10, pady=(0, 10))
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.var.set(self.tree.selection()[0] if self.tree.selection() else "")); self.refresh()

    def pip(self, args, then=None):
        self.log.insert("end", "$ pip " + " ".join(args) + "\n"); self.log.see("end")
        def go():
            try:
                p = subprocess.Popen([self.svc.python, "-m", "pip", "--disable-pip-version-check"] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                for line in p.stdout: self.page.ui(lambda l=line: (self.log.insert("end", l), self.log.see("end")))
                p.wait()
            except OSError as e: msg = f"{e}\n"; self.page.ui(lambda: self.log.insert("end", msg))
            if then: self.page.ui(then)
        threading.Thread(target=go, daemon=True).start()

    def refresh(self):
        def go():
            try:
                r = subprocess.run([self.svc.python, "-m", "pip", "list", "--format=json", "--disable-pip-version-check"], capture_output=True, text=True, timeout=60)
                import json; rows = json.loads(r.stdout or "[]")
            except Exception as e: rows = []; msg = f"Could not list packages: {e}\n"; self.page.ui(lambda: self.log.insert("end", msg))
            self.page.ui(lambda: self._fill(rows))
        threading.Thread(target=go, daemon=True).start()

    def _fill(self, rows):
        try:
            self.tree.delete(*self.tree.get_children())
            for r in sorted(rows, key=lambda r: r["name"].lower()): self.tree.insert("", "end", iid=r["name"], text=r["name"], values=(r["version"],))
        except tk.TclError: pass

    def install(self, *flags):
        spec = self.var.get().strip()
        if spec: self.pip(["install", *flags, *spec.split()], self.refresh)

    def uninstall(self):
        spec = self.var.get().strip()
        if spec: self.pip(["uninstall", "-y", spec], self.refresh)
