"""Series and differential equations: Taylor polynomials, Fourier sums, slope fields."""
import math

from vibesimulation.workspaces.maths.core import calculus as C
from vibesimulation.workspaces.maths.core import ode
from vibesimulation.workspaces.maths.core.scene import Result, Scene, curve, fit_view
from vibesimulation.workspaces.maths.topics.base import Field, Slider, Topic


def taylor(v):
    f = v.formula("f"); x0 = v.num("x0"); deg = v.int("deg", 0, 20)
    co = C.taylor(f, x0, deg)
    if co is None: raise ValueError("f cannot be expanded at that centre (not defined or not smooth there): try another x₀")
    p = C.poly(co, x0); R = 6.5
    view0 = (x0 - R, x0 + R, *fit_view([y for _, y in curve(f, x0 - R, x0 + R, 200)], pad=.3, lo=-1e3, hi=1e3))
    def build(view):
        s = Scene(); s.line(curve(f, view[0], view[1]), "c1", 3); s.line(curve(p, view[0], view[1]), "c2", 2); s.dots([(x0, f(x0))], "c4", 6); return s
    errs = "\n".join(f"   x = {x0 + d:+.3g}:  f = {f(x0 + d):.6g}   polynomial = {p(x0 + d):.6g}   error {abs(f(x0 + d) - p(x0 + d)):.2e}" for d in (0.1, 0.5, 1, 2))
    txt = (f"Taylor polynomial of degree {deg} for f(x) = {f.text} around x₀ = {x0:g}:\n\n   p(x) = {C.poly_text(co, x0)}\n\nNear x₀ the red curve hugs the blue one; further away it breaks free. Add degrees and the match stretches further out.\n\n{errs}")
    return Result(build, view0, txt, [("f(x)", "c1"), (f"degree {deg}", "c2")], title="Taylor polynomial")


def _wave(kind, n):
    if kind == "Square": return (lambda x: 1.0 if math.sin(x) >= 0 else -1.0), [(2 * k + 1, 4 / (math.pi * (2 * k + 1)), "sin") for k in range(n)]
    if kind == "Sawtooth": return (lambda x: ((x + math.pi) % math.tau - math.pi) / math.pi), [(k, 2 * (-1) ** (k + 1) / (math.pi * k), "sin") for k in range(1, n + 1)]
    return (lambda x: (2 / math.pi) * math.asin(math.sin(x))), [(2 * k + 1, 8 * (-1) ** k / (math.pi ** 2 * (2 * k + 1) ** 2), "sin") for k in range(n)]


def fourier(v):
    kind = v.choice("kind"); n = v.int("n", 1, 60); target, terms = _wave(kind, n)
    part = lambda x: sum(c * math.sin(k * x) for k, c, _ in terms)
    def build(view):
        s = Scene(); s.line(curve(target, view[0], view[1], 900), "muted", 2); s.line(curve(part, view[0], view[1], 900), "c2", 2)
        s.line(curve(lambda x: terms[-1][1] * math.sin(terms[-1][0] * x), view[0], view[1], 900), "c3", 1, (4, 3)); return s
    rows = "\n".join(f"   + {c:+.4f} sin({k}x)" for k, c, _ in terms[:8]) + ("\n   …" if len(terms) > 8 else "")
    gibbs = "\nNotice the overshoot at each jump that never goes away however many terms you add (the Gibbs phenomenon: about 9% of the jump)." if kind != "Triangle" else "\nThe triangle has no jumps, so it is matched very quickly (its coefficients fall off like 1/k²)."
    txt = f"{kind} wave as a sum of {n} sine wave{'s' if n != 1 else ''} (Fourier series):\n{rows}\n\nGrey = the wave we want, red = the sum so far, green dashed = the newest sine added.{gibbs}"
    return Result(build, (-2 * math.pi, 2 * math.pi, -1.6, 1.6), txt, [(kind, "muted"), ("sum", "c2"), ("last term", "c3")], title="Fourier series")


def slope_field(v):
    f = v.formula("f", ("x", "y")); x0, y0, x1 = v.num("x0"), v.num("y0"), v.num("x1"); n = v.int("n", 1, 400); method = v.choice("method")
    if x1 == x0: raise ValueError("x end must differ from x start")
    fn = lambda x, y: f(x, y); ref = ode.rk4(fn, x0, y0, x1, 600); eul = ode.euler(fn, x0, y0, x1, n); span = abs(x1 - x0)
    view0 = (min(x0, x1) - span * .15 - 1, max(x0, x1) + span * .15 + 1, y0 - max(3, span), y0 + max(3, span))
    def build(view):
        s = Scene(); gx, gy = 26, 18
        for i in range(gx):
            for j in range(gy):
                x = view[0] + (view[1] - view[0]) * (i + .5) / gx; y = view[2] + (view[3] - view[2]) * (j + .5) / gy; m = fn(x, y)
                if not math.isfinite(m): continue
                a = math.atan(m * (view[3] - view[2]) / (view[1] - view[0]) * 0.7); dx, dy = math.cos(a), math.sin(a); L = .38 * (view[1] - view[0]) / gx
                s.segs([((x - dx * L, y - dy * L * (view[3] - view[2]) / (view[1] - view[0]) * gx / gy * 1.0), (x + dx * L, y + dy * L * (view[3] - view[2]) / (view[1] - view[0]) * gx / gy * 1.0))], "border", 2)
        back = ode.rk4(fn, x0, y0, view[0], 400) if view[0] < x0 else []; fwd = ode.rk4(fn, x0, y0, view[1], 400) if view[1] > x0 else []
        if method in ("RK4 (accurate)", "Both"): s.line(back[::-1] + fwd, "c1", 3)
        if method in ("Euler (simple)", "Both"): s.line(eul, "c2", 2, None if method != "Both" else (6, 3)); s.dots(eul if n <= 60 else [], "c2", 3)
        s.dots([(x0, y0)], "c4", 6); return s
    yr, ye = ref[-1][1], eul[-1][1] if eul else math.nan
    txt = (f"dy/dx = {f.text}\nEvery little dash is the slope the equation gives at that point. A solution is a curve that follows the dashes.\n\nStart: y({x0:g}) = {y0:g}\nAt x = {x1:g}:  RK4 (accurate) gives y = {yr:.6g};  Euler with {n} steps gives y = {ye:.6g}  (off by {abs(ye - yr):.3g}).\n"
           "Euler walks along the slope in straight steps, so it drifts; RK4 samples the slope four times per step and stays very close. Raise the steps and Euler improves slowly.")
    return Result(build, view0, txt, [("RK4", "c1"), ("Euler", "c2"), ("start", "c4")], title="Differential equation")


TOPICS = [
    Topic("taylor", "Series & equations", "Taylor polynomials", "Approximate any smooth function by a polynomial. Raise the degree and the fit stretches further from the centre.",
          [Field("f", "f(x) =", "sin(x)", width=20), Field("x0", "centre x₀", "0", width=6), Field("deg", "degree", "3", width=5)], taylor, Slider("deg", 0, 15, "degree", True),
          [("sin x", dict(f="sin(x)", x0="0", deg="3")), ("eˣ", dict(f="exp(x)", x0="0", deg="4")), ("cos x", dict(f="cos(x)", x0="0", deg="6")), ("ln(1 + x)", dict(f="ln(1+x)", x0="0", deg="5")), ("1/(1 − x)", dict(f="1/(1-x)", x0="0", deg="6"))], play=True),
    Topic("fourier", "Series & equations", "Fourier series", "Build a sharp-cornered wave out of smooth sine waves, one at a time.",
          [Field("kind", "wave", "Square", "choice", ("Square", "Sawtooth", "Triangle"), width=10), Field("n", "sine waves", "5", width=5)], fourier, Slider("n", 1, 40, "sine waves", True),
          [("Square, 5", dict(kind="Square", n="5")), ("Sawtooth, 10", dict(kind="Sawtooth", n="10")), ("Triangle, 3", dict(kind="Triangle", n="3"))], play=True),
    Topic("ode", "Series & equations", "Differential equations", "dy/dx = f(x, y) tells the slope everywhere. Follow the slopes from a starting point: Euler's steps against the accurate RK4 path.",
          [Field("f", "dy/dx =", "x - y", width=20), Field("x0", "start x", "0", width=5), Field("y0", "start y", "1", width=5), Field("x1", "end x", "4", width=5), Field("n", "Euler steps", "8", width=5), Field("method", "show", "Both", "choice", ("Both", "RK4 (accurate)", "Euler (simple)"), width=14)],
          slope_field, Slider("n", 1, 60, "Euler steps", True),
          [("x − y", dict(f="x - y", x0="0", y0="1", x1="4")), ("Growth y' = y", dict(f="y", x0="0", y0="1", x1="3")), ("Logistic", dict(f="y*(1-y)", x0="0", y0="0.1", x1="8")), ("Oscillating", dict(f="sin(x) - y/3", x0="0", y0="0", x1="10")), ("Saddle", dict(f="x*y", x0="-2", y0="0.2", x1="2"))]),
]
