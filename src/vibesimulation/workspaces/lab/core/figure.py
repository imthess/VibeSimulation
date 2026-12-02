"""Figures made by plot(), bar(), surf() ... : a model (figures, axes, series) that the Lab page draws with the shared Plot and Surface3D widgets.
Nothing here touches Tk, so a script running in a worker thread can build figures safely; the page redraws when `version` changes."""
import math

from vibesimulation.workspaces.maths.core.contour import segments
from vibesimulation.workspaces.maths.core.scene import Result, Scene, Surface

from .interp import REG
from .ops import as_mat
from .values import Cell, LabError, Mat

COLORS = {"b": "c1", "r": "c2", "g": "c3", "y": "c4", "m": "c5", "k": "text", "c": "c3", "w": "muted"}
DASHES = {"-": None, "--": (6, 4), ":": (2, 3), "-.": (6, 3, 2, 3)}
MARKERS = "o+*.xsd^v<>ph"
NAMED = {"red": "c2", "blue": "c1", "green": "c3", "yellow": "c4", "magenta": "c5", "black": "text", "cyan": "c3", "gray": "muted", "grey": "muted", "orange": "c4", "purple": "c5"}


class Axes:
    def __init__(self):
        self.series, self.title, self.xlabel, self.ylabel, self.legend, self.grid, self.xlim, self.ylim = [], "", "", "", None, False, None, None
        self.hold, self.equal, self.texts, self.zlabel = False, False, [], ""

    def next_color(self): return f"c{len(self.series) % 6 + 1}"


class Figure:
    def __init__(self, number): self.number, self.rows, self.cols, self.axes, self.cur, self.suptitle, self.name = number, 1, 1, {}, 0, "", f"Figure {number}"
    def current(self):
        if self.cur not in self.axes: self.axes[self.cur] = Axes()
        return self.axes[self.cur]


class FigureSet:
    def __init__(self): self.figs, self.cur, self.version = {}, None, 0
    def touch(self): self.version += 1
    def fig(self, new=False):
        if self.cur is None or new or self.cur not in self.figs:
            n = self.cur if (self.cur and self.cur not in self.figs) else (max(self.figs) + 1 if self.figs else 1) if new or self.cur is None else self.cur
            self.figs[n] = Figure(n); self.cur = n
        return self.figs[self.cur]
    def select(self, n):
        n = int(n)
        if n not in self.figs: self.figs[n] = Figure(n)
        self.cur = n; self.touch(); return self.figs[n]
    def ax(self): return self.fig().current()
    def close(self, which=None):
        if which in (None, "all") or which == "all": self.figs.clear(); self.cur = None
        elif isinstance(which, Mat): self.figs.pop(int(which.d[0]), None); self.cur = max(self.figs) if self.figs else None
        else: self.figs.clear(); self.cur = None
        self.touch()


# ---------- turning an Axes into something the widgets draw
def nums(v): return [x.real if isinstance(x, complex) else x for x in as_mat(v).d]


def bounds(ax):
    xs, ys = [], []
    for s in ax.series:
        k = s["kind"]
        if k in ("line", "scatter", "stem", "area", "bar"):
            xs += [x for x in s["x"] if math.isfinite(x)]; ys += [y for y in s["y"] if math.isfinite(y)]
            if k in ("bar", "stem", "area"): ys.append(0.0)
            if k == "bar": w = s["width"]; xs += [min(s["x"]) - w / 2, max(s["x"]) + w / 2] if s["x"] else []
        elif k == "contour": xs += s["xs"]; ys += s["ys"]
        elif k == "quiver":
            xs += s["x"]; ys += s["y"]
            xs += [a + b * s["scale"] for a, b in zip(s["x"], s["u"])]; ys += [a + b * s["scale"] for a, b in zip(s["y"], s["v"])]
    for (x, y, t, c) in ax.texts: xs.append(x); ys.append(y)
    return xs, ys


def span(vals, lo, hi, pad=0.06):
    vals = [v for v in vals if math.isfinite(v)]
    if not vals: return (-1.0, 1.0)
    a, b = min(vals), max(vals)
    if a == b: a, b = a - 1, b + 1
    p = (b - a) * pad; return (a - p, b + p)


def axes_result(ax):
    surf = next((s for s in ax.series if s["kind"] == "surf"), None)
    if surf:
        grid = surf["grid"]
        r = Result(lambda view: Scene(), (-1, 1, -1, 1), title=ax.title, surface=Surface(grid, names=(ax.xlabel or "x", ax.ylabel or "y", ax.zlabel or "z")))
        r.show_title, r.xlabel, r.ylabel = True, ax.xlabel, ax.ylabel; return r
    xs, ys = bounds(ax); x0, x1 = ax.xlim or span(xs, 0, 0); y0, y1 = ax.ylim or span(ys, 0, 0)
    legend = [(s["label"], s["color"]) for s in ax.series if s.get("label") and s["kind"] in ("line", "scatter", "bar", "stem", "area")] if ax.legend is not False and ax.legend is not None else []
    if ax.legend is True: legend = [(s.get("label") or f"data{k + 1}", s["color"]) for k, s in enumerate(ax.series) if s["kind"] in ("line", "scatter", "bar", "stem", "area")]
    series = list(ax.series); texts = list(ax.texts); grid_on = ax.grid

    def build(view):
        sc = Scene()
        if grid_on: pass
        for s in series:
            k, col = s["kind"], s["color"]
            if k == "line":
                pts = list(zip(s["x"], s["y"]))
                if len(pts) >= 2 and s["width"] > 0 and s["linestyle"] != "none": sc.line(pts, col, s["width"], s["dash"])
                if s["marker"] and s["marker"] != ".": sc.dots(pts, col, 3)
                elif s["marker"] == ".": sc.dots(pts, col, 2)
                if len(pts) == 1: sc.dots(pts, col, 4)
            elif k == "scatter": sc.dots(list(zip(s["x"], s["y"])), col, s["size"])
            elif k == "bar":
                w = s["width"]
                for x, y in zip(s["x"], s["y"]): sc.rect(x - w / 2, 0, x + w / 2, y, col, col)
            elif k == "stem":
                for x, y in zip(s["x"], s["y"]): sc.line([(x, 0), (x, y)], col, 1); sc.dots([(x, y)], col, 4)
            elif k == "area":
                pts = list(zip(s["x"], s["y"])); sc.fill([(pts[0][0], 0)] + pts + [(pts[-1][0], 0)], col).line(pts, col, 2)
            elif k == "contour":
                for lev, c2 in s["levels"]: sc.segs(segments(s["vals"], s["xs"], s["ys"], lev), c2, 2)
            elif k == "quiver":
                for x, y, u, v in zip(s["x"], s["y"], s["u"], s["v"]): sc.arrow(x, y, x + u * s["scale"], y + v * s["scale"], col, 1)
            elif k == "hline": sc.hline(s["v"], col)
            elif k == "vline": sc.vline(s["v"], col)
        for (x, y, t, c) in texts: sc.text(x, y, t, "text", "sw")
        return sc
    r = Result(build, (x0, x1, y0, y1), legend=legend, equal=ax.equal, title=ax.title)
    r.show_title, r.xlabel, r.ylabel = True, ax.xlabel, ax.ylabel; return r


# ---------- plot builtins
def A(it): it.figs.touch(); return it.figs.ax()


def parse_style(spec):
    col, dash, marker, ls = None, None, None, "-"
    s = spec
    for d in ("--", "-.", ":", "-"):
        if d in s: ls, dash = d, DASHES[d]; s = s.replace(d, "", 1); break
    else: ls = "none" if any(c in MARKERS for c in s) else "-"
    for c in s:
        if c in COLORS and col is None: col = COLORS[c]
        elif c in MARKERS: marker = c
    return col, dash, marker, ls


def options(rest, d):
    """name/value pairs: 'LineWidth',2 'Color','r' 'DisplayName','x' 'LineStyle','--' 'Marker','o' 'MarkerSize',6"""
    k = 0
    while k + 1 < len(rest):
        n = rest[k]
        if not isinstance(n, str): k += 1; continue
        v = rest[k + 1]; low = n.lower()
        if low == "linewidth": d["width"] = float(as_mat(v).d[0])
        elif low == "color": d["color"] = COLORS.get(v, NAMED.get(v, d.get("color"))) if isinstance(v, str) else d.get("color")
        elif low == "displayname": d["label"] = v
        elif low == "linestyle": d["dash"] = DASHES.get(v); d["linestyle"] = "none" if v == "none" else "-"
        elif low == "marker": d["marker"] = None if v == "none" else v
        elif low == "markersize": d["size"] = float(as_mat(v).d[0])
        k += 2


def reg(*names):
    def deco(f):
        for n in names: REG[n] = f
        return f
    return deco


def take_series(args):
    """plot-style argument lists -> list of (x, y, style) with matrices split into columns"""
    out, k = [], 0; args = list(args)
    while k < len(args):
        a = args[k]
        if isinstance(a, str): break
        k += 1
        if k < len(args) and not isinstance(args[k], str):
            b = args[k]; k += 1; x, y = as_mat(a), as_mat(b)
        else: y = as_mat(a); x = None
        style = ""
        if k < len(args) and isinstance(args[k], str) and (len(args[k]) <= 4 and all(c in "-:.bgrcmykwo+*xsd^v<>ph" for c in args[k])): style = args[k]; k += 1
        if x is None: x = Mat.row([float(i + 1) for i in range(y.n if y.is_vector else y.r)])
        if y.is_vector or y.n == 1:
            if x.n != y.n: raise LabError(f"Vectors must be the same length ({x.n} vs {y.n}).")
            out.append((nums(x), nums(y), style))
        else:
            xs = x
            for j in range(y.c):
                col = y.d[j * y.r:(j + 1) * y.r]; xx = nums(xs) if xs.is_vector and xs.n == y.r else nums(Mat(xs.r, 1, xs.d[j * xs.r:(j + 1) * xs.r]) if xs.c == y.c else xs)
                out.append((xx, [v.real if isinstance(v, complex) else v for v in col], style))
    return out, args[k:]


def add_line(it, args, kind="line"):
    series, rest = take_series(args); ax = A(it)
    if not ax.hold: ax.series = [s for s in ax.series if s["kind"] in ("hline", "vline") and False]; ax.texts = []; ax.legend = None
    for x, y, style in series:
        col, dash, marker, ls = parse_style(style)
        d = {"kind": kind, "x": x, "y": y, "color": col or ax.next_color(), "dash": dash, "marker": marker, "linestyle": ls, "width": 2.0, "label": None, "size": 4.0}
        if kind == "scatter": d["size"] = 4.0
        options(rest, d); ax.series.append(d)
    it.figs.touch(); return None


@reg("plot")
def f_plot(it, a, n): return add_line(it, a)
@reg("scatter")
def f_scatter(it, a, n):
    x, y = nums(a[0]), nums(a[1]); ax = A(it)
    if not ax.hold: ax.series = []; ax.texts = []
    sz = 4.0
    if len(a) > 2 and isinstance(a[2], Mat) and a[2].n == 1: sz = max(2.0, min(10.0, math.sqrt(a[2].d[0]) / 2))
    d = {"kind": "scatter", "x": x, "y": y, "color": ax.next_color(), "size": sz, "label": None}
    col = next((v for v in a[2:] if isinstance(v, str) and v in COLORS), None)
    if col: d["color"] = COLORS[col]
    options(a[2:], d); ax.series.append(d); it.figs.touch()
@reg("stem")
def f_stem(it, a, n):
    s, rest = take_series(a); ax = A(it)
    if not ax.hold: ax.series = []
    for x, y, st in s: ax.series.append({"kind": "stem", "x": x, "y": y, "color": parse_style(st)[0] or ax.next_color(), "label": None})
    it.figs.touch()
@reg("bar")
def f_bar(it, a, n):
    ax = A(it)
    if not ax.hold: ax.series = []
    nums_ = [v for v in a if isinstance(v, Mat)]
    if len(nums_) >= 2 and nums_[0].n == nums_[1].n: x, y = nums(nums_[0]), nums(nums_[1])
    else: y = nums(nums_[0]); x = [float(i + 1) for i in range(len(y))]
    w = 0.8 * (min(abs(x[i + 1] - x[i]) for i in range(len(x) - 1)) if len(x) > 1 else 1.0)
    d = {"kind": "bar", "x": x, "y": y, "color": ax.next_color(), "width": w, "label": None}; options(a, d); ax.series.append(d); it.figs.touch()
@reg("area")
def f_area(it, a, n):
    s, _ = take_series(a); ax = A(it)
    if not ax.hold: ax.series = []
    for x, y, st in s: ax.series.append({"kind": "area", "x": x, "y": y, "color": ax.next_color(), "label": None})
    it.figs.touch()
@reg("hist", "histogram")
def f_hist(it, a, n):
    data = [v for v in nums(a[0]) if math.isfinite(v)]; k = 10; edges = None
    if len(a) > 1 and isinstance(a[1], Mat):
        if a[1].n == 1: k = int(a[1].d[0])
        else: edges = nums(a[1])
    lo, hi = (min(data), max(data)) if data else (0.0, 1.0)
    if lo == hi: lo, hi = lo - 0.5, hi + 0.5
    if edges is None: edges = [lo + (hi - lo) * i / k for i in range(k + 1)]
    counts = [0.0] * (len(edges) - 1)
    for v in data:
        for i in range(len(counts)):
            if edges[i] <= v < edges[i + 1] or (i == len(counts) - 1 and v == edges[i + 1]): counts[i] += 1; break
    ax = A(it)
    if not ax.hold: ax.series = []
    cx = [(edges[i] + edges[i + 1]) / 2 for i in range(len(counts))]; w = (edges[1] - edges[0]) if len(edges) > 1 else 1
    ax.series.append({"kind": "bar", "x": cx, "y": counts, "color": ax.next_color(), "width": w, "label": None}); it.figs.touch()
    if n > 0: return Mat.row(counts), Mat.row(cx)
@reg("xlabel")
def f_xlabel(it, a, n): A(it).xlabel = str(a[0]) if isinstance(a[0], str) else str(a[0]); it.figs.touch()
@reg("ylabel")
def f_ylabel(it, a, n): A(it).ylabel = str(a[0]); it.figs.touch()
@reg("zlabel")
def f_zlabel(it, a, n): A(it).zlabel = str(a[0]); it.figs.touch()
@reg("title")
def f_title(it, a, n): A(it).title = a[0] if isinstance(a[0], str) else str(a[0]); it.figs.touch()
@reg("sgtitle", "suptitle")
def f_sgtitle(it, a, n): it.figs.fig().suptitle = a[0]; it.figs.touch()
@reg("legend")
def f_legend(it, a, n):
    ax = A(it); labels = []
    for v in a:
        if isinstance(v, Cell): labels += [x for x in v.d if isinstance(x, str)]
        elif isinstance(v, str) and v.lower() not in ("off", "on", "best", "northeast", "northwest", "southeast", "southwest", "location", "northoutside", "eastoutside"): labels.append(v)
    if a and isinstance(a[0], str) and a[0] == "off": ax.legend = False; it.figs.touch(); return
    plotted = [s for s in ax.series if s["kind"] in ("line", "scatter", "bar", "stem", "area")]
    for s, lab in zip(plotted, labels): s["label"] = lab
    ax.legend = True; it.figs.touch()
@reg("grid")
def f_grid(it, a, n): ax = A(it); ax.grid = not (a and a[0] == "off") if a else not ax.grid
@reg("hold")
def f_hold(it, a, n): ax = A(it); ax.hold = (a[0] == "on") if a else not ax.hold
@reg("axis")
def f_axis(it, a, n):
    ax = A(it)
    if a and isinstance(a[0], str):
        ax.equal = a[0] in ("equal", "square", "image")
        if a[0] in ("tight", "auto", "normal"): ax.xlim = ax.ylim = None
    elif a and isinstance(a[0], Mat) and a[0].n >= 4: v = nums(a[0]); ax.xlim, ax.ylim = (v[0], v[1]), (v[2], v[3])
    it.figs.touch()
@reg("xlim")
def f_xlim(it, a, n):
    ax = A(it)
    if a and isinstance(a[0], Mat): v = nums(a[0]); ax.xlim = (v[0], v[1]); it.figs.touch()
    elif a: ax.xlim = None
@reg("ylim")
def f_ylim(it, a, n):
    ax = A(it)
    if a and isinstance(a[0], Mat): v = nums(a[0]); ax.ylim = (v[0], v[1]); it.figs.touch()
    elif a: ax.ylim = None
@reg("figure")
def f_figure(it, a, n):
    if a and isinstance(a[0], Mat): it.figs.select(a[0].d[0])
    else: it.figs.fig(new=True); it.figs.touch()
@reg("clf")
def f_clf(it, a, n): f = it.figs.fig(); f.axes.clear(); f.cur = 0; f.rows = f.cols = 1; it.figs.touch()
@reg("cla")
def f_cla(it, a, n): ax = it.figs.ax(); ax.series.clear(); ax.texts.clear(); it.figs.touch()
@reg("subplot")
def f_subplot(it, a, n):
    f = it.figs.fig()
    if len(a) == 1: v = int(a[0].d[0]); m, nn, k = v // 100, (v // 10) % 10, v % 10
    else: m, nn, k = int(a[0].d[0]), int(a[1].d[0]), int(a[2].d[0])
    if (m, nn) != (f.rows, f.cols): f.axes.clear(); f.rows, f.cols = m, nn
    f.cur = k - 1; f.current(); it.figs.touch()
@reg("tiledlayout")
def f_tiled(it, a, n):
    f = it.figs.fig(); f.axes.clear(); f.rows, f.cols = int(a[0].d[0]), int(a[1].d[0]); f.cur = -1; it.figs.touch()
@reg("nexttile")
def f_nexttile(it, a, n): f = it.figs.fig(); f.cur = (int(a[0].d[0]) - 1) if a and isinstance(a[0], Mat) else f.cur + 1; f.current(); it.figs.touch()
@reg("text")
def f_text(it, a, n): A(it).texts.append((float(a[0].d[0]), float(a[1].d[0]), str(a[2]), None))
@reg("yline")
def f_yline(it, a, n): A(it).series.append({"kind": "hline", "v": float(a[0].d[0]), "color": "muted"}); it.figs.touch()
@reg("xline")
def f_xline(it, a, n): A(it).series.append({"kind": "vline", "v": float(a[0].d[0]), "color": "muted"}); it.figs.touch()
@reg("colorbar", "colormap", "shading", "box", "saveas", "print", "set", "gca", "gcf", "view", "zlim", "axes", "lighting", "camlight")
def f_ignored(it, a, n): return None
@reg("fplot")
def f_fplot(it, a, n):
    f = a[0]; lim = nums(a[1]) if len(a) > 1 and isinstance(a[1], Mat) else [-5.0, 5.0]; N = 400
    xs = [lim[0] + (lim[1] - lim[0]) * i / N for i in range(N + 1)]; ys = []
    for x in xs:
        try: ys.append(float(as_mat(it.call1(f, Mat.scalar(x))).d[0].real))
        except (LabError, AttributeError, TypeError): ys.append(math.nan)
    return add_line(it, [Mat.row(xs), Mat.row(ys)] + [v for v in a[2:] if isinstance(v, str)])
@reg("quiver")
def f_quiver(it, a, n):
    X, Y, U, V = (nums(v) for v in a[:4]); sc = float(a[4].d[0]) if len(a) > 4 and isinstance(a[4], Mat) else 1.0
    if sc == 1.0:
        mx = max([math.hypot(u, v) for u, v in zip(U, V)] + [1e-12]); xs = sorted(set(X)); step = (xs[1] - xs[0]) if len(xs) > 1 else 1.0; sc = 0.8 * step / mx
    ax = A(it)
    if not ax.hold: ax.series = []
    ax.series.append({"kind": "quiver", "x": X, "y": Y, "u": U, "v": V, "scale": sc, "color": ax.next_color(), "label": None}); it.figs.touch()


def grid_from(a, need_levels=False):
    """(X, Y, Z) / (Z) arguments -> (xs, ys, rows of Z)"""
    ms = [v for v in a if isinstance(v, Mat)]
    if len(ms) >= 3: X, Y, Z = ms[0], ms[1], ms[2]
    else: Z = ms[0]; X = Mat.row([float(i + 1) for i in range(Z.c)]); Y = Mat.col([float(i + 1) for i in range(Z.r)])
    xs = [X.get(0, j) for j in range(X.c)] if X.r > 1 or X.c == Z.c and X.r == Z.r else nums(X)
    if X.r == Z.r and X.c == Z.c: xs = [X.get(0, j) for j in range(X.c)]; ys = [Y.get(i, 0) for i in range(Y.r)]
    else: xs, ys = nums(X), nums(Y)
    return X, Y, Z, xs, ys


@reg("contour", "contourf")
def f_contour(it, a, n):
    X, Y, Z, xs, ys = grid_from(a); vals = [[Z.get(i, j).real if isinstance(Z.get(i, j), complex) else Z.get(i, j) for j in range(Z.c)] for i in range(Z.r)]
    flat = [v for r in vals for v in r if math.isfinite(v)]; lo, hi = min(flat), max(flat)
    cnt = int([v for v in a[3:] if isinstance(v, Mat)][0].d[0]) if len(a) > 3 and isinstance(a[3], Mat) and a[3].n == 1 else 8
    levels = [lo + (hi - lo) * (k + 1) / (cnt + 1) for k in range(cnt)]
    ax = A(it); ax.series = []
    ax.series.append({"kind": "contour", "xs": xs, "ys": ys, "vals": vals, "levels": [(lv, f"c{(k % 6) + 1}") for k, lv in enumerate(levels)], "color": "c1", "label": None}); it.figs.touch()


@reg("surf", "mesh", "surfc", "meshc", "surface")
def f_surf(it, a, n):
    X, Y, Z, xs, ys = grid_from(a); ax = A(it); ax.series = []
    grid = [[(X.get(i, j) if X.r == Z.r and X.c == Z.c else xs[j], Y.get(i, j) if Y.r == Z.r and Y.c == Z.c else ys[i], (lambda v: v.real if isinstance(v, complex) else v)(Z.get(i, j))) for j in range(Z.c)] for i in range(Z.r)]
    ax.series.append({"kind": "surf", "grid": grid}); it.figs.touch()
