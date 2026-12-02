"""Bottom panel, tab 3: the signals of a run drawn against time (1-bit signals as lines, buses as numbers in the chosen radix).

Like a waveform viewer (GTKWave, Surfer, Vivado): wheel = zoom, drag = pan, double-click = fit, click = cursor A, Shift-click or right-click = cursor B
(the distance between them is shown), a radix choice, a list of the signals to show, and a Save VCD button."""
import tkinter as tk
from tkinter import ttk

from vibesimulation.workspaces.verilog.export.vcd import to_vcd
from vibesimulation.workspaces.verilog.export.viewers import find_viewer, open_in_viewer
from vibesimulation.ui.controls.widgets import Btn
RADIX = ("hex", "bin", "dec", "signed", "oct")


def value_at(changes, t):
    """The value a signal has at time t. `changes` is [(time, value)] sorted by time."""
    v = None
    for ct, cv in changes:
        if ct > t: break
        v = cv
    return v


class WaveformTab(tk.Frame):
    ROW, LEFT, TOP = 26, 130, 24

    def __init__(self, ctx, master):
        super().__init__(master, bd=0); self.ctx = ctx
        self.res = None; self.x0 = 0.0; self.scale = 1.0; self.names = []; self._drag = None; self.cursor = None; self.hidden = set(); self.A = self.B = None; self.radix = "hex"; self.doc = None
        self.bar = tk.Frame(self, bd=0); self.bar.pack(fill="x")
        for text, fn, tip in (("⤢", self.fit, "Fit the whole run in the window"), ("+", lambda: self.zoom(self.LEFT + 200, 1.5), "Zoom in"), ("−", lambda: self.zoom(self.LEFT + 200, 1 / 1.5), "Zoom out")):
            Btn(ctx, self.bar, text, fn, "ghost", padx=8, pady=0, font=ctx.f_small).tip(tip).pack(side="left", padx=(4, 0))
        self.rvar = tk.StringVar(value="hex"); self.rl = tk.Label(self.bar, text="radix", font=ctx.f_small); self.rl.pack(side="left", padx=(10, 2))
        self.rbox = ttk.Combobox(self.bar, textvariable=self.rvar, values=RADIX, state="readonly", width=6, style="Modern.TCombobox"); self.rbox.pack(side="left")
        self.rbox.bind("<<ComboboxSelected>>", lambda e: (setattr(self, "radix", self.rvar.get()), self.draw()))
        Btn(ctx, self.bar, "Signals…", self.pick, "ghost", padx=8, pady=0, font=ctx.f_small).tip("Choose which signals are drawn").pack(side="left", padx=6)
        Btn(ctx, self.bar, "Clear cursors", self.clear_cursors, "ghost", padx=8, pady=0, font=ctx.f_small).pack(side="left")
        Btn(ctx, self.bar, "Save VCD…", self.save_vcd, "ghost", padx=8, pady=0, font=ctx.f_small).tip("Write the run as a .vcd file for GTKWave, Surfer, ModelSim or Vivado").pack(side="left", padx=6)
        self.vbtn = Btn(ctx, self.bar, "Open in GTKWave", self.open_external, "ghost", padx=8, pady=0, font=ctx.f_small)      # shown only when a viewer is installed
        self.info = tk.Label(self.bar, text="", font=ctx.f_small, anchor="w"); self.info.pack(side="left", padx=8)
        self.c = tk.Canvas(self, bd=0, highlightthickness=0, height=120); self.c.pack(fill="both", expand=True)
        for ev in ("<Configure>",): self.c.bind(ev, lambda e: self.draw())
        self.c.bind("<MouseWheel>", lambda e: self.zoom(e.x, 1.2 if e.delta > 0 else 1 / 1.2))
        self.c.bind("<Button-4>", lambda e: self.zoom(e.x, 1.2)); self.c.bind("<Button-5>", lambda e: self.zoom(e.x, 1 / 1.2))
        self.c.bind("<ButtonPress-1>", self._down); self.c.bind("<B1-Motion>", self._move); self.c.bind("<ButtonRelease-1>", self._up); self.c.bind("<Motion>", self._hover)
        self.c.bind("<ButtonPress-3>", lambda e: self.set_cursor("B", e.x)); self.c.bind("<Leave>", lambda e: (setattr(self, "cursor", None), self.draw()))
        self.c.bind("<Double-1>", lambda e: self.fit())
        ctx.themed.append(self.draw)

    # ---- data
    def show(self, res):
        self.res = res; self.refresh_viewer_button(); self.names = [n for n in res.order if n in res.waves]; self.hidden &= set(self.names); self.A = self.B = None; self.fit()

    @property
    def shown(self): return [n for n in self.names if n not in self.hidden]

    def at(self, x): return self.x0 + (x - self.LEFT) / self.scale

    def set_cursor(self, which, x):
        if x < self.LEFT: return
        setattr(self, which, max(0, round(self.at(x)))); self.draw()

    def clear_cursors(self): self.A = self.B = None; self.draw()

    def pick(self):
        if not self.names: return
        P = self.ctx.P; pop = tk.Toplevel(self); pop.title("Signals"); pop.transient(self.winfo_toplevel()); pop.configure(bg=P["card"]); pop.bind("<Escape>", lambda e: pop.destroy())
        lb = tk.Listbox(pop, selectmode="extended", height=min(14, len(self.names)), exportselection=False, bd=0, highlightthickness=1, font=self.ctx.f_small, bg=P["field"], fg=P["text"],
                        selectbackground=P["accent"], selectforeground=P["accent_fg"], highlightbackground=P["border"], width=26)
        for i, n in enumerate(self.names):
            lb.insert("end", n)
            if n not in self.hidden: lb.selection_set(i)
        lb.pack(padx=10, pady=10)
        lb.bind("<<ListboxSelect>>", lambda e: (setattr(self, "hidden", {self.names[i] for i in range(len(self.names)) if i not in lb.curselection()}), self.draw()))

    def refresh_viewer_button(self):
        v = find_viewer(); self.vbtn.pack_forget()
        if v is not None:
            self.vbtn.configure(text="Open in " + ("GTKWave" if v[0] == "gtkwave" else "Surfer"))
            self.vbtn.pack(side="left", before=self.info)

    def open_external(self):
        if not self.res or not self.res.waves: self.ctx.say("Waveform", "Run the design first."); return
        sc = getattr(self.doc, "sim_settings", None)
        try: name, path = open_in_viewer(to_vcd(self.res, (sc.timescale if sc else "1ns/1ps").split("/")[0]))
        except OSError as e: self.ctx.say("Waveform", str(e)); return
        self.info.config(text=f"{name} was started on {path}")

    def save_vcd(self):
        if not self.res or not self.res.waves: self.ctx.say("Waveform", "Run the design first."); return
        from vibesimulation.ui.window.actions import FileActions
        sc = getattr(self.doc, "sim_settings", None); p = FileActions(self.ctx, self.doc, None)._save("Save waveform", ".vcd", "dump.vcd", to_vcd(self.res, (sc.timescale if sc else "1ns/1ps").split("/")[0]))
        if p: self.ctx.say("Saved", p)

    def fit(self):
        end = max(1, self.res.end_time if self.res else 1); w = max(100, self.c.winfo_width() - self.LEFT - 12)
        self.scale = w / end; self.x0 = 0.0; self.draw()

    def zoom(self, x, f):
        t = self.x0 + (x - self.LEFT) / self.scale; self.scale = min(max(self.scale * f, 1e-4), 400)
        self.x0 = max(0.0, t - (x - self.LEFT) / self.scale); self.draw()

    def _down(self, e):
        self._drag = (e.x, self.x0, False)
        if e.state & 1: self.set_cursor("B", e.x); self._drag = None

    def _move(self, e):
        if self._drag:
            if abs(e.x - self._drag[0]) > 3 or self._drag[2]: self._drag = (self._drag[0], self._drag[1], True)
            if self._drag[2]: self.x0 = max(0.0, self._drag[1] - (e.x - self._drag[0]) / self.scale); self.draw()

    def _up(self, e):
        if self._drag and not self._drag[2]: self.set_cursor("A", e.x)
        self._drag = None

    def _hover(self, e):
        self.cursor = self.x0 + (e.x - self.LEFT) / self.scale if e.x >= self.LEFT else None; self.draw()

    # ---- drawing
    def tx(self, t): return self.LEFT + (t - self.x0) * self.scale

    def draw(self):
        c, P = self.c, self.ctx.P; c.delete("all"); c.configure(bg=P["field"]); self.bar.configure(bg=P["card"]); self.rl.configure(bg=P["card"], fg=P["muted"]); self.info.configure(bg=P["card"], fg=P["muted"])
        r = self.res
        if not r or not self.names:
            c.create_text(14, 14, anchor="nw", fill=P["muted"], font=self.ctx.f_body, text="Run the design (▶ Run) to see its waveforms here." if not r else "The run changed no signals.")
            return
        W, H = c.winfo_width(), c.winfo_height(); f = self.ctx.f_small
        step = self._tick_step()
        t = (int(self.x0 // step)) * step
        while self.tx(t) < W:
            x = self.tx(t)
            if x >= self.LEFT:
                c.create_line(x, self.TOP, x, H, fill=P["border"]); c.create_text(x + 3, 4, anchor="nw", text=str(t), fill=P["muted"], font=f)
            t += step
        for i, n in enumerate(self.shown):
            y0 = self.TOP + i * self.ROW + 3; y1 = y0 + self.ROW - 8
            kind = r.kinds.get(n, "variable"); col = P["accent"] if kind == "input" else (P["ok"] if kind == "output" else P["text"])
            c.create_text(8, (y0 + y1) / 2, anchor="w", text=f"{n}" + (f"[{r.widths[n] - 1}:0]" if r.widths.get(n, 1) > 1 else ""), fill=col, font=f)
            self._signal(n, r.waves[n], r.widths.get(n, 1), y0, y1, col, W)
        c.create_line(self.LEFT, 0, self.LEFT, H, fill=P["border"])
        for k, col in (("A", P["accent"]), ("B", P["ok"])):
            t = getattr(self, k)
            if t is not None and self.tx(t) >= self.LEFT: x = self.tx(t); c.create_line(x, self.TOP, x, H, fill=col, width=2); c.create_text(x + 3, self.TOP - 8, text=k, anchor="w", fill=col, font=f)
        self.info.config(text="   ".join(([f"A = {self.A}"] if self.A is not None else []) + ([f"B = {self.B}"] if self.B is not None else []) + ([f"Δ = {abs(self.B - self.A)}"] if self.A is not None and self.B is not None else [])) or "click: cursor A · Shift-click or right-click: cursor B")
        if self.cursor is not None and self.cursor >= 0:
            x = self.tx(self.cursor); c.create_line(x, self.TOP, x, H, fill=P["muted"], dash=(2, 3))
            tip = [f"t = {int(self.cursor)}"] + [f"{n} = {self._fmt(value_at(r.waves[n], self.cursor), r.widths.get(n, 1))}" for n in self.shown]
            tx = min(x + 8, W - 130); it = c.create_text(tx, self.TOP + 4, anchor="nw", text="\n".join(tip[:9]), fill=P["text"], font=f)
            bb = c.bbox(it); r_ = c.create_rectangle(bb[0] - 4, bb[1] - 2, bb[2] + 4, bb[3] + 2, fill=P["card"], outline=P["border"]); c.tag_raise(it, r_)

    def _tick_step(self):
        want = 70 / self.scale
        for base in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000, 20000, 50000, 100000, 1000000):
            if base >= want: return base
        return 1000000

    def _fmt(self, v, w):
        if v is None: return "?"
        if isinstance(v, tuple):                                   # (a, b): some bits are x or z
            from vibesimulation.workspaces.verilog.core.tb import val4
            if w == 1: return val4.bin_text(v[0], v[1], 1)
            r = self.radix
            if r == "bin": return val4.bin_text(v[0], v[1], w) + "b"
            if r == "oct": return val4.radix_text(v[0], v[1], w, 3) + "o"
            if r in ("dec", "signed"): return val4.dec_text(v[0], v[1], w)
            return val4.radix_text(v[0], v[1], w, 4).upper() + "h"
        if w == 1: return str(v)
        r = self.radix
        if r == "bin": return format(v, f"0{w}b") + "b"
        if r == "oct": return format(v, f"0{(w + 2) // 3}o") + "o"
        if r == "dec": return str(v)
        if r == "signed": return str(v - (1 << w) if v >> (w - 1) & 1 else v)
        return f"{v:0{(w + 3) // 4}X}h"

    def _signal(self, n, ch, w, y0, y1, col, W):
        c, P = self.c, self.ctx.P; end = self.res.end_time
        pts = list(ch) + [(end, ch[-1][1])] if ch else []
        for k in range(len(pts) - 1):
            ta, va = pts[k]; tb = pts[k + 1][0]
            xa, xb = max(self.LEFT, self.tx(ta)), min(W, self.tx(tb))
            if xb <= self.LEFT or xa >= W or xb < xa: continue
            if isinstance(va, tuple):                                  # unknown: a red band, with its text on a bus
                c.create_rectangle(xa, y0, xb, y1, fill="", outline="#d64545", width=2)
                if xb - xa > 24 or w == 1: c.create_text((xa + xb) / 2, (y0 + y1) / 2, text=self._fmt(va, w), fill="#d64545", font=self.ctx.f_small)
                continue
            if w == 1:
                y = y0 if va else y1; c.create_line(xa, y, xb, y, fill=col, width=2)
                if k + 1 < len(pts) - 1 and pts[k + 1][1] != va and self.LEFT <= self.tx(tb) <= W: c.create_line(self.tx(tb), y0, self.tx(tb), y1, fill=col, width=2)
            else:
                c.create_polygon(xa + 3, y0, xb - 3, y0, xb, (y0 + y1) / 2, xb - 3, y1, xa + 3, y1, xa, (y0 + y1) / 2, outline=col, fill="")
                if xb - xa > 24: c.create_text((xa + xb) / 2, (y0 + y1) / 2, text=self._fmt(va, w), fill=P["text"], font=self.ctx.f_small)
