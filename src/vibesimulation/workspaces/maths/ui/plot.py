"""The graph: axes, grid, labels, pan (drag), zoom (wheel), reset (double click), a coordinate read-out and a legend, drawn on a plain Tk canvas.
It draws a Scene (maths coordinates) built for the current view, so zooming re-samples curves instead of stretching them."""
import math
import tkinter as tk

from vibesimulation.ui.look.shapes import mix
from vibesimulation.workspaces.maths.ui.svg import canvas_svg
from vibesimulation.workspaces.maths.core.scene import SERIES

ML, MB, MT, MR = 54, 30, 16, 16


def nice_step(span, target=7):
    raw = span / target; mag = 10 ** math.floor(math.log10(raw)); r = raw / mag
    return (1 if r < 1.5 else 2 if r < 3.5 else 5 if r < 7.5 else 10) * mag


def tick_text(v, step):
    if abs(v) < step * 1e-6: return "0"
    if abs(v) >= 1e5 or (abs(v) < 1e-3): return f"{v:.2g}"
    d = max(0, -math.floor(math.log10(step)) + (0 if step >= 1 else 0)); return f"{v:.{min(d, 6)}f}".rstrip("0").rstrip(".") if d else f"{v:.0f}"


class Plot(tk.Canvas):
    GRID, LINE_EXTRA = True, 0           # Settings > Mathematics: grid lines on/off, extra line thickness
    def __init__(self, ctx, master):
        super().__init__(master, bd=0, highlightthickness=0, width=420, height=300, cursor="crosshair"); self.ctx = ctx
        self.result, self.view, self.view0, self._drag, self.cursor, self.moved = None, (-6, 6, -4, 4), (-6, 6, -4, 4), None, None, False
        self.bind("<Configure>", lambda e: self.draw()); self.bind("<ButtonPress-1>", self._down); self.bind("<B1-Motion>", self._move); self.bind("<ButtonRelease-1>", self._up)
        self.bind("<Motion>", self._hover); self.bind("<Leave>", lambda e: self._set_cursor(None)); self.bind("<Double-Button-1>", lambda e: self.reset())
        self.bind("<MouseWheel>", lambda e: self._wheel(e.x, e.y, 1 / 1.25 if e.delta > 0 else 1.25)); self.bind("<Button-4>", lambda e: self._wheel(e.x, e.y, 1 / 1.25)); self.bind("<Button-5>", lambda e: self._wheel(e.x, e.y, 1.25))
        ctx.themed.append(self.draw)

    # ---- data
    def show(self, result, fresh=False):
        """fresh=True (a new topic) always starts from the topic's own view; otherwise a view the person panned or zoomed to is kept."""
        self.result = result
        if fresh or not self.moved: self.view = self.view0 = result.view; self.moved = False
        else: self.view0 = result.view
        self.draw()

    def reset(self): self.view = self.view0; self.moved = False; self.draw()

    def zoom(self, k):
        x0, x1, y0, y1 = self.view; cx, cy = (x0 + x1) / 2, (y0 + y1) / 2; self.view = (cx + (x0 - cx) * k, cx + (x1 - cx) * k, cy + (y0 - cy) * k, cy + (y1 - cy) * k); self.moved = True; self.draw()

    def _plot_box(self):
        res = self.result; dl = 16 if getattr(res, "ylabel", "") else 0; db = 18 if getattr(res, "xlabel", "") else 0; dt = 20 if getattr(res, "title", "") and getattr(res, "show_title", False) else 0
        return ML + dl, MT + dt, max(ML + dl + 40, self.winfo_width() - MR), max(MT + dt + 40, self.winfo_height() - MB - db)

    def _fix_equal(self):
        if not (self.result and self.result.equal): return
        l, t, r, b = self._plot_box(); x0, x1, y0, y1 = self.view; w, h = r - l, b - t
        if w <= 0 or h <= 0: return
        sx, sy = (x1 - x0) / w, (y1 - y0) / h; s = max(sx, sy); cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        self.view = (cx - s * w / 2, cx + s * w / 2, cy - s * h / 2, cy + s * h / 2)

    def to_px(self, x, y):
        l, t, r, b = self._plot_box(); x0, x1, y0, y1 = self.view
        return l + (x - x0) / (x1 - x0) * (r - l), b - (y - y0) / (y1 - y0) * (b - t)

    def to_xy(self, px, py):
        l, t, r, b = self._plot_box(); x0, x1, y0, y1 = self.view
        return x0 + (px - l) / (r - l) * (x1 - x0), y0 + (b - py) / (b - t) * (y1 - y0)

    # ---- mouse
    def _later(self):
        """Pictures made of pixels (Mandelbrot, colour maps) take a moment to compute: while dragging or zooming they wait until the pointer rests."""
        if not (self.result and self.result.pixels): self.draw(); return
        if getattr(self, "_redraw", None): self.after_cancel(self._redraw)
        self._redraw = self.after(90, self.draw)

    def _down(self, e): self._drag = (e.x, e.y, self.view)
    def _up(self, e): self._drag = None

    def _move(self, e):
        if not self._drag: return
        px, py, v = self._drag; l, t, r, b = self._plot_box(); dx = (e.x - px) / (r - l) * (v[1] - v[0]); dy = (e.y - py) / (b - t) * (v[3] - v[2])
        self.view = (v[0] - dx, v[1] - dx, v[2] + dy, v[3] + dy); self.moved = True; self._later()

    def _wheel(self, px, py, k):
        x, y = self.to_xy(px, py); x0, x1, y0, y1 = self.view; self.view = (x + (x0 - x) * k, x + (x1 - x) * k, y + (y0 - y) * k, y + (y1 - y) * k); self.moved = True; self._later()

    def _hover(self, e): self._set_cursor((e.x, e.y))

    def _set_cursor(self, pos):
        self.cursor = pos; self.delete("readout")
        if pos is None: return
        l, t, r, b = self._plot_box()
        if not (l <= pos[0] <= r and t <= pos[1] <= b): return
        x, y = self.to_xy(*pos); P = self.ctx.P; self.create_text(r - 6, t + 6, text=f"x = {x:.4g}    y = {y:.4g}", anchor="ne", fill=P["muted"], font=self.ctx.f_small, tags="readout")

    # ---- drawing
    def color(self, c):
        P = self.ctx.P
        if c is None: return ""
        if c.startswith("c") and c[1:].isdigit(): return SERIES[(int(c[1:]) - 1) % len(SERIES)]
        return P.get(c, c)

    def draw(self):
        try: self._draw()
        except tk.TclError: pass

    def _draw(self):
        self.delete("all"); P = self.ctx.P; bg = P["field"]; self.configure(bg=P["card"])
        if self.winfo_width() < 60 or self.winfo_height() < 60: return
        self._fix_equal(); l, t, r, b = self._plot_box(); x0, x1, y0, y1 = self.view
        if not (x1 > x0 and y1 > y0): self.view = self.view0; x0, x1, y0, y1 = self.view
        self.create_rectangle(l, t, r, b, fill=bg, outline="")
        self._grid(l, t, r, b, x0, x1, y0, y1, P)
        if self.result:
            scene = self.result.build(self.view, (r - l, b - t)) if self.result.pixels else self.result.build(self.view)
            for it in scene.items: self._item(it, l, t, r, b)
        for rect in ((0, 0, l, self.winfo_height()), (0, 0, self.winfo_width(), t), (r, 0, self.winfo_width(), self.winfo_height()), (0, b, self.winfo_width(), self.winfo_height())):
            self.create_rectangle(*rect, fill=P["card"], outline="")                 # content never spills into the margins
        self.create_rectangle(l, t, r, b, outline=P["border"], fill="")
        self._labels(l, t, r, b, x0, x1, y0, y1, P); self._legend(l, t, P); self._titles(l, t, r, b, P); self._set_cursor(self.cursor)

    def _titles(self, l, t, r, b, P):
        res = self.result
        if not res: return
        f = self.ctx.f_small
        if getattr(res, "show_title", False) and res.title: self.create_text((l + r) / 2, t - 4, text=res.title, anchor="s", fill=P["text"], font=f)
        if getattr(res, "xlabel", ""): self.create_text((l + r) / 2, self.winfo_height() - 3, text=res.xlabel, anchor="s", fill=P["text"], font=f)
        if getattr(res, "ylabel", ""):
            try: self.create_text(10, (t + b) / 2, text=res.ylabel, anchor="center", angle=90, fill=P["text"], font=f)
            except tk.TclError: self.create_text(10, (t + b) / 2, text=res.ylabel[:1], fill=P["text"], font=f)

    def _grid(self, l, t, r, b, x0, x1, y0, y1, P):
        sx, sy = nice_step(x1 - x0), nice_step(y1 - y0); grid = mix(P["field"], P["text"], .09); axis = mix(P["field"], P["text"], .45)
        for v, horizontal in [(k * sx, False) for k in range(math.ceil(x0 / sx), math.floor(x1 / sx) + 1)] + [(k * sy, True) for k in range(math.ceil(y0 / sy), math.floor(y1 / sy) + 1)]:
            if not Plot.GRID and abs(v) >= (sy if horizontal else sx) * 1e-6: continue
            if horizontal: py = self.to_px(0, v)[1]; self.create_line(l, py, r, py, fill=axis if abs(v) < sy * 1e-6 else grid, width=2 if abs(v) < sy * 1e-6 else 1)
            else: px = self.to_px(v, 0)[0]; self.create_line(px, t, px, b, fill=axis if abs(v) < sx * 1e-6 else grid, width=2 if abs(v) < sx * 1e-6 else 1)

    def _labels(self, l, t, r, b, x0, x1, y0, y1, P):
        sx, sy = nice_step(x1 - x0), nice_step(y1 - y0); f = self.ctx.f_small
        for k in range(math.ceil(x0 / sx), math.floor(x1 / sx) + 1): px = self.to_px(k * sx, 0)[0]; self.create_text(px, b + 4, text=tick_text(k * sx, sx), anchor="n", fill=P["muted"], font=f)
        for k in range(math.ceil(y0 / sy), math.floor(y1 / sy) + 1): py = self.to_px(0, k * sy)[1]; self.create_text(l - 6, py, text=tick_text(k * sy, sy), anchor="e", fill=P["muted"], font=f)

    def _legend(self, l, t, P):
        if not self.result or not self.result.legend: return
        x, y = l + 8, t + 6
        for name, col in self.result.legend:
            self.create_line(x, y + 8, x + 18, y + 8, fill=self.color(col), width=3); self.create_text(x + 24, y + 8, text=name, anchor="w", fill=P["text"], font=self.ctx.f_small, tags="legend"); y += 18

    def _item(self, it, l, t, r, b):
        k = it[0]; P = self.ctx.P; tp = self.to_px
        if k == "line":
            seg, H = [], (b - t) * 1.6; many = len(it[1]) > 20        # only sampled curves can have poles; a two-point segment is a straight line
            def flush():
                if len(seg) >= 4: self.create_line(*seg, fill=self.color(it[2]), width=max(1, it[3] + Plot.LINE_EXTRA), dash=it[4], capstyle="round", joinstyle="round")
                seg.clear()
            last = None
            for x, y in it[1]:
                if not (math.isfinite(x) and math.isfinite(y)): flush(); last = None; continue
                px, py = tp(x, y); py = max(-H * 5, min(H * 5 + b, py)); px = max(-1e4, min(1e4, px))
                if last is not None and many and abs(py - last) > H: flush()                       # a jump over the whole picture is a pole (tan, 1/x), not a line
                seg += [px, py]; last = py
            flush()
        elif k == "fill":
            pts = [tp(x, y) for x, y in it[1] if math.isfinite(x) and math.isfinite(y)]
            if len(pts) >= 3: self.create_polygon(*[c for p in pts for c in p], fill=mix(self.color(it[2]), P["field"], .72), outline="")
        elif k == "dots":
            for x, y in it[1]:
                if math.isfinite(x) and math.isfinite(y): px, py = tp(x, y); self.create_oval(px - it[3], py - it[3], px + it[3], py + it[3], fill=self.color(it[2]), outline=P["field"], width=1)
        elif k == "rect":
            (ax, ay), (bx, by) = tp(it[1], it[2]), tp(it[3], it[4]); self.create_rectangle(ax, ay, bx, by, fill=mix(self.color(it[5]), P["field"], .62) if it[5] else "", outline=self.color(it[6]) if it[6] else (self.color(it[5]) if it[5] else ""))
        elif k == "text":
            px, py = tp(it[1], it[2]); self.create_text(px, py, text=it[3], fill=self.color(it[4]), anchor=it[5], font=self.ctx.f_small)
        elif k == "arrow":
            (ax, ay), (bx, by) = tp(it[1], it[2]), tp(it[3], it[4]); self.create_line(ax, ay, bx, by, fill=self.color(it[5]), width=it[6], arrow="last", arrowshape=(10, 12, 4))
        elif k == "segs":
            col = self.color(it[2])
            for (ax, ay), (bx, by) in it[1]: (pa, pb) = tp(ax, ay), tp(bx, by); self.create_line(*pa, *pb, fill=col, width=it[3])
        elif k == "image":
            img = tk.PhotoImage(master=self, width=len(it[3][0]), height=len(it[3])); img.put(" ".join("{" + " ".join(row) + "}" for row in it[3]))
            self._img = img.zoom(it[2]) if it[2] > 1 else img; self.create_image(l, t, image=self._img, anchor="nw")
        elif k == "vline": px = tp(it[1], 0)[0]; self.create_line(px, t, px, b, fill=self.color(it[2]), dash=it[3])
        elif k == "hline": py = tp(0, it[1])[1]; self.create_line(l, py, r, py, fill=self.color(it[2]), dash=it[3])

    # ---- save as a picture that any program can open
    def svg(self): return canvas_svg(self)
