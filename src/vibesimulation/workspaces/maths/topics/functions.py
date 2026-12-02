"""Functions and calculus: plotter, derivative and tangent, area under a curve, Newton's method, the parabola."""
import math

from vibesimulation.workspaces.maths.core import calculus as C
from vibesimulation.workspaces.maths.core.scene import Result, Scene, curve, fit_view
from vibesimulation.workspaces.maths.topics.base import Field, Slider, Topic

PI2 = 2 * math.pi


def plotter(v):
    k = v.consts("a", "b", "c"); fs = [(n, v.formula(n, consts=k, optional=(n != "f"))) for n in ("f", "g", "h")]; fs = [(n, f) for n, f in fs if f]
    view0 = (-PI2, PI2, *fit_view([y for _, f in fs for _, y in curve(f, -PI2, PI2, 300)], lo=-1e4, hi=1e4))
    def build(view):
        s = Scene()
        for i, (n, f) in enumerate(fs): s.line(curve(f, view[0], view[1]), f"c{i + 1}")
        for i, (n, f) in enumerate(fs): s.dots([(r, 0) for r in C.roots(f, view[0], view[1])], f"c{i + 1}", 4)
        return s
    lines = []
    for n, f in fs:
        y0 = f(0); rts = C.roots(f, -20, 20)
        lines.append(f"{n}(x) = {f.text}\n   y-intercept: " + (f"{y0:.5g}" if C.finite(y0) else "none (not defined at 0)") + "\n   zeros in [-20, 20]: " + (", ".join(f"{r:.5g}" for r in rts[:10]) + (" …" if len(rts) > 10 else "") if rts else "none"))
    if len(fs) >= 2:
        d = lambda x: fs[0][1](x) - fs[1][1](x); cuts = C.roots(d, -20, 20)
        lines.append("f and g meet at x = " + (", ".join(f"{r:.5g}" for r in cuts[:8]) if cuts else "(nowhere between -20 and 20)"))
    return Result(build, view0, "\n\n".join(lines), [(f"{n}(x)", f"c{i + 1}") for i, (n, _) in enumerate(fs)], title="Functions")


def derivative(v):
    f = v.formula("f"); x0 = v.num("x0"); sym = True
    try: d1 = f.derivative(); d2 = d1.derivative()
    except Exception: sym = False; d1 = lambda x: C.slope(f, x); d2 = lambda x: C.slope(d1, x)
    y0, m = f(x0), d1(x0)
    if not (C.finite(y0) and C.finite(m)): raise ValueError(f"f is not defined (or not smooth) at x = {x0:g}")
    view0 = (x0 - 4, x0 + 4, *fit_view([y for _, y in curve(f, x0 - 4, x0 + 4, 200)] + [y for _, y in curve(d1, x0 - 4, x0 + 4, 200)], pad=.35, q=.12, lo=-1e4, hi=1e4))
    def build(view):
        s = Scene(); s.line(curve(f, view[0], view[1]), "c1"); s.line(curve(d1, view[0], view[1]), "c3", 2, (5, 3))
        s.line([(view[0], y0 + m * (view[0] - x0)), (view[1], y0 + m * (view[1] - x0))], "c2", 2); s.dots([(x0, y0)], "c2", 6); s.vline(x0)
        s.dots([(x, 0) for x, _, _ in C.extremes(f, d1, view[0], view[1])], "c4", 4); return s
    ex = C.extremes(f, d1, x0 - 20, x0 + 20)
    txt = (f"f(x)  = {f.text}\nf'(x) = {d1.text if sym else '(numerical slope)'}\nf''(x) = {d2.text if sym else '(numerical)'}\n\n"
           f"At x = {x0:.5g}:  f = {y0:.5g},  slope f' = {m:.5g}" + (f",  curvature f'' = {d2(x0):.5g} ({'bending up' if d2(x0) > 0 else 'bending down' if d2(x0) < 0 else 'straight here'})" if C.finite(d2(x0)) else "") +
           f"\nTangent line:  y = {m:.5g}·(x − {x0:.5g}) + {y0:.5g}\n\nTurning points (f' = 0, amber dots): " + ("; ".join(f"x = {x:.4g} ({k}, y = {y:.4g})" for x, y, k in ex[:8]) if ex else "none nearby") +
           "\nThe red line touches the blue curve with the same slope. The green dashed curve is the slope of the blue one at every x.")
    return Result(build, view0, txt, [("f(x)", "c1"), ("f'(x)", "c3"), ("tangent", "c2")], title="Derivative")


def integral(v):
    f = v.formula("f"); a, b = v.num("a"), v.num("b"); n = v.int("n", 1, 5000); mode = v.choice("method")
    if b <= a: raise ValueError("b must be larger than a")
    total, rects = C.riemann(f, a, b, n, {"Left": "left", "Right": "right", "Midpoint": "mid", "Trapezoid": "trap"}[mode]); exact = C.simpson(f, a, b)
    if not (C.finite(total) and C.finite(exact)): raise ValueError("f is not defined everywhere between a and b")
    view0 = (a - (b - a) * .15, b + (b - a) * .15, *fit_view([y for _, y in curve(f, a, b, 200)] + [0], lo=-1e4, hi=1e4))
    def build(view):
        s = Scene()
        if mode == "Trapezoid":
            for x0, x1, _ in rects: s.fill([(x0, 0), (x0, f(x0)), (x1, f(x1)), (x1, 0)], "c3")
        elif n <= 300:
            for x0, x1, h in rects: s.rect(x0, 0, x1, h, "c3", "c3")
        else: s.fill(curve(f, a, b, 300) + [(b, 0), (a, 0)], "c3")
        s.line(curve(f, view[0], view[1]), "c1", 3); s.vline(a); s.vline(b); return s
    err = total - exact
    txt = (f"∫ from {a:g} to {b:g} of f(x) dx,  f(x) = {f.text}\n\n{mode} sum with {n} piece{'s' if n != 1 else ''}:  {total:.8g}\nAccurate value (Simpson, 2000 pieces):  {exact:.8g}\nError of the sum:  {err:+.3g}  ({abs(err / exact) * 100:.3g}% of the area)" if exact else
           f"{mode} sum {total:.8g}, accurate value {exact:.8g}") + "\n\nSlide the number of pieces up: the sum closes in on the true area. Parts below the x-axis count as negative area."
    return Result(build, view0, txt, [("f(x)", "c1"), (f"{mode} sum", "c3")], title="Area under a curve")


def newton(v):
    f = v.formula("f"); x0 = v.num("x0"); steps = v.int("steps", 1, 30)
    try: df = f.derivative()
    except Exception: df = lambda x: C.slope(f, x)
    xs = C.newton(f, df, x0, steps)
    if len(xs) < 2: raise ValueError("the slope is zero (or undefined) at the starting guess: choose another x₀")
    root = xs[-1]; lo, hi = min(xs + [0]), max(xs + [0]); span = max(hi - lo, 1.0)
    view0 = (lo - span * .3, hi + span * .3, *fit_view([y for _, y in curve(f, lo - span * .3, hi + span * .3, 200)] + [0], lo=-1e4, hi=1e4))
    def build(view):
        s = Scene(); s.line(curve(f, view[0], view[1]), "c1", 3)
        for x, nx in zip(xs, xs[1:]): s.line([(x, 0), (x, f(x))], "muted", 1, (3, 3)); s.line([(x, f(x)), (nx, 0)], "c2", 2)
        s.dots([(x, 0) for x in xs], "c4", 5); s.dots([(xs[-1], 0)], "c3", 7)
        for i, x in enumerate(xs[:6]): s.text(x, 0, f"x{i}", "muted", "n")
        return s
    rows = "\n".join(f"   x{i} = {x:.10g}      f(x{i}) = {f(x):+.3e}" for i, x in enumerate(xs))
    txt = (f"Newton's method for f(x) = {f.text}\nEach step: slide down the tangent line to the x-axis:  x_new = x − f(x)/f'(x)\n\n{rows}\n\n" +
           (f"Converged: a zero at x ≈ {root:.10g}" if abs(f(root)) < 1e-8 else "It did not settle on a zero in these steps (try more steps or another start).") + "\nWatch how the number of correct digits roughly doubles each step.")
    return Result(build, view0, txt, [("f(x)", "c1"), ("tangent steps", "c2")], title="Newton's method")


def quadratic(v):
    a, b, c = v.num("a"), v.num("b"), v.num("c")
    f = lambda x: a * x * x + b * x + c
    if a == 0: raise ValueError("a must not be 0 (then it is a straight line, not a parabola)")
    disc = b * b - 4 * a * c; vx = -b / (2 * a); vy = f(vx); s = math.sqrt(abs(disc))
    rts = [(-b + s) / (2 * a), (-b - s) / (2 * a)] if disc >= 0 else []
    span = max(abs(vx) * 1.6, (abs(rts[0] - rts[1]) * 1.2 if rts else 0), 4)
    ys = [f(vx + t * span / 20) for t in range(-20, 21)]; view0 = (vx - span, vx + span, min(ys + [0]) - span * .2, max(ys + [0]) + span * .2)
    def build(view):
        sc = Scene(); sc.vline(vx); sc.line(curve(f, view[0], view[1], 400), "c1", 3); sc.dots([(r, 0) for r in rts], "c2", 6); sc.dots([(vx, vy)], "c4", 6); sc.dots([(0, c)], "c3", 5)
        sc.text(vx, vy, f" vertex ({vx:.3g}, {vy:.3g})", "text", "nw" if a > 0 else "sw"); return sc
    if disc > 0: root_txt = f"two real zeros:  x = {rts[0]:.6g}  and  x = {rts[1]:.6g}\nFactored:  {a:g}(x − {rts[0]:.4g})(x − {rts[1]:.4g})"
    elif disc == 0: root_txt = f"one repeated zero:  x = {rts[0]:.6g}   (the parabola just touches the x-axis)"
    else: root_txt = f"no real zeros (the parabola misses the x-axis); complex zeros  x = {vx:.5g} ± {s / (2 * abs(a)):.5g}i"
    txt = (f"y = {a:g}x² + {b:+g}x {c:+g}\n\nDiscriminant  b² − 4ac = {disc:.6g}   →  {root_txt}\nVertex (turning point): ({vx:.6g}, {vy:.6g}) — the {'lowest' if a > 0 else 'highest'} point; the axis of symmetry is x = {vx:.6g}\n"
           f"y-intercept: {c:g}  (green dot)\nIt opens {'upward' if a > 0 else 'downward'}; |a| = {abs(a):g}: bigger means narrower.")
    return Result(build, view0, txt, [("y = ax² + bx + c", "c1")], title="Quadratic")


TOPICS = [
    Topic("plot", "Functions & calculus", "Function plotter", "Draw up to three functions of x. a, b and c are constants you can use in the formulas and change with the slider.",
          [Field("f", "f(x) =", "a*sin(x)", width=24), Field("g", "g(x) =", "x/2", width=24), Field("h", "h(x) =", "", width=24), Field("a", "a", "1", width=6), Field("b", "b", "1", width=6), Field("c", "c", "0", width=6)],
          plotter, Slider("a", -3, 3, "a"), [("Waves", dict(f="sin(x)", g="cos(x)", h="sin(x)+cos(x)")), ("Powers", dict(f="x^2", g="x^3", h="sqrt(x)")), ("Rational (poles)", dict(f="1/x", g="(x+1)/(x-1)", h="")), ("Exponential", dict(f="exp(x)", g="ln(x)", h="x")),
                                                 ("Damped wave", dict(f="exp(-x/4)*sin(3x)", g="exp(-x/4)", h="-exp(-x/4)"))]),
    Topic("deriv", "Functions & calculus", "Derivative & tangent", "The derivative is the slope of the curve. Drag x₀ and watch the tangent line turn; the green curve is the slope at every x.",
          [Field("f", "f(x) =", "x^3 - 3x", width=24), Field("x0", "x₀", "1", width=7)], derivative, Slider("x0", -4, 4, "x₀"),
          [("Cubic", dict(f="x^3 - 3x", x0="1")), ("Sine", dict(f="sin(x)", x0="0.5")), ("Bell curve", dict(f="exp(-x^2)", x0="1")), ("Quotient", dict(f="x/(1+x^2)", x0="0.7")), ("Absolute value (a corner)", dict(f="abs(x)", x0="0.3"))], play=True),
    Topic("area", "Functions & calculus", "Area under a curve", "The definite integral is an area. Cut it into thin pieces and add them up: more pieces, better answer.",
          [Field("f", "f(x) =", "x^2", width=22), Field("a", "from a", "0", width=6), Field("b", "to b", "3", width=6), Field("n", "pieces", "6", width=6), Field("method", "method", "Left", "choice", ("Left", "Right", "Midpoint", "Trapezoid"), width=11)],
          integral, Slider("n", 1, 100, "pieces", True), [("x² from 0 to 3", dict(f="x^2", a="0", b="3", n="6")), ("sin from 0 to π", dict(f="sin(x)", a="0", b="pi", n="8", method="Midpoint")), ("Bell curve", dict(f="exp(-x^2/2)", a="-2", b="2", n="12", method="Trapezoid")), ("1/x from 1 to e", dict(f="1/x", a="1", b="e", n="10"))], play=True),
    Topic("newton", "Functions & calculus", "Newton's method", "Find where a function crosses zero by sliding down tangent lines. Move the starting guess and see where it lands.",
          [Field("f", "f(x) =", "x^2 - 2", width=22), Field("x0", "start x₀", "3", width=7), Field("steps", "steps", "6", width=5)], newton, Slider("x0", -5, 5, "start x₀"),
          [("√2", dict(f="x^2 - 2", x0="3", steps="6")), ("Cubic", dict(f="x^3 - 2x + 2", x0="0", steps="10")), ("cos x = x", dict(f="cos(x) - x", x0="1", steps="6"))]),
    Topic("quad", "Functions & calculus", "Quadratic & its roots", "y = ax² + bx + c: the discriminant decides how many times the parabola crosses the x-axis.",
          [Field("a", "a", "1", width=6), Field("b", "b", "-2", width=6), Field("c", "c", "-3", width=6)], quadratic, Slider("c", -8, 8, "c"),
          [("Two roots", dict(a="1", b="-2", c="-3")), ("Touches the axis", dict(a="1", b="-4", c="4")), ("No real roots", dict(a="1", b="2", c="5")), ("Opens downward", dict(a="-1", b="0", c="4"))]),
]
