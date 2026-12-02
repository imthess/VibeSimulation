"""Complex numbers: the Argand diagram (arithmetic, powers, roots), domain colouring of f(z), and the Mandelbrot and Julia sets."""
import cmath
import colorsys
import math

from vibesimulation.workspaces.maths.core.cexpr import fmt
from vibesimulation.workspaces.maths.core.scene import Result, Scene
from vibesimulation.workspaces.maths.topics.base import Field, Slider, Topic


def polar(z):
    r, a = abs(z), cmath.phase(z); return f"{r:.5g}·(cos {math.degrees(a):.5g}° + i sin {math.degrees(a):.5g}°)   =   {r:.5g}·e^(i·{a:.5g})"


def bounds(zs, pad=0.25):
    xs = [z.real for z in zs] + [0.0]; ys = [z.imag for z in zs] + [0.0]; r = max(max(abs(v) for v in xs + ys), 1.0) * (1 + pad)
    return (min(xs) - r * .3, max(xs) + r * .3, min(ys) - r * .3, max(ys) + r * .3)


def arithmetic(v):
    z1, z2 = v.cnum("z1"), v.cnum("z2"); op = v.choice("op"); n = v.int("n", 1, 16)
    if op == "Divide" and z2 == 0: raise ValueError("z₂ must not be 0 when dividing")
    pts = []                                                          # extra things to draw
    if op == "Add": res = z1 + z2; sym = "z₁ + z₂"
    elif op == "Subtract": res = z1 - z2; sym = "z₁ − z₂"
    elif op == "Multiply": res = z1 * z2; sym = "z₁ × z₂"
    elif op == "Divide": res = z1 / z2; sym = "z₁ ÷ z₂"
    elif op == "Power": res = z1 ** n; sym = f"z₁^{n}"; pts = [z1 ** k for k in range(n + 1)]
    else: r, a = abs(z1), cmath.phase(z1); pts = [cmath.rect(r ** (1 / n), (a + math.tau * k) / n) for k in range(n)]; res = pts[0]; sym = f"the {n} {n}th roots of z₁"
    shown = [z1] + ([z2] if op in ("Add", "Subtract", "Multiply", "Divide") else []) + ([res] if op != "Roots" else []) + pts
    if op == "Roots" and abs(z1) == 0: raise ValueError("z₁ = 0 has only the root 0")
    def build(view):
        s = Scene(); R = max(abs(z) for z in shown + [1]); s.line([(R * math.cos(t * math.tau / 180), R * math.sin(t * math.tau / 180)) for t in range(181)], "border", 1) if op in ("Roots",) else None
        s.arrow(0, 0, z1.real, z1.imag, "c1", 3); s.text(z1.real, z1.imag, "  z₁", "c1", "w")
        if op in ("Add", "Subtract", "Multiply", "Divide"):
            s.arrow(0, 0, z2.real, z2.imag, "c3", 3); s.text(z2.real, z2.imag, "  z₂", "c3", "w")
            if op == "Add": s.line([(z1.real, z1.imag), (res.real, res.imag)], "muted", 1, (4, 3)); s.line([(z2.real, z2.imag), (res.real, res.imag)], "muted", 1, (4, 3))
            if op == "Subtract": s.line([(z2.real, z2.imag), (z1.real, z1.imag)], "muted", 1, (4, 3))
        if op == "Power": s.line([(p.real, p.imag) for p in pts], "muted", 1, (4, 3)); s.dots([(p.real, p.imag) for p in pts[1:]], "c4", 4)
        if op == "Roots": s.line([(p.real, p.imag) for p in pts + pts[:1]], "muted", 1, (4, 3)); s.dots([(p.real, p.imag) for p in pts], "c2", 6); [s.arrow(0, 0, p.real, p.imag, "c2", 1) for p in pts]
        else: s.arrow(0, 0, res.real, res.imag, "c2", 3); s.text(res.real, res.imag, "  " + ("result" if op != "Power" else f"z₁^{n}"), "c2", "w")
        return s
    how = {"Add": "Adding complex numbers is adding arrows tip to tail (the dashed parallelogram).", "Subtract": "z₁ − z₂ is the arrow from the tip of z₂ to the tip of z₁.",
           "Multiply": f"Multiplying multiplies the lengths ({abs(z1):.4g} × {abs(z2):.4g} = {abs(z1) * abs(z2):.4g}) and adds the angles ({math.degrees(cmath.phase(z1)):.4g}° + {math.degrees(cmath.phase(z2)):.4g}° = {math.degrees(cmath.phase(z1) + cmath.phase(z2)):.4g}°).",
           "Divide": "Dividing divides the lengths and subtracts the angles.", "Power": f"Each power turns the arrow by another {math.degrees(cmath.phase(z1)):.4g}° and stretches it by {abs(z1):.4g}: the dots spiral (in) as k grows.",
           "Roots": f"The {n} roots all have length {abs(z1) ** (1 / n):.5g} and sit evenly spaced every {360 / n:.5g}° on a circle: a regular {n}-gon."}[op]
    if op == "Roots": body = f"Roots of z₁ = {fmt(z1)}:\n" + "\n".join(f"   w{k} = {fmt(p)}" for k, p in enumerate(pts)) + f"\n\nCheck: w0^{n} = {fmt(pts[0] ** n)}"
    else: body = f"{sym} = {fmt(res)}\n   polar form: {polar(res)}"
    txt = (f"z₁ = {fmt(z1)}      modulus |z₁| = {abs(z1):.5g}   argument = {math.degrees(cmath.phase(z1)):.5g}°   conjugate = {fmt(z1.conjugate())}\n" + (f"z₂ = {fmt(z2)}      modulus |z₂| = {abs(z2):.5g}   argument = {math.degrees(cmath.phase(z2)):.5g}°\n" if op in ("Add", "Subtract", "Multiply", "Divide") else "") + f"\n{body}\n\n{how}")
    return Result(build, bounds(shown), txt, [("z₁", "c1")] + ([("z₂", "c3")] if op in ("Add", "Subtract", "Multiply", "Divide") else []) + [("result" if op != "Roots" else "roots", "c2")], equal=True, title="Complex numbers")


def hex_color(h, s, v):
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v); return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


_cache = {}


def domain(v):
    f = v.cformula("f", ("z",)); text = f.text
    def build(view, size):
        cell = 4; w, h = max(2, int(size[0] / cell) + 1), max(2, int(size[1] / cell) + 1); key = (text, tuple(round(x, 9) for x in view), w, h)
        if key in _cache: return _cache[key]
        x0, x1, y0, y1 = view; rows = []
        for j in range(h):
            y = y1 - (y1 - y0) * (j + .5) * cell / size[1]; row = []
            for i in range(w):
                x = x0 + (x1 - x0) * (i + .5) * cell / size[0]; val = f(complex(x, y)); m = abs(val)
                if not math.isfinite(m): row.append("#808080"); continue
                lm = math.log2(m) if m > 0 else -40; row.append(hex_color(cmath.phase(val) / math.tau, 0.85, 0.45 + 0.5 * (lm - math.floor(lm))))
            rows.append(row)
        sc = Scene().image(cell, rows); sc.line([(x0, 0), (x1, 0)], "text", 1, (2, 4)); sc.line([(0, y0), (0, y1)], "text", 1, (2, 4)); _cache.clear(); _cache[key] = sc; return sc
    txt = (f"f(z) = {text}      z = x + iy; each point of the plane is coloured by what f does to it.\n\nColour = the direction of f(z):  red = positive real, yellow-green = positive imaginary, cyan = negative real, blue-violet = negative imaginary.\n"
           "Brightness repeats in bands each time |f(z)| doubles.\nA ZERO of f is a point where every colour meets and it gets dark; a POLE (f → ∞) is where every colour meets and it gets bright. Going once round a zero or pole the colours cycle once (twice for a double one).\nZoom and drag to explore (the picture is recomputed after you stop).")
    return Result(build, (-3, 3, -2.2, 2.2), txt, [], equal=True, title="Domain colouring", pixels=True)


def mandelbrot(v):
    kind = v.choice("kind"); c0 = v.cnum("c"); it = v.int("it", 10, 500)
    def build(view, size):
        cell = 4; w, h = max(2, int(size[0] / cell) + 1), max(2, int(size[1] / cell) + 1); zoom = max(1.0, 3.4 / max(view[1] - view[0], 1e-12)); mi = min(800, it + int(22 * math.log2(zoom)))
        x0, x1, y0, y1 = view; rows = []; lg = math.log(2)
        for j in range(h):
            y = y1 - (y1 - y0) * (j + .5) * cell / size[1]; row = []
            for i in range(w):
                x = x0 + (x1 - x0) * (i + .5) * cell / size[0]; z, c = (0j, complex(x, y)) if kind == "Mandelbrot" else (complex(x, y), c0); n = 0
                while n < mi and z.real * z.real + z.imag * z.imag <= 256: z = z * z + c; n += 1
                if n >= mi: row.append("#101018")
                else: nu = n + 1 - math.log(math.log(abs(z)) / lg) / lg; row.append(hex_color(0.66 - 0.62 * min(1.0, nu / 40.0), 0.8, 0.3 + 0.7 * min(1.0, nu / 9)))
            rows.append(row)
        return Scene().image(cell, rows)
    what = ("Each point c of the plane is tried in the rule z → z² + c starting from z = 0. Black points never escape to infinity (they are IN the Mandelbrot set); the colours show how fast the others escape." if kind == "Mandelbrot" else
            f"Each point z₀ of the plane is tried in the rule z → z² + c with the fixed c = {fmt(c0)}. Black points never escape (they are in the Julia set’s filled region); colours show how fast the rest escape. Change c a little and the shape changes completely.")
    txt = f"{kind} set\n\n{what}\n\nZoom with the wheel and drag to move: the edge never stops having detail. The number of steps tried grows by itself as you zoom ({it} at the start); raise ‘steps’ for finer detail. Colouring is recomputed when you stop moving."
    view = (-2.4, 1.0, -1.25, 1.25) if kind == "Mandelbrot" else (-1.8, 1.8, -1.2, 1.2)
    return Result(build, view, txt, [], equal=True, title=kind + " set", pixels=True)


TOPICS = [
    Topic("cplx", "Complex numbers", "Complex arithmetic", "Complex numbers are arrows on a plane. See sums, products, powers and roots as geometry.",
          [Field("z1", "z₁ =", "3 + 2i", width=12), Field("z2", "z₂ =", "1 - i", width=12), Field("op", "operation", "Multiply", "choice", ("Add", "Subtract", "Multiply", "Divide", "Power", "Roots"), width=10), Field("n", "n", "5", width=4)],
          arithmetic, Slider("n", 1, 12, "n (power / roots)", True),
          [("Add", dict(z1="3 + 2i", z2="1 - 3i", op="Add")), ("Multiply = turn and stretch", dict(z1="2 + i", z2="1 + 2i", op="Multiply")), ("i squared", dict(z1="i", z2="i", op="Multiply")), ("Powers spiral", dict(z1="1 + i", op="Power", n="8")), ("Cube roots of 8", dict(z1="8", op="Roots", n="3")),
           ("Fifth roots of 1 + i", dict(z1="1 + i", op="Roots", n="5")), ("Divide", dict(z1="4 + 2i", z2="1 + i", op="Divide")), ("Euler: e^(iπ)", dict(z1="e^(i*pi)", z2="1", op="Add"))], play=True),
    Topic("domain", "Complex numbers", "Complex functions", "A complex function takes a plane to a plane, so we colour each point by its output. Zeros and poles show up as colourful knots.",
          [Field("f", "f(z) =", "(z^2 - 1)/(z^2 + 1)", width=28)], domain, None,
          [("Rational", dict(f="(z^2 - 1)/(z^2 + 1)")), ("z squared", dict(f="z^2")), ("Cube roots of 1", dict(f="z^3 - 1")), ("sin z", dict(f="sin(z)")), ("1 / z (a pole)", dict(f="1/z")), ("e^z", dict(f="exp(z)")), ("Zeros and poles", dict(f="(z-1)(z+1i)^2/(z-1i)"))]),
    Topic("mandel", "Complex numbers", "Mandelbrot & Julia sets", "Iterate z → z² + c and see which points escape. Zoom into one of the most famous shapes in maths.",
          [Field("kind", "set", "Mandelbrot", "choice", ("Mandelbrot", "Julia"), width=11), Field("c", "Julia c =", "-0.8 + 0.156i", width=14), Field("it", "steps", "60", width=5)], mandelbrot, Slider("it", 20, 300, "steps", True),
          [("Mandelbrot set", dict(kind="Mandelbrot")), ("Julia: dragon-like", dict(kind="Julia", c="-0.8 + 0.156i")), ("Julia: rabbit", dict(kind="Julia", c="-0.123 + 0.745i")), ("Julia: dust", dict(kind="Julia", c="0.3 + 0.5i")), ("Julia: spiral", dict(kind="Julia", c="-0.4 + 0.6i"))]),
]
