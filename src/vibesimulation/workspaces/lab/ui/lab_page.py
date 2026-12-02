"""The Lab page: a MATLAB-style workspace. Script editor with breakpoints, a command window, a variable inspector, a call stack and figures."""
import os
import threading
import time
import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

from vibesimulation.ui.controls.widgets import Btn, Card
from vibesimulation.workspaces.lab.core.interp import Interp, StopRun
from vibesimulation.workspaces.lab.core.figure import axes_result
from vibesimulation.workspaces.lab.core.values import LabError, show_value, summary
from vibesimulation.workspaces.lab.core import builtins as _b  # noqa: F401
from vibesimulation.workspaces.lab.ui.codeedit import CodeEditor
from vibesimulation.workspaces.lab.ui.help_text import LAB_HELP
from vibesimulation.workspaces.maths.ui.plot import Plot
from vibesimulation.workspaces.maths.ui.surface3d import Surface3D

SAMPLE = """% VibeSimulation Lab: edit, then press Run (F5). Click the left margin to set a breakpoint.
%% Linear algebra
A = [4 -2; 1 1];
b = [2; 3];
x = A \\ b
[V, D] = eig(A)

%% A function and a plot
function y = damped(t, k)
    y = exp(-k*t) .* cos(5*t);
end
t = linspace(0, 6, 400);
plot(t, damped(t, 0.5), 'b', t, damped(t, 1.5), 'r--');
xlabel('time'); ylabel('y'); title('Damped oscillations'); legend('k = 0.5', 'k = 1.5'); grid on

%% A differential equation: dy/dt = -2y + sin(t)
[tt, yy] = ode45(@(t, y) -2*y + sin(t), [0 10], 1);
figure; plot(tt, yy); title('ode45'); xlabel('t');
"""


def split_sections(src):
    """[(first_line, last_line, text)] for the %% sections of a script"""
    lines = src.split("\n"); starts = [0] + [i for i, l in enumerate(lines) if l.lstrip().startswith("%%") and i != 0]
    out = []
    for k, s in enumerate(starts):
        e = (starts[k + 1] - 1) if k + 1 < len(starts) else len(lines) - 1; out.append((s + 1, e + 1, "\n".join(lines[s:e + 1])))
    return out


class LabPage(tk.Frame):
    def __init__(self, ctx, master, shell):
        super().__init__(master, bd=0); self.ctx, self.shell = ctx, shell
        self.outq, self.qlock = [], threading.Lock(); self.interp = Interp(self.emit_out); self.interp.state["pause_ok"] = True
        from vibesimulation.workspaces.pybridge.service import get_service
        get_service().lab = self.interp
        self.running = self.done = self.paused = False; self._shown_pause = False; self.pause_seq = self._seen_seq = 0; self.step_evt = threading.Event(); self.thread = None; self.err_line = None
        self.path = ctx.cfg.get("lab_path") or None; self.hist, self.hpos = list(ctx.cfg.get("lab_history", []))[-self.hist_len():], 0; self.view_frame = -1; self._vsig = None; self._fv = -1; self.plots = []; self._tick = 0
        self.top = tk.Frame(self, bd=0); self.top.pack(side="top", fill="x", padx=6, pady=(5, 3))
        self.title = tk.Label(self.top, text="Lab", font=ctx.f_title, anchor="w"); self.title.pack(side="left", padx=(20, 18), pady=7)
        self.chip = tk.Label(self.top, text="", font=ctx.f_body, anchor="w"); self.chip.pack(side="left", fill="x", expand=True)
        self.holder = tk.PanedWindow(self, orient="horizontal", sashwidth=6, bd=0, sashrelief="flat", opaqueresize=True); self.holder.pack(fill="both", expand=True, pady=(0, 5))
        # left: variables and stack
        self.left = Card(ctx, self.holder, 0, "Workspace"); self.holder.add(self.left, minsize=210, width=310, stretch="never")
        self.mid = Card(ctx, self.holder, 0, "Script"); self.holder.add(self.mid, minsize=380, width=620, stretch="always")
        self.right = Card(ctx, self.holder, 0, "Figures"); self.holder.add(self.right, minsize=280, width=460, stretch="always")
        self.build_left(); self.build_mid(); self.build_right()
        ctx.themed.append(self._paint); self._paint(); self.after(70, self.poll)
        self.editor.set(ctx.cfg.get("lab_script") or SAMPLE); self.say("Lab ready. Type a command below, e.g.  A = magic(4)  or  plot(1:10, (1:10).^2)   (Help lists the functions)\n", "dim")

    # ---------- layout
    def build_left(self):
        ctx, body = self.ctx, self.left.body
        tk.Label(body, text="Variables", font=ctx.f_small, anchor="w").pack(fill="x"); self.lbl1 = body.winfo_children()[-1]
        wrap = tk.Frame(body, bd=0); wrap.pack(fill="both", expand=True); self.vwrap = wrap
        self.tree = ttk.Treeview(wrap, columns=("size", "cls", "val"), show="tree headings", selectmode="browse", style="Lab.Treeview", height=10)
        self.tree.heading("#0", text="Name"); self.tree.heading("size", text="Size"); self.tree.heading("cls", text="Class"); self.tree.heading("val", text="Value")
        self.tree.column("#0", width=70, stretch=False); self.tree.column("size", width=46, stretch=False); self.tree.column("cls", width=56, stretch=False); self.tree.column("val", width=90)
        sb = ttk.Scrollbar(wrap, command=self.tree.yview, style="Thin.Vertical.TScrollbar"); self.tree.configure(yscrollcommand=sb.set); sb.pack(side="right", fill="y"); self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self.show_var)
        tk.Label(body, text="Selected value", font=ctx.f_small, anchor="w").pack(fill="x", pady=(6, 0)); self.lbl2 = body.winfo_children()[-1]
        self.detail = tk.Text(body, height=8, bd=0, highlightthickness=0, wrap="none", font=self.mono_font(), padx=6, pady=4); self.detail.pack(fill="x")
        row = tk.Frame(body, bd=0); row.pack(fill="x", pady=(4, 0)); self.vrow = row
        for text, fn, tip in (("Apply", self.apply_var, "Store the text above in the selected variable"), ("Delete", self.del_var, "Remove the selected variable"), ("Clear all", self.clear_all, "Remove every variable")):
            b = Btn(ctx, row, text, fn, "secondary", pady=3, padx=9); b.pack(side="left", padx=(0, 4)); b.tip(tip)
        row2 = tk.Frame(body, bd=0); row2.pack(fill="x", pady=(4, 0)); self.vrow2 = row2
        for text, fn, tip in (("Save…", self.save_ws, "Save all variables (.mat, .json, .md, .txt)"), ("Load…", self.load_ws, "Load variables from a .mat or .json file")):
            b = Btn(ctx, row2, text, fn, "secondary", pady=3, padx=9); b.pack(side="left", padx=(0, 4)); b.tip(tip)
        tk.Label(body, text="Call stack (debugging)", font=ctx.f_small, anchor="w").pack(fill="x", pady=(8, 0)); self.lbl3 = body.winfo_children()[-1]
        self.stack = tk.Listbox(body, height=4, bd=0, highlightthickness=0, activestyle="none", font=self.mono_font(), exportselection=False); self.stack.pack(fill="x"); self.stack.bind("<<ListboxSelect>>", self.pick_frame)

    def mono_font(self):
        f = tkfont.nametofont("TkFixedFont").copy(); f.configure(size=max(9, int(self.ctx.f_small.cget("size")) if hasattr(self.ctx.f_small, "cget") else 10)); return f

    def build_mid(self):
        ctx = self.ctx; tools = self.mid.tools
        self.btns = {}
        for key, text, tip, fn in (("run", "Run", "Run the whole script (F5); stops at breakpoints", self.run_all), ("sec", "Section", "Run the %% section the cursor is in (Ctrl+Enter)", self.run_section),
                                   ("debug", "Debug", "Run and stop on the first line (F6)", self.debug), ("over", "Step", "Run the next line (F10)", lambda: self.step("over")), ("into", "Into", "Step into a function (F11)", lambda: self.step("in")),
                                   ("out", "Out", "Finish this function (Shift+F11)", lambda: self.step("out")), ("cont", "Go on", "Run until the next breakpoint", lambda: self.step(None)), ("stop", "Stop", "Stop the running script (Ctrl+.)", self.stop)):
            b = Btn(ctx, tools, text, fn, "primary" if key == "run" else "secondary", pady=5, padx=8); b.pack(side="left", padx=(0, 4)); b.tip(tip); self.btns[key] = b
        for text, tip, fn in (("Help", "List of functions and examples", self.help), ("Report…", "Run the script and save a report (Markdown or HTML) with code, results and figures", self.export_report),
                              ("Save", "Save the script (Ctrl+S)", self.save_script), ("Open", "Open a script file (.m or .txt)", self.open_script), ("New", "Start an empty script", self.new_script)):
            b = Btn(ctx, tools, text, fn, "ghost", pady=5, padx=10); b.pack(side="right", padx=(4, 0)); b.tip(tip)
        body = self.mid.body
        self.pane = tk.PanedWindow(body, orient="vertical", sashwidth=6, bd=0, sashrelief="flat", opaqueresize=True); self.pane.pack(fill="both", expand=True)
        self.editor = CodeEditor(ctx, self.pane, "lab", self.complete_lab, self.script_changed); self.pane.add(self.editor, minsize=120, stretch="always")
        self.editor.on_breakpoints = self.set_breakpoints
        low = tk.Frame(self.pane, bd=0); self.pane.add(low, minsize=110, height=230, stretch="never"); self.low = low
        wrap = tk.Frame(low, bd=0); wrap.pack(fill="both", expand=True); self.owrap = wrap
        self.out = tk.Text(wrap, wrap="word", bd=0, highlightthickness=0, padx=8, pady=4, font=self.mono_font(), height=8, cursor="arrow"); sb = ttk.Scrollbar(wrap, command=self.out.yview, style="Thin.Vertical.TScrollbar")
        self.out.configure(yscrollcommand=sb.set); sb.pack(side="right", fill="y"); self.out.pack(side="left", fill="both", expand=True)
        self.out.bind("<Key>", lambda e: None if (e.state & 4 and e.keysym.lower() in "ca") or e.keysym in ("Up", "Down", "Prior", "Next", "Home", "End") else "break")
        cl = tk.Frame(low, bd=0); cl.pack(fill="x", pady=(4, 0)); self.cl = cl
        self.prompt = tk.Label(cl, text=">>", font=self.mono_font()); self.prompt.pack(side="left", padx=(6, 4))
        self.cmd_var = tk.StringVar(); self.cmd = tk.Entry(cl, textvariable=self.cmd_var, font=self.mono_font(), bd=0, highlightthickness=1, relief="flat"); self.cmd.pack(side="left", fill="x", expand=True, ipady=4)
        self.cmd.bind("<Return>", lambda e: self.run_command()); self.cmd.bind("<Up>", lambda e: self.recall(-1)); self.cmd.bind("<Down>", lambda e: self.recall(1)); self.cmd.bind("<Tab>", lambda e: self.cmd_complete())
        for w in (self, self.editor.text, self.cmd):
            w.bind("<F5>", lambda e: self.run_all() or "break"); w.bind("<F6>", lambda e: self.debug() or "break"); w.bind("<F10>", lambda e: self.step("over") or "break")
            w.bind("<F11>", lambda e: self.step("in") or "break"); w.bind("<Shift-F11>", lambda e: self.step("out") or "break"); w.bind("<Control-s>", lambda e: self.save_script() or "break")
        self.editor.text.bind("<Control-Return>", lambda e: self.run_section() or "break"); self.cmd.bind("<Control-period>", lambda e: self.stop() or "break"); self.editor.text.bind("<Control-period>", lambda e: self.stop() or "break")

    def build_right(self):
        ctx = self.ctx
        for text, tip, fn in (("Save figure", "Save the selected plot as an .svg picture", self.save_fig), ("Reset view", "Back to the full plot", lambda: self.cur_plot() and self.cur_plot().reset()),
                              ("Zoom out", "Zoom out (or wheel)", lambda: self.cur_plot() and self.cur_plot().zoom(1.4)), ("Zoom in", "Zoom in (or wheel)", lambda: self.cur_plot() and self.cur_plot().zoom(1 / 1.4)), ("Close all", "Close every figure", self.close_figs)):
            b = Btn(ctx, self.right.tools, text, fn, "secondary", pady=5, padx=10); b.pack(side="right", padx=(4, 0)); b.tip(tip)
        body = self.right.body
        self.ftabs = tk.Frame(body, bd=0); self.ftabs.pack(fill="x", pady=(0, 4))
        self.fbody = tk.Frame(body, bd=0); self.fbody.pack(fill="both", expand=True)
        self.empty = tk.Label(self.fbody, text="Plots appear here.\nTry  plot(1:10, (1:10).^2)", font=ctx.f_body, justify="center"); self.empty.place(relx=.5, rely=.5, anchor="center")
        self.sel_plot = None

    def _paint(self):
        P = self.ctx.P; st = ttk.Style()
        st.configure("Lab.Treeview", background=P["field"], fieldbackground=P["field"], foreground=P["text"], rowheight=int(self.ctx.f_body.metrics("linespace") + 4), borderwidth=0, font=self.ctx.f_small)
        st.configure("Lab.Treeview.Heading", background=P["card"], foreground=P["muted"], font=self.ctx.f_small, relief="flat"); st.map("Lab.Treeview", background=[("selected", P["sel"])], foreground=[("selected", P["text"])])
        for w in (self, self.top, self.title, self.chip): w.configure(bg=P["bg"])
        self.holder.configure(bg=P["bg"]); self.title.configure(fg=P["text"]); self.chip.configure(fg=P["muted"])
        for w in (self.left.body, self.mid.body, self.right.body, self.vwrap, self.vrow, self.vrow2, self.ftabs, self.fbody, self.low, self.owrap, self.cl): w.configure(bg=P["card"])
        for w in (self.lbl1, self.lbl2, self.lbl3): w.configure(bg=P["card"], fg=P["muted"])
        self.pane.configure(bg=P["card"]); self.empty.configure(bg=P["card"], fg=P["muted"]); self.prompt.configure(bg=P["card"], fg=P["accent"])
        for w in (self.detail, self.out): w.configure(bg=P["field"], fg=P["text"], selectbackground=P["sel"], insertbackground=P["text"], selectforeground=P["text"])
        self.stack.configure(bg=P["field"], fg=P["text"], selectbackground=P["accent"], selectforeground=P["accent_fg"]); self.cmd.configure(bg=P["field"], fg=P["text"], insertbackground=P["text"], highlightbackground=P["border"], highlightcolor=P["accent"])
        self.out.tag_configure("err", foreground="#d64545"); self.out.tag_configure("dim", foreground=P["muted"]); self.out.tag_configure("cmd", foreground=P["accent"]); self.out.tag_configure("warn", foreground="#c98a00")

    # ---------- output
    def emit_out(self, s):
        with self.qlock: self.outq.append((s, "out"))

    def emit(self, s, tag="out"):
        with self.qlock: self.outq.append((s, tag))

    def say(self, s, tag="out"): self.out.insert("end", s, tag); self.out.see("end")

    def flush(self):
        with self.qlock: items, self.outq = self.outq, []
        for s, tag in items:
            if s == "\f": self.out.delete("1.0", "end"); continue
            t = "warn" if s.startswith("Warning:") else tag; self.say(s, t)
        n = int(self.out.index("end-1c").split(".")[0])
        if n > 4000: self.out.delete("1.0", f"{n - 3000}.0")

    # ---------- running
    def set_breakpoints(self, bps):
        label = self.label(); self.interp.breakpoints = {(label, l) for l in bps}; self.interp.debugging = bool(bps) or self.interp.debugging

    def label(self): return os.path.basename(self.path) if self.path else "script"

    def script_changed(self):
        self.ctx.cfg["lab_script"] = self.editor.get()
        try: self.ctx.save_cfg()
        except Exception: pass
        self.chip.configure(text=(self.label() + " (unsaved changes)") if self.path else "unsaved script")

    def run_all(self):
        if self.running: return
        self.start_job(self.editor.get(), self.label(), debug=False)

    def run_section(self):
        if self.running: return
        ln = int(self.editor.text.index("insert").split(".")[0])
        for a, b, txt in split_sections(self.editor.get()):
            if a <= ln <= b:
                self.start_job("\n" * (a - 1) + txt, self.label(), debug=False); return

    def debug(self):
        if self.running: return
        self.start_job(self.editor.get(), self.label(), debug=True)

    def start_job(self, src, label, debug=False, echo=None):
        it = self.interp; it.stop = False; self.err_line = None; self.editor.mark_errors({})
        it.breakpoints = {(self.label(), l) for l in self.editor.breakpoints}; it.debugging = debug or bool(it.breakpoints); it.debug_hook = self._hook
        it.step_mode, it.step_depth = ("in" if debug else None), 1
        if echo: self.say(">> " + echo + "\n", "cmd")
        self.running, self.done, self.paused, self._shown_pause = True, False, False, False; self.update_buttons()

        def work():
            try: it.run_text(src, label)
            except LabError as e:
                where = f" (line {e.line}" + (f" of {e.src}" if e.src and e.src != "command" else "") + ")" if e.line else ""; stack = ""
                if len(e.stack) > 1: stack = "\n    in " + " <- ".join(f"{n}:{l}" for n, l in reversed(e.stack))
                self.emit(f"Error: {e.msg}{where}{stack}\n", "err")
                if e.src == label and e.line and label != "command": self.err_line = e.line
            except StopRun: self.emit("Stopped.\n", "warn")
            except RecursionError: self.emit("Error: maximum recursion depth exceeded.\n", "err")
            except Exception as e: self.emit(f"Internal error: {type(e).__name__}: {e}\n", "err")
            finally:
                it.debugging = False; self.running = False; self.done = True
        self.thread = threading.Thread(target=work, daemon=True); self.thread.start()

    def _hook(self, it):
        self._pause_frames = [(f["name"], f["line"]) for f in it.frames]; self.pause_seq += 1; self.step_evt.clear(); self.paused = True
        while not self.step_evt.wait(0.1):
            if it.stop: break
        self.paused = False
        if it.stop: raise StopRun()

    def step(self, mode):
        if not self.running or not self.paused: return
        it = self.interp; it.step_mode = mode; it.step_depth = len(it.frames); self.step_evt.set()

    def stop(self):
        if self.running: self.interp.stop = True; self.step_evt.set()

    def hist_len(self):
        try: return max(10, int(self.ctx.cfg.get("lab_history_len", 200)))
        except (TypeError, ValueError): return 200

    def apply_prefs(self):
        """Settings > Mathematics > Lab changed: editor look and the plots."""
        self.editor.apply(); self.hist = self.hist[-self.hist_len():]
        for pl in list(self.plots):
            try: pl.draw()
            except tk.TclError: pass

    def run_command(self):
        line = self.cmd_var.get().strip()
        if not line: return
        if self.running and not self.paused: self.say("A script is still running (Stop it first).\n", "err"); return
        self.hist.append(line); self.hist = self.hist[-self.hist_len():]; self.hpos = len(self.hist); self.ctx.cfg["lab_history"] = self.hist; self.cmd_var.set("")
        if self.paused:                                      # debugging: run the command in the paused function, right here (the script thread is waiting)
            from vibesimulation.workspaces.lab.core.parser import parse
            it = self.interp; self.say("K>> " + line + "\n", "cmd"); saved = it.debugging; it.debugging = False
            try: it.exec_block(parse(line), it.frames[-1]["env"], True)
            except LabError as e: self.say(f"Error: {e.msg}\n", "err")
            except Exception as e: self.say(f"Error: {e}\n", "err")
            finally: it.debugging = saved
            self.refresh_vars(force=True); return
        self.start_job(line, "command", echo=line)

    def recall(self, d):
        if not self.hist: return "break"
        self.hpos = max(0, min(len(self.hist), self.hpos + d))
        self.cmd_var.set(self.hist[self.hpos] if self.hpos < len(self.hist) else ""); self.cmd.icursor("end"); return "break"

    def update_buttons(self):
        dbg = self.running and self.paused
        for k, b in self.btns.items():
            on = (k in ("run", "sec", "debug") and not self.running) or (k in ("over", "into", "out", "cont") and dbg) or (k == "stop" and self.running)
            try: b.configure(state="normal" if on else "disabled")
            except tk.TclError: pass
        self.prompt.configure(text="K>>" if dbg else ">>")

    # ---------- poll: output, variables, figures, debugger state
    def poll(self):
        try:
            self._tick += 1; self.flush(); it = self.interp
            if it.figs.version != self._fv: self.refresh_figs()
            if self.paused and self.pause_seq != self._seen_seq:
                self._shown_pause = True; self._seen_seq = self.pause_seq; self.view_frame = -1; frames = list(self._pause_frames); self.stack.delete(0, "end")
                for k, (n, l) in enumerate(reversed(frames)): self.stack.insert("end", f"{n}  line {l}")
                self.stack.selection_set(0); self.editor.show_marker(frames[-1][1] if frames and frames[-1][0] != "anonymous" else frames[-2][1] if len(frames) > 1 else frames[-1][1]); self.refresh_vars(force=True); self.update_buttons()
            if not self.paused and self._shown_pause and self.pause_seq == self._seen_seq: self._shown_pause = False; self.editor.show_marker(None); self.stack.delete(0, "end"); self.update_buttons()
            if self.done:
                self.done = False; self.update_buttons(); self.refresh_vars(force=True); self.editor.show_marker(None); self.stack.delete(0, "end")
                if self.err_line: self.editor.mark_errors({self.err_line: True}); self.editor.goto(self.err_line)
            elif self.running and self._tick % 8 == 0: self.refresh_vars()
        except tk.TclError: pass
        self.after(70, self.poll)

    def env_view(self):
        frames = self.interp.frames
        try: return frames[self.view_frame]["env"]
        except IndexError: return frames[-1]["env"]

    def refresh_vars(self, force=False):
        try: env = dict(self.env_view())
        except RuntimeError: return
        rows = [(k, *summary(v)) for k, v in sorted(env.items()) if not k.startswith("__")]
        if rows == self._vsig and not force: return
        self._vsig = rows; sel = self.tree.selection(); self.tree.delete(*self.tree.get_children())
        for k, s, c, v in rows: self.tree.insert("", "end", iid=k, text=k, values=(s, c, v))
        if sel and self.tree.exists(sel[0]): self.tree.selection_set(sel[0])

    def pick_frame(self, e=None):
        sel = self.stack.curselection()
        if sel: self.view_frame = -1 - sel[0]; self.refresh_vars(force=True)

    def show_var(self, e=None):
        sel = self.tree.selection()
        if not sel: return
        env = self.env_view(); v = env.get(sel[0])
        self.detail.delete("1.0", "end")
        if v is None: return
        txt = show_value(sel[0], v); self.detail.insert("1.0", txt); self.sel_name = sel[0]

    def apply_var(self):
        sel = self.tree.selection()
        if not sel: return
        txt = self.detail.get("1.0", "end").strip()
        if "=" in txt.split("\n")[0]: txt = txt.split("=", 1)[1].strip() if "\n" not in txt else None
        if txt is None: self.say("To change a matrix, type a command like  A(2,3) = 7  below.\n", "dim"); return
        self.start_job(f"{sel[0]} = {txt};", "command", echo=f"{sel[0]} = {txt}")

    def del_var(self):
        sel = self.tree.selection()
        if sel and not self.running: self.interp.frames[0]["env"].pop(sel[0], None); self.refresh_vars(force=True)

    def clear_all(self):
        if not self.running: self.interp.frames[0]["env"].clear(); self.refresh_vars(force=True); self.detail.delete("1.0", "end")

    def save_ws(self):
        if self.running: return
        p = self.ctx.choose_file("save", "Save the workspace", [".mat", ".json", ".md", ".txt"], "workspace.mat")
        if p: self.start_job(f"save('{p}')".replace("\\", "/"), "command", echo=f"save('{os.path.basename(p)}')")

    def load_ws(self):
        if self.running: return
        p = self.ctx.choose_file("open", "Load variables", [".mat", ".json", ".csv", ".txt", ".md"])
        if p: self.start_job(f"load('{p}')".replace("\\", "/"), "command", echo=f"load('{os.path.basename(p)}')")

    # ---------- figures
    def refresh_figs(self):
        fs = self.interp.figs; self._fv = fs.version
        for w in self.ftabs.winfo_children(): w.destroy()
        for w in self.fbody.winfo_children():
            if w is not self.empty: w.destroy()
        self.plots = []
        if not fs.figs or fs.cur not in fs.figs: self.empty.place(relx=.5, rely=.5, anchor="center"); return
        self.empty.place_forget(); P = self.ctx.P
        for n in sorted(fs.figs):
            b = Btn(self.ctx, self.ftabs, f"Figure {n}", lambda n=n: (fs.select(n)), "primary" if n == fs.cur else "ghost", pady=3, padx=10); b.pack(side="left", padx=(0, 4))
        fig = fs.figs[fs.cur]; rows, cols = fig.rows, fig.cols
        for r in range(rows): self.fbody.rowconfigure(r, weight=1, uniform="r")
        for c in range(cols): self.fbody.columnconfigure(c, weight=1, uniform="c")
        for k in range(rows * cols):
            ax = fig.axes.get(k)
            cell = tk.Frame(self.fbody, bd=0, bg=P["card"]); cell.grid(row=k // cols, column=k % cols, sticky="nsew", padx=1, pady=1)
            if ax is None or not ax.series and not ax.texts: tk.Label(cell, text="", bg=P["card"]).pack(); continue
            res = axes_result(ax)
            if res.surface: w = Surface3D(self.ctx, cell); w.pack(fill="both", expand=True); w.show(res.surface, fresh=True)
            else: w = Plot(self.ctx, cell); w.pack(fill="both", expand=True); w.show(res, fresh=True)
            w.bind("<Button-1>", lambda e, w=w: setattr(self, "sel_plot", w), add="+"); self.plots.append(w)
        self.sel_plot = self.plots[0] if self.plots else None

    def cur_plot(self): return self.sel_plot if self.sel_plot in self.plots else (self.plots[0] if self.plots else None)

    def close_figs(self): self.interp.figs.close("all")

    def save_fig(self):
        w = self.cur_plot()
        if not w: self.ctx.toast("There is no figure to save yet"); return
        p = self.ctx.choose_file("save", "Save the figure as a picture", [".svg"], f"figure-{time.strftime('%Y%m%d-%H%M%S')}.svg")
        if p:
            try: open(p, "w", encoding="utf-8").write(w.svg()); self.ctx.toast("Saved " + os.path.basename(p))
            except OSError as e: self.ctx.say("Could not save", str(e))

    # ---------- files
    def new_script(self):
        self.path = None; self.ctx.cfg["lab_path"] = ""; self.editor.set("% new script\n"); self.editor.breakpoints.clear(); self.editor.number()

    def open_script(self):
        p = self.ctx.choose_file("open", "Open a script", [".m", ".txt", ".lab"])
        if p:
            try: self.editor.set(open(p, encoding="utf-8").read()); self.path = p; self.ctx.cfg["lab_path"] = p; self.editor.breakpoints.clear(); self.editor.number(); self.script_changed()
            except OSError as e: self.ctx.say("Could not open", str(e))

    def save_script(self):
        p = self.path or self.ctx.choose_file("save", "Save the script", [".m"], "script.m")
        if not p: return
        try: open(p, "w", encoding="utf-8", newline="\n").write(self.editor.get()); self.path = p; self.ctx.cfg["lab_path"] = p; self.ctx.toast("Saved " + os.path.basename(p)); self.script_changed()
        except OSError as e: self.ctx.say("Could not save", str(e))

    def help(self):
        win = tk.Toplevel(self); win.title("Lab help"); P = self.ctx.P; win.configure(bg=P["card"]); win.geometry("920x600")
        t = tk.Text(win, wrap="word", bd=0, padx=14, pady=10, font=self.mono_font(), bg=P["field"], fg=P["text"]); t.pack(fill="both", expand=True); t.insert("1.0", LAB_HELP); t.configure(state="disabled")

    # ---------- completion
    def names(self):
        from vibesimulation.workspaces.lab.core.interp import REG
        return sorted(set(REG) | set(self.interp.funcs) | set(self.interp.frames[0]["env"]) | set("if elseif else end for while function return break continue switch case otherwise try catch".split()))

    def complete_lab(self, word, src):
        if "." in word: return []
        w = word.lower(); return [n for n in self.names() if n.lower().startswith(w) and n != word and not n.startswith("__")][:60]

    def cmd_complete(self):
        s = self.cmd_var.get(); i = len(s)
        while i > 0 and (s[i - 1].isalnum() or s[i - 1] == "_"): i -= 1
        w = s[i:]
        if w:
            m = self.complete_lab(w, "")
            if len(m) == 1: self.cmd_var.set(s[:i] + m[0]); self.cmd.icursor("end")
            elif m: self.say("  " + "  ".join(m[:30]) + "\n", "dim")
        return "break"

    # ---------- report
    def export_report(self):
        if self.running: return
        p = self.ctx.choose_file("save", "Save a report of this script", [".html", ".md"], "report.html")
        if not p: return
        secs = split_sections(self.editor.get()); it = Interp(None); it.state.update(self.interp.state); results = []
        buf = []; it.out_cb = buf.append; self.say(f">> building report {os.path.basename(p)}\n", "cmd")

        def work():
            fv = it.figs
            for a, b, txt in secs:
                buf.clear()
                try: it.run_text("\n" * (a - 1) + txt, "report")
                except LabError as e: buf.append(f"Error: {e.msg} (line {e.line})\n")
                except StopRun: buf.append("Stopped.\n")
                results.append((txt, "".join(buf)))
            self._report_done = (p, results, it)
        self.running = True; self.update_buttons(); self._report_done = None

        def runner():
            try: work()
            finally: self.running = False
        threading.Thread(target=runner, daemon=True).start(); self.after(200, self._finish_report)

    def _finish_report(self):
        if self.running or getattr(self, "_report_done", None) is None: self.after(200, self._finish_report); return
        p, results, it = self._report_done; self._report_done = None; self.update_buttons()
        from vibesimulation.workspaces.lab.ui.report import build_report
        try:
            svgs = self.render_svgs(it); build_report(p, results, svgs, self.label()); self.say(f"Report saved: {p}\n", "dim"); self.ctx.toast("Report saved")
        except OSError as e: self.ctx.say("Could not save the report", str(e))

    def render_svgs(self, it):
        """SVG text of every axes of every figure of an interpreter (drawn off-screen on temporary canvases)."""
        out = []; top = tk.Toplevel(self); top.withdraw()
        try:
            for n in sorted(it.figs.figs):
                fig = it.figs.figs[n]
                for k in sorted(fig.axes):
                    ax = fig.axes[k]
                    if not ax.series and not ax.texts: continue
                    res = axes_result(ax); host = tk.Frame(top, width=640, height=420); host.pack()
                    w = Surface3D(self.ctx, host) if res.surface else Plot(self.ctx, host); w.configure(width=640, height=420); w.pack(); host.update_idletasks()
                    w.show(res.surface if res.surface else res, fresh=True) if res.surface else w.show(res, fresh=True); w.update(); out.append((f"Figure {n}" + (f", axes {k + 1}" if len(fig.axes) > 1 else ""), w.svg()))
                    host.destroy()
        finally: top.destroy()
        return out
