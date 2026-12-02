"""Several variables: a rotatable surface z = f(x, y), parametric surfaces (torus, sphere, Möbius), and level curves with the gradient."""
import math

from vibesimulation.workspaces.maths.core import contour
from vibesimulation.workspaces.maths.core.expr import ExprError
from vibesimulation.workspaces.maths.core.scene import Result, Surface, Scene, surface_grid
from vibesimulation.workspaces.maths.topics.base import Field, Slider, Topic
from vibesimulation.workspaces.maths.ui.surface3d import cmap


def graph_surface(v):
    f = v.formula("f", ("x", "y")); R = v.num("R", 0.1, 1000); n = v.int("n", 8, 80); az = v.num("az"); grid = surface_grid(f, -R, R, -R, R, n)
    zs = [(p[2], p[0], p[1]) for row in grid for p in row if math.isfinite(p[2])]
    if not zs: raise ValueError("f(x, y) is not defined anywhere in this square")
    lo, hi = min(zs), max(zs)
    txt = (f"z = f(x, y) = {f.text}   for x and y from −{R:g} to {R:g}   ({n} × {n} patches)\n\nLowest point: z = {lo[0]:.5g} at (x, y) = ({lo[1]:.3g}, {lo[2]:.3g})\nHighest point: z = {hi[0]:.5g} at (x, y) = ({hi[1]:.3g}, {hi[2]:.3g})\n\n"
           "Colour shows height (dark violet = low, yellow = high). Drag to turn the surface, wheel to zoom; or slide ‘rotate’ and press Play to spin it.\nEvery vertical slice through it is an ordinary curve like the ones in the Function plotter: the slope along x (or along y) is a partial derivative.")
    s = Surface(grid, equal=False, az=az, el=28.0)
    return Result(lambda view: Scene(), (0, 1, 0, 1), txt, [], title="Surface", surface=s)


def param_surface(v):
    fx, fy, fz = (v.formula(k, ("u", "v")) for k in ("fx", "fy", "fz")); u0, u1, v0, v1 = v.num("u0"), v.num("u1"), v.num("v0"), v.num("v1"); n = v.int("n", 8, 90); az = v.num("az")
    if u1 <= u0 or v1 <= v0: raise ValueError("each range must go from a smaller to a larger number")
    grid = []
    for j in range(n + 1):
        vv = v0 + (v1 - v0) * j / n; row = []
        for i in range(n + 1):
            uu = u0 + (u1 - u0) * i / n; p = (fx(uu, vv), fy(uu, vv), fz(uu, vv)); row.append(p if all(math.isfinite(c) and abs(c) < 1e9 for c in p) else (math.nan,) * 3)
        grid.append(row)
    txt = (f"A surface drawn by two sliding numbers u and v:\n   x(u, v) = {fx.text}\n   y(u, v) = {fy.text}\n   z(u, v) = {fz.text}\nu from {u0:g} to {u1:g}, v from {v0:g} to {v1:g}.\n\nEach pair (u, v) is one point in space; the grid lines you see are u or v held fixed. Colour shows height. Drag to turn it; proportions are kept true, so a sphere stays round.")
    return Result(lambda view: Scene(), (0, 1, 0, 1), txt, [], title="Parametric surface", surface=Surface(grid, equal=True, names=("x", "y", "z"), az=az, el=24.0))


def levels(v):
    f = v.formula("f", ("x", "y")); R = v.num("R", 0.1, 1000); cnt = v.int("levels", 3, 30); x0, y0 = v.num("x0"), v.num("y0"); field = v.choice("field")
    h = 1e-6
    try: fx, fy = f.derivative("x"), f.derivative("y"); gx, gy = fx(x0, y0), fy(x0, y0); sym = (fx.text, fy.text)
    except ExprError: gx, gy = (f(x0 + h, y0) - f(x0 - h, y0)) / (2 * h), (f(x0, y0 + h) - f(x0, y0 - h)) / (2 * h); sym = None
    if not (math.isfinite(gx) and math.isfinite(gy)): raise ValueError("f is not smooth at that point")
    grad = lambda x, y: ((f(x + h, y) - f(x - h, y)) / (2 * h), (f(x, y + h) - f(x, y - h)) / (2 * h))
    def build(view):
        s = Scene(); vals, xs, ys = contour.sample(f, view, 70); lv = contour.levels(vals, cnt); flat = [a for row in vals for a in row if not math.isnan(a)]; lo, hi = (min(flat), max(flat)) if flat else (0, 1)
        for L in lv: s.segs(contour.segments(vals, xs, ys, L), "c1", 2); s.items[-1] = ("segs", s.items[-1][1], cmap((L - lo) / ((hi - lo) or 1)), 2)
        W, H = view[1] - view[0], view[3] - view[2]
        if field == "Gradient field":
            for i in range(1, 16):
                for j in range(1, 10):
                    x, y = view[0] + W * i / 16, view[2] + H * j / 10; a, b = grad(x, y); m = math.hypot(a, b)
                    if m and math.isfinite(m): L = 0.045 * W; s.arrow(x, y, x + a / m * L, y + b / m * L, "muted", 1)
        m = math.hypot(gx, gy)
        if m > 1e-12: L = 0.12 * W; s.arrow(x0, y0, x0 + gx / m * L, y0 + gy / m * L, "c2", 3)
        s.dots([(x0, y0)], "c2", 6); return s
    m = math.hypot(gx, gy)
    txt = (f"f(x, y) = {f.text}\n\n" + (f"∂f/∂x = {sym[0]}\n∂f/∂y = {sym[1]}\n\n" if sym else "") + f"At the point ({x0:g}, {y0:g}):  f = {f(x0, y0):.5g}\n   ∂f/∂x = {gx:.5g},  ∂f/∂y = {gy:.5g}\n   gradient ∇f = ({gx:.5g}, {gy:.5g}),  steepness |∇f| = {m:.5g}\n" +
           (f"   direction of steepest climb: {math.degrees(math.atan2(gy, gx)):.4g}° from the +x axis\n" if m > 1e-12 else "   the gradient is zero here: a flat spot (a peak, a pit or a saddle)\n") +
           "\nThe coloured lines are LEVEL CURVES: all points where f has the same value (like contour lines on a hiking map: close together = steep). The red arrow is the gradient: it always points straight uphill and is at a right angle to the level curve through that point.")
    return Result(build, (-R, R, -R * .65, R * .65), txt, [("level curves", "c3"), ("gradient", "c2")], equal=True, title="Level curves and gradient")


TOPICS = [
    Topic("surface", "3D & several variables", "3D surface z = f(x, y)", "See a function of two variables as a landscape. Turn it with the mouse; colour shows height.",
          [Field("f", "z =", "sin(x) * cos(y)", width=24), Field("R", "range ±", "3", width=5), Field("n", "patches", "36", width=4), Field("az", "turn", "-50", "hidden")], graph_surface, Slider("az", -180, 180, "rotate"),
          [("Egg box", dict(f="sin(x) * cos(y)", R="3")), ("Bowl", dict(f="x^2 + y^2", R="2")), ("Saddle", dict(f="x^2 - y^2", R="2")), ("Gaussian hill", dict(f="exp(-(x^2 + y^2))", R="2.5")), ("Ripples", dict(f="cos(2*sqrt(x^2 + y^2))*exp(-0.25*(x^2 + y^2))", R="5", n="50")),
           ("Monkey saddle", dict(f="x^3 - 3*x*y^2", R="1.5")), ("Cone", dict(f="sqrt(x^2 + y^2)", R="2")), ("Mountains", dict(f="sin(x) + sin(y) + 0.5*sin(2x + y)", R="4", n="50"))], play=True),
    Topic("psurface", "3D & several variables", "Parametric surfaces", "x, y and z all depend on two numbers u and v. Tori, spheres and the one-sided Möbius band.",
          [Field("fx", "x(u,v) =", "(2 + cos(v)) * cos(u)", width=20), Field("fy", "y(u,v) =", "(2 + cos(v)) * sin(u)", width=20), Field("fz", "z(u,v) =", "sin(v)", width=14), Field("u0", "u from", "0", width=5), Field("u1", "to", "2pi", width=5),
           Field("v0", "v from", "0", width=5), Field("v1", "to", "2pi", width=5), Field("n", "patches", "44", width=4), Field("az", "turn", "-50", "hidden")], param_surface, Slider("az", -180, 180, "rotate"),
          [("Torus (doughnut)", dict(fx="(2 + cos(v)) * cos(u)", fy="(2 + cos(v)) * sin(u)", fz="sin(v)", u0="0", u1="2pi", v0="0", v1="2pi")), ("Sphere", dict(fx="cos(v)*cos(u)", fy="cos(v)*sin(u)", fz="sin(v)", u0="0", u1="2pi", v0="-pi/2", v1="pi/2")),
           ("Möbius band", dict(fx="(1 + v/2*cos(u/2))*cos(u)", fy="(1 + v/2*cos(u/2))*sin(u)", fz="v/2*sin(u/2)", u0="0", u1="2pi", v0="-1", v1="1", n="60")), ("Helicoid (spiral ramp)", dict(fx="v*cos(u)", fy="v*sin(u)", fz="u/2", u0="0", u1="4pi", v0="-2", v1="2")),
           ("Cone", dict(fx="v*cos(u)", fy="v*sin(u)", fz="v", u0="0", u1="2pi", v0="0", v1="2")), ("Wavy vase", dict(fx="(1 + 0.3*sin(3v))*cos(u)", fy="(1 + 0.3*sin(3v))*sin(u)", fz="v", u0="0", u1="2pi", v0="0", v1="4"))], play=True),
    Topic("levels", "3D & several variables", "Level curves & gradient", "The flat map of a surface: lines of equal height, and the arrow that points straight uphill.",
          [Field("f", "f(x,y) =", "exp(-(x^2 + y^2)/2) + 0.5*exp(-((x-2)^2 + (y-1)^2))", width=30), Field("R", "range ±", "4", width=5), Field("levels", "lines", "12", width=4), Field("x0", "point x", "0.5", width=5), Field("y0", "y", "0.5", width=5),
           Field("field", "show", "Point only", "choice", ("Point only", "Gradient field"), width=13)], levels, Slider("x0", -4, 4, "point x"),
          [("Two hills", dict(f="exp(-(x^2 + y^2)/2) + 0.5*exp(-((x-2)^2 + (y-1)^2))", R="4", x0="0.5", y0="0.5")), ("Bowl", dict(f="x^2 + 2*y^2", R="3", x0="1", y0="0.5")), ("Saddle", dict(f="x^2 - y^2", R="3", x0="1", y0="1", field="Gradient field")),
           ("Waves", dict(f="sin(x) + cos(y)", R="6", x0="1", y0="1")), ("Cone", dict(f="sqrt(x^2 + y^2)", R="3", x0="1", y0="1", field="Gradient field"))]),
]
