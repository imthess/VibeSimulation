"""Geometry and algebra: the unit circle, parametric and polar curves, matrices as transformations, systems of linear equations."""
import math

from vibesimulation.workspaces.maths.core import linalg as L
from vibesimulation.workspaces.maths.core.scene import Result, Scene
from vibesimulation.workspaces.maths.topics.base import Field, Slider, Topic

TAU = math.tau


def unit_circle(v):
    deg = v.num("deg"); th = math.radians(deg); c, s = math.cos(th), math.sin(th); X0 = 1.7
    def build(view):
        sc = Scene(); sc.line([(math.cos(t * TAU / 200), math.sin(t * TAU / 200)) for t in range(201)], "muted", 2)
        sc.line([(X0 + t * TAU / 200, math.sin(t * TAU / 200)) for t in range(201)], "c2", 2); sc.line([(X0 + t * TAU / 200, math.cos(t * TAU / 200)) for t in range(201)], "c1", 2)
        a = th % TAU; sc.arrow(0, 0, c, s, "text", 2); sc.line([(c, 0), (c, s)], "c2", 3); sc.line([(0, 0), (c, 0)], "c1", 3); sc.dots([(c, s)], "c4", 6)
        sc.line([(c, s), (X0 + a, s)], "c2", 1, (3, 3)); sc.dots([(X0 + a, s)], "c2", 5); sc.dots([(X0 + a, c)], "c1", 5); sc.vline(X0 + a)
        sc.text(c / 2, -0.05, f"cos = {c:.3f}", "c1", "n"); sc.text(c + 0.05, s / 2, f"sin = {s:.3f}", "c2", "w")
        for k, name in ((0, "0"), (1, "π/2"), (2, "π"), (3, "3π/2"), (4, "2π")): sc.text(X0 + k * math.pi / 2, -1.12, name, "muted", "n")
        return sc
    q = int((deg % 360) // 90) + 1; t = math.tan(th) if abs(c) > 1e-12 else math.inf
    txt = (f"Angle θ = {deg:g}°  =  {th:.5g} radians  (quadrant {q})\n\ncos θ = {c:.6f}   (the x-coordinate of the yellow point)\nsin θ = {s:.6f}   (the y-coordinate)\ntan θ = " + (f"{t:.6f}" if math.isfinite(t) and abs(t) < 1e9 else "undefined (the line is straight up)") +
           f"\n\ncos² + sin² = {c * c + s * s:.6f}  — always 1, because the point stays on a circle of radius 1.\nOn the right, the same heights unrolled into waves: red = sin, blue = cos. One full turn (360° = 2π) is one full wave.")
    return Result(build, (-1.5, X0 + TAU + 0.3, -1.4, 1.4), txt, [("sin θ", "c2"), ("cos θ", "c1")], equal=True, title="Unit circle")


def _trace(pts, p, sc):
    k = max(1, round(len(pts) * p)); sc.line(pts, "muted", 1); sc.line(pts[:k], "c1", 3); sc.dots([pts[k - 1]], "c2", 6)


def _bounds(pts):
    xs = [x for x, _ in pts if math.isfinite(x)]; ys = [y for _, y in pts if math.isfinite(y)]
    if not xs or not ys: return (-1, 1, -1, 1)
    px, py = (max(xs) - min(xs)) * .1 or 1, (max(ys) - min(ys)) * .1 or 1
    return (min(xs) - px, max(xs) + px, min(ys) - py, max(ys) + py)


def parametric(v):
    fx, fy = v.formula("fx", ("t",)), v.formula("fy", ("t",)); t0, t1 = v.num("t0"), v.num("t1"); p = max(0.01, min(1, v.num("p")))
    if t1 <= t0: raise ValueError("t to must be larger than t from")
    pts = [(fx(t0 + (t1 - t0) * i / 1500), fy(t0 + (t1 - t0) * i / 1500)) for i in range(1501)]; ts = t0 + (t1 - t0) * p
    def build(view): sc = Scene(); _trace(pts, p, sc); sc.text(*pts[max(0, round(len(pts) * p) - 1)], f"  t = {ts:.3g}", "text", "w"); return sc
    return Result(build, _bounds(pts), f"x(t) = {fx.text}\ny(t) = {fy.text}\n\nAs t runs from {t0:g} to {t1:g} the point (x(t), y(t)) draws the curve. Slide ‘trace’ to follow it step by step.\nNow at t = {ts:.4g}:  x = {fx(ts):.5g},  y = {fy(ts):.5g}", equal=True, title="Parametric curve")


def polar(v):
    r = v.formula("r", ("t",), alias="theta"); t0, t1 = v.num("t0"), v.num("t1"); p = max(0.01, min(1, v.num("p")))
    if t1 <= t0: raise ValueError("θ to must be larger than θ from")
    pts = []
    for i in range(1501):
        t = t0 + (t1 - t0) * i / 1500; rr = r(t); pts.append((rr * math.cos(t), rr * math.sin(t)) if math.isfinite(rr) else (math.nan, math.nan))
    ts = t0 + (t1 - t0) * p; R = max([abs(x) for x, _ in pts if math.isfinite(x)] + [abs(y) for _, y in pts if math.isfinite(y)] + [1])
    def build(view):
        sc = Scene()
        for k in range(1, 6): sc.line([(k * R / 4 * math.cos(a * TAU / 120), k * R / 4 * math.sin(a * TAU / 120)) for a in range(121)], "border", 1)
        _trace(pts, p, sc); return sc
    return Result(build, (-R * 1.2, R * 1.2, -R * 1.2, R * 1.2), f"r(θ) = {r.text}\n\nA point at angle θ and distance r(θ) from the centre. Rings are drawn at equal distances.\nNow at θ = {ts:.4g} rad ({math.degrees(ts):.4g}°):  r = {r(ts):.5g}", equal=True, title="Polar curve")


def matrix_map(v):
    M = L.parse_matrix(v.text("m"))
    if len(M) != 2 or len(M[0]) != 2: raise ValueError("this picture needs a 2 × 2 matrix, e.g.  2 1; 1 2")
    (a, b), (c, d) = [[float(x) for x in r] for r in M]; k = max(0.0, min(1.0, v.num("k")))
    A, B, C, D = 1 + k * (a - 1), k * b, k * c, 1 + k * (d - 1)                      # slide from the identity (k = 0) to the full matrix (k = 1)
    ap = lambda x, y: (A * x + B * y, C * x + D * y); lam, vecs = L.eigen2(a, b, c, d); N = 5
    def build(view):
        sc = Scene()
        for i in range(-N, N + 1): sc.line([(i, -N), (i, N)], "border", 1); sc.line([(-N, i), (N, i)], "border", 1)
        for i in range(-N, N + 1): sc.line([ap(i, -N), ap(i, N)], "c1" if i else "text", 1 if i else 2); sc.line([ap(-N, i), ap(N, i)], "c3" if i else "text", 1 if i else 2)
        sq = [ap(0, 0), ap(1, 0), ap(1, 1), ap(0, 1)]; sc.fill(sq, "c4"); sc.arrow(0, 0, *ap(1, 0), "c2", 3); sc.arrow(0, 0, *ap(0, 1), "c5", 3)
        for l, (ex, ey) in zip(lam if vecs else [], vecs): sc.line([(-9 * ex, -9 * ey), (9 * ex, 9 * ey)], "c6", 2, (6, 4))
        return sc
    kind = ("two real eigenvalues " + ", ".join(f"{l:.4g}" for l in lam) if vecs else f"complex eigenvalues {lam[0]:.4g} and {lam[1]:.4g}: every vector turns (a rotation-like map)")
    inv = ("Inverse matrix:\n" + L.show(_inv(M)) if L.det(M) != 0 else "Determinant is 0: the plane is squashed onto a line, so there is no inverse.")
    txt = (f"Matrix  [[{a:g}, {b:g}], [{c:g}, {d:g}]]   shown at {k * 100:.0f}% of the way from ‘do nothing’ to the full matrix.\n\nDeterminant = {L.fmt(L.det(M))}  → areas are multiplied by {abs(float(L.det(M))):.4g}" + (" and the picture is flipped (mirror image)." if float(L.det(M)) < 0 else ".") +
           f"\nTrace = {a + d:g};  {kind}\nRed arrow = where (1,0) goes, purple = where (0,1) goes, yellow = the unit square. Grey dashed lines = eigen-directions: vectors on them only get stretched.\n\n{inv}")
    return Result(build, (-6, 6, -4.2, 4.2), txt, [("x-lines", "c1"), ("y-lines", "c3"), ("unit square", "c4")], equal=True, title="Matrix as a transformation")


def _inv(M):
    (a, b), (c, d) = M; dt = a * d - b * c; return [[d / dt, -b / dt], [-c / dt, a / dt]]


def linear(v):
    aug = L.parse_matrix(v.text("m")); n = len(aug[0]) - 1
    if n < 2 or n > 4: raise ValueError("write each equation as its coefficients and then the right-hand side, e.g.  2 1 5; 1 -1 1   means 2x + y = 5 and x − y = 1")
    if len(aug) < 1: raise ValueError("no equations")
    names = "xyzw"[:n]; res, red, steps = L.solve(aug)
    eqs = "\n".join("   " + " ".join(f"{L.fmt(c):>5}{names[j]}" for j, c in enumerate(r[:-1])) + f" = {L.fmt(r[-1])}" for r in aug)
    if res[0] == "unique": ans = "Exactly one solution:  " + ",  ".join(f"{nm} = {L.fmt(x)}" for nm, x in zip(names, res[1]))
    elif res[0] == "none": ans = "No solution: the equations contradict each other (parallel lines / planes that never meet)."
    else: ans = f"Infinitely many solutions ({res[1]} free variable{'s' if res[1] != 1 else ''}): the equations describe the same line / plane."
    txt = f"The equations (coefficients, then = right side):\n{eqs}\n\nElimination steps:\n" + ("\n".join(f"   {i + 1}. {s}" for i, s in enumerate(steps)) or "   (already reduced)") + f"\n\nReduced form:\n{L.show(red)}\n\n{ans}"
    def build(view):
        sc = Scene()
        if n != 2: sc.text((view[0] + view[1]) / 2, (view[2] + view[3]) / 2, f"{n} unknowns: no flat picture, see the steps below", "muted", "center"); return sc
        for i, r in enumerate(aug):
            a, b, c = (float(x) for x in r)
            if b != 0: sc.line([(view[0], (c - a * view[0]) / b), (view[1], (c - a * view[1]) / b)], f"c{i % 6 + 1}", 3)
            elif a != 0: sc.line([(c / a, view[2]), (c / a, view[3])], f"c{i % 6 + 1}", 3)
        if res[0] == "unique": x, y = (float(q) for q in res[1]); sc.dots([(x, y)], "c4", 7); sc.text(x, y, f"  ({x:.4g}, {y:.4g})", "text", "sw")
        return sc
    view = (-6, 6, -4, 4)
    if res[0] == "unique" and n == 2: x, y = (float(q) for q in res[1]); r = max(4, abs(x) * 1.5, abs(y) * 1.5); view = (x - r * 1.4, x + r * 1.4, y - r, y + r)
    return Result(build, view, txt, [(f"equation {i + 1}", f"c{i % 6 + 1}") for i in range(len(aug) if n == 2 else 0)], title="Linear equations")


TOPICS = [
    Topic("circle", "Geometry & algebra", "Unit circle & trig waves", "Sine and cosine are the height and width of a point going round a circle. Turn the angle and watch the waves appear.",
          [Field("deg", "angle θ (degrees)", "40", width=7)], unit_circle, Slider("deg", 0, 360, "angle θ"), [("30°", dict(deg="30")), ("45°", dict(deg="45")), ("90°", dict(deg="90")), ("210°", dict(deg="210"))], play=True),
    Topic("param", "Geometry & algebra", "Parametric curves", "x and y both depend on a third variable t, like a drawing pen moving over time.",
          [Field("fx", "x(t) =", "cos(3t)", width=22), Field("fy", "y(t) =", "sin(2t)", width=22), Field("t0", "t from", "0", width=6), Field("t1", "to", "2pi", width=6), Field("p", "trace", "1", "hidden")],
          parametric, Slider("p", 0, 1, "trace"), [("Lissajous", dict(fx="cos(3t)", fy="sin(2t)", t0="0", t1="2pi")), ("Heart", dict(fx="16*sin(t)^3", fy="13cos(t) - 5cos(2t) - 2cos(3t) - cos(4t)", t0="0", t1="2pi")), ("Spiral", dict(fx="t*cos(t)", fy="t*sin(t)", t0="0", t1="6pi")),
                                              ("Cycloid", dict(fx="t - sin(t)", fy="1 - cos(t)", t0="0", t1="4pi")), ("Circle", dict(fx="cos(t)", fy="sin(t)", t0="0", t1="2pi"))], play=True),
    Topic("polar", "Geometry & algebra", "Polar curves", "Describe a curve by its distance r from the centre at each angle θ. Roses, hearts and spirals are simple formulas here.",
          [Field("r", "r(θ) =", "cos(4t)", width=22), Field("t0", "θ from", "0", width=6), Field("t1", "to", "2pi", width=6), Field("p", "trace", "1", "hidden")], polar, Slider("p", 0, 1, "trace"),
          [("Four-petal rose (write θ as t)", dict(r="cos(2t)", t0="0", t1="2pi")), ("Eight-petal rose", dict(r="cos(4t)", t0="0", t1="2pi")), ("Cardioid", dict(r="1 - sin(t)", t0="0", t1="2pi")), ("Spiral", dict(r="t/3", t0="0", t1="8pi")), ("Limaçon", dict(r="1 + 2cos(t)", t0="0", t1="2pi"))], play=True),
    Topic("matrix", "Geometry & algebra", "Matrix as a transformation", "A 2×2 matrix moves the whole plane. See what it does to the grid and the unit square, its determinant and its eigen-directions.",
          [Field("m", "matrix (rows split by ;)", "2 1; 1 2", width=18), Field("k", "strength", "1", "hidden")], matrix_map, Slider("k", 0, 1, "strength"),
          [("Stretch and shear", dict(m="2 1; 1 2")), ("Rotation 90°", dict(m="0 -1; 1 0")), ("Shear", dict(m="1 1; 0 1")), ("Mirror", dict(m="1 0; 0 -1")), ("Squash (det 0)", dict(m="1 2; 2 4"))], play=True),
    Topic("linear", "Geometry & algebra", "Linear equations", "Solve equations like 2x + y = 5 by elimination, with every step shown. Two unknowns are drawn as lines meeting at the answer.",
          [Field("m", "rows: coefficients then right side", "2 1 5; 1 -1 1", width=26)], linear, None,
          [("Meet at a point", dict(m="2 1 5; 1 -1 1")), ("Parallel (no solution)", dict(m="1 1 2; 2 2 7")), ("Same line", dict(m="1 1 2; 2 2 4")), ("Three unknowns", dict(m="1 1 1 6; 0 2 5 -4; 2 5 -1 27")), ("Three lines", dict(m="1 1 3; 1 -1 1; 2 1 5"))]),
]
