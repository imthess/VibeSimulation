"""A rotatable 3-D picture on a plain Tk canvas: drag to turn it, wheel to zoom, double-click to reset.
Surfaces are drawn as shaded patches, far ones first (the painter's method), coloured by height and darkened where they face away from you."""
import math
import tkinter as tk

from vibesimulation.ui.look.shapes import mix
from vibesimulation.workspaces.maths.ui.svg import canvas_svg

CMAP = ("#440154", "#3b528b", "#21918c", "#5ec962", "#fde725")           # dark blue-violet through green to yellow: reads on light and dark cards


def cmap(t):
    t = max(0.0, min(1.0, t)) * (len(CMAP) - 1); i = min(int(t), len(CMAP) - 2); return mix(CMAP[i], CMAP[i + 1], t - i)


class Surface3D(tk.Canvas):
    def __init__(self, ctx, master):
        super().__init__(master, bd=0, highlightthickness=0, width=420, height=300, cursor="fleur"); self.ctx = ctx
        self.s, self.az, self.el, self.zoomf, self._drag, self.moved = None, -50.0, 28.0, 1.0, None, False
        self.bind("<Configure>", lambda e: self.draw()); self.bind("<ButtonPress-1>", lambda e: setattr(self, "_drag", (e.x, e.y, self.az, self.el))); self.bind("<B1-Motion>", self._move)
        self.bind("<ButtonRelease-1>", lambda e: setattr(self, "_drag", None)); self.bind("<Double-Button-1>", lambda e: self.reset())
        self.bind("<MouseWheel>", lambda e: self.zoom(1 / 1.2 if e.delta > 0 else 1.2)); self.bind("<Button-4>", lambda e: self.zoom(1 / 1.2)); self.bind("<Button-5>", lambda e: self.zoom(1.2))
        for k, d in (("<Left>", (-6, 0)), ("<Right>", (6, 0)), ("<Up>", (0, 5)), ("<Down>", (0, -5))): self.bind(k, lambda e, d=d: self.turn(*d))
        ctx.themed.append(self.draw)

    def show(self, surface, fresh=False):
        keep = self.moved and not fresh
        self.s = surface
        if not keep: self.az, self.el, self.zoomf, self.moved = surface.az, surface.el, 1.0, False
        else: self.az = surface.az                      # the 'rotate' slider still turns it; the tilt and zoom you chose stay
        self.draw()

    def reset(self):
        if self.s: self.az, self.el, self.zoomf, self.moved = self.s.az, self.s.el, 1.0, False
        self.draw()

    def zoom(self, k): self.zoomf = max(0.3, min(6.0, self.zoomf / k)); self.moved = True; self.draw()
    def turn(self, daz, del_): self.az += daz; self.el = max(-89.0, min(89.0, self.el + del_)); self.moved = True; self.draw(); return "break"

    def _move(self, e):
        if self._drag: x, y, az, el = self._drag; self.az = az + (e.x - x) * 0.6; self.el = max(-89.0, min(89.0, el + (e.y - y) * 0.5)); self.moved = True; self.draw()

    def draw(self):
        try: self._draw()
        except tk.TclError: pass

    def _norm(self):
        """Fit the points into a cube: -> (rows of (x, y, z) in [-1, 1] or None, z-values for colour 0..1)."""
        g = self.s.grid; pts = [p for row in g for p in row if all(math.isfinite(v) for v in p)]
        if not pts: return None, None
        lo = [min(p[k] for p in pts) for k in range(3)]; hi = [max(p[k] for p in pts) for k in range(3)]; mid = [(a + b) / 2 for a, b in zip(lo, hi)]; half = [max((b - a) / 2, 1e-9) for a, b in zip(lo, hi)]
        if self.s.equal: sc = [max(half)] * 3
        else: sc = [max(half[0], half[1])] * 2 + [half[2] / 0.75]
        self._scale = (mid, sc, lo, hi)
        def tr(p): return tuple((p[k] - mid[k]) / sc[k] for k in range(3)) if all(math.isfinite(v) for v in p) else None
        return [[tr(p) for p in row] for row in g], (lo[2], hi[2])

    def _draw(self):
        self.delete("all"); P = self.ctx.P; self.configure(bg=P["card"]); w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 60 or not self.s: return
        rows, (zlo, zhi) = self._norm()
        if rows is None: self.create_text(w / 2, h / 2, text="nothing to draw: the formula is not defined here", fill=P["muted"], font=self.ctx.f_body); return
        ca, sa, ce, se = math.cos(math.radians(self.az)), math.sin(math.radians(self.az)), math.cos(math.radians(self.el)), math.sin(math.radians(self.el)); S = min(w, h * 1.25) * 0.33 * self.zoomf; cx, cy = w / 2, h / 2 + 6
        def proj(p):
            X = p[0] * ca - p[1] * sa; Y = p[0] * sa + p[1] * ca; z = p[2]
            return cx + X * S, cy - (z * ce - Y * se) * S, Y * ce + z * se          # screen x, screen y, depth (bigger = farther)
        zb = 0.75 if not self.s.equal else 1.0; box = [(x, y, z) for z in (-zb, zb) for y in (-1, 1) for x in (-1, 1)]; edge = mix(P["card"], P["text"], .28)
        for a, b in ((0, 1), (1, 3), (3, 2), (2, 0), (4, 5), (5, 7), (7, 6), (6, 4), (0, 4), (1, 5), (2, 6), (3, 7)):
            pa, pb = proj(box[a]), proj(box[b]); self.create_line(pa[0], pa[1], pb[0], pb[1], fill=edge)
        quads, dark = [], P["card"] if sum(int(P["card"][i:i + 2], 16) for i in (1, 3, 5)) < 384 else "#000000"
        pr = [[proj(p) if p else None for p in row] for row in rows]; zr = max(zhi - zlo, 1e-12)
        for j in range(len(pr) - 1):
            for i in range(len(pr[j]) - 1):
                q = (pr[j][i], pr[j][i + 1], pr[j + 1][i + 1], pr[j + 1][i])
                if any(v is None for v in q): continue
                zz = (self.s.grid[j][i][2] + self.s.grid[j][i + 1][2] + self.s.grid[j + 1][i + 1][2] + self.s.grid[j + 1][i][2]) / 4
                ax, ay = q[2][0] - q[0][0], q[2][1] - q[0][1]; bx, by = q[3][0] - q[1][0], q[3][1] - q[1][1]; area = abs(ax * by - ay * bx)       # how face-on the patch is (screen area)
                quads.append((sum(v[2] for v in q) / 4, q, (zz - zlo) / zr, area))
        quads.sort(key=lambda t: -t[0]); big = max((t[3] for t in quads), default=1) or 1; n = len(pr); line = n <= 41
        for d, q, t, area in quads:
            col = mix(cmap(t), "#000000", 0.28 * (1 - min(1.0, area / big * 1.6)) + 0.02); self.create_polygon(*[c for v in q for c in v[:2]], fill=col, outline=mix(col, dark, .35) if line else col, width=1)
        for (x, y, z, c) in self.s.marks:
            m, sc, _, _ = self._scale; p = proj(((x - m[0]) / sc[0], (y - m[1]) / sc[1], (z - m[2]) / sc[2])); self.create_oval(p[0] - 6, p[1] - 6, p[0] + 6, p[1] + 6, fill=c, outline=P["card"], width=2)
        m, sc, lo, hi = self._scale; f = self.ctx.f_small; nx, ny, nz = self.s.names
        for name, p, a, b in ((nx, (1.12, -1, -zb), lo[0], hi[0]), (ny, (-1, 1.12, -zb), lo[1], hi[1]), (nz, (-1.08, -1.08, zb + .1), lo[2], hi[2])):
            q = proj(p); self.create_text(q[0], q[1], text=f"{name}", fill=P["text"], font=f)
        self.create_text(10, h - 8, anchor="sw", fill=P["muted"], font=f, text=f"{nx}: {lo[0]:.3g} … {hi[0]:.3g}   {ny}: {lo[1]:.3g} … {hi[1]:.3g}   {nz}: {lo[2]:.3g} … {hi[2]:.3g}")
        self.create_text(w - 10, 10, anchor="ne", fill=P["muted"], font=f, text="drag to turn · wheel to zoom · double-click to reset")

    def svg(self): return canvas_svg(self)
