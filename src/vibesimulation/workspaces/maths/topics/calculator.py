"""The Calculator and the Qalculate-style tools: unit conversion, number bases and floating point, equations, integrals, number theory."""
import math
import struct
from decimal import Decimal

from vibesimulation.workspaces.maths.core import calc as CA
from vibesimulation.workspaces.maths.core import integrate as INT
from vibesimulation.workspaces.maths.core import numtheory as NT
from vibesimulation.workspaces.maths.core import units as UN
from vibesimulation.workspaces.maths.core.expr import ExprError, show as tree_show
from vibesimulation.workspaces.maths.core.scene import Result, Scene, curve, fit_view
from vibesimulation.workspaces.maths.topics.base import Field, Slider, Topic

FAMILIES = {UN.L: "m km cm mm inch ft yd mi nmi", UN.M: "kg g mg lb oz tonne stone", UN.T: "s ms min h day week yr", UN.d(m=3): "L mL m^3 gal qt cup floz tbsp tsp", UN.d(m=2): "m^2 cm^2 km^2 ha acre ft^2",
            UN.d(kg=1, m=2, s=-2): "J kJ cal kcal Wh kWh eV BTU", UN.d(kg=1, m=2, s=-3): "W kW MW hp", UN.d(kg=1, m=-1, s=-2): "Pa kPa bar atm psi mmHg", UN.d(m=1, s=-1): "m/s km/h mph knot",
            UN.B: "bit B KB MB GB KiB MiB GiB", UN.K: "K degC degF", UN.d(kg=1, m=1, s=-2): "N kN lbf kgf", UN.d(s=-1): "Hz kHz MHz GHz"}


def one(text, **kw):
    a = CA.calculate(text, **kw)
    if a.error: raise ExprError(a.error)
    return a.value


def unit_conversion(v):
    val = v.num("value"); frm, to = v.text("from"), v.text("to")
    src = one(f"({val!r}) {frm}")
    if not isinstance(src, UN.Quantity): raise ExprError(f"“{frm}” is not a unit")
    res = one(f"({val!r}) {frm} to {to}") if to else src
    fam = FAMILIES.get(src.dims, ""); labels = fam.split(); vals = []
    for u in labels:
        try: q = one(f"({val!r}) {frm} to {u}"); n = CA.tof(q.v / q.show.factor - q.show.offset)
        except Exception: continue
        vals.append((u, n))
    logs = [(u, math.log10(abs(n)) if n else 0.0) for u, n in vals]
    lo = min([l for _, l in logs] + [0]); hi = max([l for _, l in logs] + [1])
    def build(view):
        s = Scene()
        for i, (u, l) in enumerate(logs): s.rect(i + .15, lo - 0.5, i + .85, l, "c1" if u != (to or "") else "c2", None); s.text(i + .5, lo - .35, u, "text", "s"); s.text(i + .5, l, CA.float_text(dict(vals)[u], 5), "text", "s")
        return s
    table = "\n".join(f"   {CA.float_text(n, 10):>18} {u}" for u, n in vals)
    txt = (f"{CA.fmt_value(src, 15)}  =  {CA.fmt_value(res, 15)}\n\n" + (f"In every common unit of this kind:\n{table}\n\nThe bars use a logarithmic height (each step up is ten times more), so tiny and huge values fit one picture." if vals else "(No table for this kind of unit.)") +
           "\n\nTemperatures use their real scales (°C and °F are not just factors). Write units like km, mi, kg, lb, h, min, m/s, km/h, degC, degF, GiB.")
    return Result(build, (-.3, max(len(vals), 1) + .3, lo - 1.0, hi + 1.0), txt, [], title="Unit conversion")


def bits(v):
    x = one(v.text("n"))
    if isinstance(x, UN.Quantity): x = x.v
    x = float(CA.real(x)); packed = struct.pack(">d", x); n = int.from_bytes(packed, "big"); b = f"{n:064b}"; sign, exp, man = b[0], b[1:12], b[12:]; e = int(exp, 2)
    cls = "zero" if e == 0 and int(man, 2) == 0 else "subnormal" if e == 0 else "infinity / not a number" if e == 2047 else "normal number"
    s32 = struct.pack(">f", x) if abs(x) < 3.4e38 or not math.isfinite(x) else None; b32 = f"{int.from_bytes(s32, 'big'):032b}" if s32 else ""
    def build(view):
        sc = Scene()
        for i, ch in enumerate(b):
            col = "c2" if i == 0 else "c3" if i < 12 else "c1"
            sc.rect(i + .06, 1.05, i + .94, 1.95, col if ch == "1" else None, col); sc.text(i + .5, 1.5, ch, "text" if ch == "1" else "muted", "center")
        sc.text(0.5, 2.1, "sign", "c2", "sw"); sc.text(1.2, 2.1, "exponent (11 bits)", "c3", "sw"); sc.text(12.2, 2.1, "mantissa (52 bits)", "c1", "sw")
        if b32:
            for i, ch in enumerate(b32):
                col = "c2" if i == 0 else "c3" if i < 9 else "c1"; xx = i * 2 + .1
                sc.rect(xx, -.75, xx + 1.8, 0.15, col if ch == "1" else None, col); sc.text(xx + .9, -.3, ch, "text" if ch == "1" else "muted", "center")
            sc.text(0.1, -.85, "the same number as a 32-bit float (single precision)", "muted", "nw")
        return sc
    exact = Decimal(x) if math.isfinite(x) else x
    val = ((-1) ** int(sign)) * (1 + int(man, 2) / 2 ** 52) * 2.0 ** (e - 1023) if 0 < e < 2047 else x
    ii = int(x) if math.isfinite(x) and x == int(x) and abs(x) < 2 ** 200 else None
    txt = (f"{x!r}  is stored as a 64-bit double ({cls}):\n   sign = {sign} ({'negative' if sign == '1' else 'positive'})\n   exponent = {exp} = {e}  → power of two {e - 1023 if 0 < e < 2047 else 'special'}\n   mantissa = {man[:24]}…  (52 bits after the leading 1)\n"
           f"   value = (−1)^{sign} × (1 + mantissa/2^52) × 2^{e - 1023 if 0 < e < 2047 else '…'} = {val!r}\n\nExact value of what is stored:\n   {exact}\n\nHex: 0x{n:016X}\n" + (f"\nAs a whole number:  binary 0b{ii:b}   octal 0o{ii:o}   hex 0x{ii:X}\n" if ii is not None and ii >= 0 else "") +
           ("\nNotice that 0.1 is not stored exactly: no finite binary fraction equals 1/10, which is why 0.1 + 0.2 shows 0.30000000000000004 in most programs. (This calculator uses exact fractions, so it prints 0.3.)" if x in (0.1, 0.2, 0.3) else ""))
    return Result(build, (-.5, 64.5, -1.2 if b32 else 0.5, 2.7), txt, [], title="Floating point")


def equation(v):
    text = v.text("eq")
    if "=" not in text: raise ExprError("write an equation with an = sign, e.g.  x^2 - 2 = x")
    l, r = text.split("=", 1); fl, fr = v.formula_text(l), v.formula_text(r)
    d = lambda x: fl(x) - fr(x); xs = []
    for span in (10, 100, 1e4):
        from vibesimulation.workspaces.maths.core import calculus as C
        xs = C.roots(d, -span, span, 8000)
        if xs: break
    view0 = (-8, 8, *fit_view([y for _, y in curve(fl, -8, 8, 200)] + [y for _, y in curve(fr, -8, 8, 200)], pad=.3, q=.05, lo=-1e4, hi=1e4))
    def build(view):
        s = Scene(); s.line(curve(fl, view[0], view[1]), "c1", 3); s.line(curve(fr, view[0], view[1]), "c2", 3)
        s.dots([(x, fl(x)) for x in xs], "c4", 6); [s.vline(x, "muted") for x in xs]; return s
    a = CA.calculate(text, "rad", 12); exact = a.error or a.text
    txt = (f"Left side (blue):  {l.strip()}\nRight side (red):  {r.strip()}\n\nSolutions: {exact}\n\nThe solutions of an equation are the x-values where the two sides are equal: the points where the curves cross (amber dots).\n" +
           ("Real solutions found numerically: " + ", ".join(f"{x:.10g}" for x in xs[:12]) if xs else "No crossing found between −10000 and 10000.") + "\n\nQuadratics and linear equations are solved exactly (square roots kept as √), everything else numerically.")
    return Result(build, view0, txt, [("left side", "c1"), ("right side", "c2")], title="Equation")


def integral(v):
    f = v.formula("f"); a, b = v.num("a"), v.num("b")
    if b <= a: raise ExprError("b must be larger than a")
    F_ = INT.antiderivative(f.tree, "x"); val, how = INT.definite(f.tree, "x", a, b)
    Ff = (lambda x: INT.evaluate(F_, "x", x)) if F_ is not None else None
    ys = [y for _, y in curve(f, a - (b - a) * .3, b + (b - a) * .3, 200)] + [0]
    view0 = (a - (b - a) * .3, b + (b - a) * .3, *fit_view(ys + ([Ff(x) for x in (a, b)] if Ff else []), pad=.3, q=.03, lo=-1e4, hi=1e4))
    def build(view):
        s = Scene(); s.fill(curve(f, a, b, 300) + [(b, 0), (a, 0)], "c3"); s.line(curve(f, view[0], view[1]), "c1", 3)
        if Ff: s.line(curve(Ff, view[0], view[1]), "c2", 2, (6, 3))
        s.vline(a); s.vline(b); return s
    txt = (f"f(x) = {f.text}\n\n" + (f"Antiderivative:  F(x) = {tree_show(F_)}  (+ C)\n" if F_ is not None else "No closed-form antiderivative found by the rules built in (powers, sums, exp, sin, cos, 1/x, 1/(1+x²), sqrt and linear insides).\n") +
           f"\nDefinite integral from {a:g} to {b:g}:  {val:.10g}\n   found by: {how}\n\nThe shaded area is the integral (area below the x-axis counts negative). The dashed red curve is the antiderivative F: its slope at every x is f(x), and F(b) − F(a) is the area.")
    return Result(build, view0, txt, [("f(x)", "c1")] + ([("F(x)", "c2")] if Ff else []) + [("area", "c3")], title="Integral")


def number_theory(v):
    n = v.int("n", 0, 10 ** 18); N = v.int("N", 20, 900); m = v.int("m", 1, 10 ** 12)
    fac = NT.factor_text(n) if n > 1 else str(n); divs = NT.divisors(n) if 0 < n < 10 ** 12 else []; cols = 20
    primes = {k for k in range(2, N + 1) if NT.is_prime(k)}
    def build(view):
        s = Scene(); rows = -(-N // cols)
        for k in range(1, N + 1):
            r, c = (k - 1) // cols, (k - 1) % cols; x, y = c, -r
            colr = "c2" if k == n else "c3" if k in primes else "c4" if n and k % n == 0 and n > 1 else "c6" if k == 1 else None
            s.rect(x + .05, y - .95, x + .95, y - .05, colr, "border"); s.text(x + .5, y - .5, str(k), "text" if colr else "muted", "center")
        return s
    rows = -(-N // cols)
    txt = (f"n = {n}\n   {fac}\n   prime? {'yes' if NT.is_prime(n) else 'no'}      Euler totient φ(n) = {NT.totient(n) if n > 0 else '—'}      divisors: " + (f"{len(divs)} → {divs[:30]}{' …' if len(divs) > 30 else ''}" if divs else "—") +
           f"\n\nWith m = {m}:  gcd(n, m) = {math.gcd(n, m)},   lcm(n, m) = {math.lcm(n, m)}\n\nThe grid shows 1 … {N}: green = prime (Sieve of Eratosthenes: cross out the multiples of 2, 3, 5 …, what is left is prime), red = n, amber = multiples of n. Primes thin out slowly: {len(primes)} of the first {N} numbers are prime.")
    return Result(build, (-.2, cols + .2, -rows - .2, .2), txt, [], equal=False, title="Number theory")


TOPICS = [
    Topic("calc", "Calculator", "Calculator", "Exact fractions, units, percent, bases, equations, calculus and more, in one box. Type an expression and press Enter.", [], None, view="calc"),
    Topic("units", "Calculator", "Unit conversion", "Convert between about 150 units (length, mass, time, temperature, energy, pressure, speed, data …) and see them side by side.",
          [Field("value", "value", "5", width=8), Field("from", "from", "km", width=8), Field("to", "to", "mi", width=8)], unit_conversion, Slider("value", 0.1, 100, "value"),
          [("km → miles", dict(value="5", **{"from": "km", "to": "mi"})), ("°F → °C", dict(value="98.6", **{"from": "degF", "to": "degC"})), ("kWh → J", dict(value="1", **{"from": "kWh", "to": "J"})), ("GiB → MB", dict(value="1", **{"from": "GiB", "to": "MB"})),
           ("mph → km/h", dict(value="60", **{"from": "mph", "to": "km/h"})), ("psi → bar", dict(value="32", **{"from": "psi", "to": "bar"})), ("pounds → kg", dict(value="150", **{"from": "lb", "to": "kg"})), ("cups → mL", dict(value="2", **{"from": "cup", "to": "mL"}))]),
    Topic("bits", "Calculator", "Number bases & floating point", "See a number as a computer stores it: the 64 bits of a double (sign, exponent, mantissa), and in binary, octal and hex.",
          [Field("n", "number", "0.1", width=18)], bits, None, [("0.1 (not exact!)", dict(n="0.1")), ("1", dict(n="1")), ("-2.5", dict(n="-2.5")), ("π", dict(n="pi")), ("255", dict(n="255")), ("1/3", dict(n="1/3")), ("2^53 + 1", dict(n="2^53")), ("A very small number", dict(n="1e-310"))]),
    Topic("solve", "Calculator", "Equation solver", "Type an equation. See both sides as curves; the solutions are where they cross. Quadratics come out exactly.",
          [Field("eq", "equation", "x^2 - 2 = x", width=30)], equation, None, [("Quadratic", dict(eq="x^2 - 2 = x")), ("√2", dict(eq="x^2 = 2")), ("Trig", dict(eq="cos(x) = x")), ("Exponential", dict(eq="e^x = 3x")), ("Cubic with 3 roots", dict(eq="x^3 - 6x^2 + 11x = 6")), ("No real solution", dict(eq="x^2 + 1 = 0"))]),
    Topic("integral", "Calculator", "Integrals", "The antiderivative (when the built-in rules find it) and the definite integral as a shaded area.",
          [Field("f", "f(x) =", "3x^2 + 2x", width=22), Field("a", "from a", "0", width=6), Field("b", "to b", "2", width=6)], integral, Slider("b", 0.5, 8, "b"),
          [("Polynomial", dict(f="3x^2 + 2x", a="0", b="2")), ("sin x", dict(f="sin(x)", a="0", b="pi")), ("Exponential", dict(f="exp(-x)", a="0", b="4")), ("1/x", dict(f="1/x", a="1", b="e")), ("arctan", dict(f="1/(1+x^2)", a="-3", b="3")), ("No closed form (numerical)", dict(f="exp(-x^2)", a="-2", b="2"))], play=True),
    Topic("numtheory", "Calculator", "Number theory & primes", "Factor a number, list its divisors and see the primes (the sieve of Eratosthenes) in a grid.",
          [Field("n", "n", "360", width=14), Field("m", "m", "84", width=8), Field("N", "grid up to", "200", width=5)], number_theory, Slider("n", 2, 200, "n", True), [("360", dict(n="360")), ("A prime", dict(n="97")), ("A power of 2", dict(n="128")), ("Big semiprime", dict(n="1000036000099")), ("30 (multiples)", dict(n="30"))]),
]
