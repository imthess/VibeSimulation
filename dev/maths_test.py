"""1.6.0 Mathematics engine: formulas parse safely, derivatives agree with numeric slopes, calculus/linear-algebra/statistics/ODE results match known answers, every topic and example computes."""
import math, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from fractions import Fraction
from vibesimulation.workspaces.maths.core import calculus as C, linalg as L, ode, stats as S
from vibesimulation.workspaces.maths.core.expr import ExprError, Formula
from vibesimulation.workspaces.maths.topics import TOPICS
from vibesimulation.workspaces.maths.topics.base import Values
fails = []
def check(ok, what):
    if not ok: fails.append(what); print("FAIL", what)
def near(a, b, tol=1e-6): return abs(a - b) <= tol * max(1, abs(b))

# parsing
for text, x, want in (("2x^2 - 3", 2, 5), ("-x^2", 3, -9), ("2^-x", 1, .5), ("3sin(pi/2)", 0, 3), ("(x+1)(x-1)", 3, 8), ("x sin x", math.pi / 2, math.pi / 2), ("2^3^2", 0, 512), ("ln(e)+log(100, 10)", 0, 3), ("x²", 4, 16), ("5 % 3" if False else "7/2", 0, 3.5), ("sqrt(16)+abs(-2)", 0, 6), ("1/x", 0, math.inf)):
    try: got = Formula(text)(x)
    except ExprError as e: got = e
    check(got == want or (isinstance(got, float) and near(got, want)), f"parse {text!r} at {x}: {got} != {want}")
for bad in ("2+", "sin", "foo(1)", "1 $ 2", "(1+2", "__import__('os')", "x.real", "open(1)", "", "2 3 )"):
    try: Formula(bad); check(False, f"{bad!r} should be refused")
    except ExprError: pass
check(math.isnan(Formula("sqrt(x)")(-1)) and math.isnan(Formula("ln(x)")(0 - 1)), "domain errors give nan, not exceptions")
check(Formula("a*x + b", a=2, b=1)(3) == 7, "constants")

# derivatives against central differences, at several points
random.seed(5)
for text in ("x^3", "sin(x)*cos(x)", "exp(-x^2)", "ln(x)/x", "sqrt(1+x^2)", "x^x", "tan(x)", "2^x", "atan(x)", "sinh(x)/cosh(x)", "1/(1+x^2)", "x*exp(x)", "(x^2+1)^3", "acos(x/3)", "log(x,2)", "abs(x)"):
    f = Formula(text); d = f.derivative()
    for _ in range(6):
        x0 = random.uniform(0.3, 2.5); want = C.slope(f, x0, 1e-6)
        check(near(d(x0), want, 1e-4), f"d/dx {text} at {x0:.2f}: {d(x0)} vs {want}")
check(Formula("x^3").derivative().text == "3 * x^2", "derivative text of x^3")
check(Formula("5").derivative().text == "0", "derivative of constant")
try: Formula("gamma(x)").derivative(); check(False, "gamma has no symbolic derivative")
except ExprError: pass

# calculus
check(near(C.simpson(Formula("sin(x)"), 0, math.pi), 2, 1e-9), "Simpson of sin")
tot, rects = C.riemann(Formula("x^2"), 0, 3, 3000, "mid"); check(near(tot, 9, 1e-6) and len(rects) == 3000, "midpoint sum")
check(C.riemann(Formula("x"), 0, 1, 1, "left")[0] == 0 and C.riemann(Formula("x"), 0, 1, 1, "right")[0] == 1 and C.riemann(Formula("x"), 0, 1, 1, "trap")[0] == .5, "left/right/trapezoid sums")
check([round(r, 6) for r in C.roots(Formula("x^2-2"), -5, 5)] == [-1.414214, 1.414214], "roots of x^2-2")
check(C.roots(Formula("1/x"), -3, 3) == [], "a pole is not a root")
check(len(C.roots(Formula("sin(x)"), 0, 10 * math.pi)) >= 10, "roots of sin")
f = Formula("x^2 - 2"); xs = C.newton(f, f.derivative(), 3); check(near(xs[-1], math.sqrt(2), 1e-12) and len(xs) < 10, "Newton")
ex = C.extremes(Formula("x^3-3x"), Formula("x^3-3x").derivative(), -3, 3); check([(round(x), k) for x, _, k in ex] == [(-1, "max"), (1, "min")], f"extremes {ex}")
co = C.taylor(Formula("exp(x)"), 0, 5); check(all(near(c, 1 / math.factorial(k)) for k, c in enumerate(co)), "Taylor of exp")
check(near(C.poly(C.taylor(Formula("sin(x)"), 0, 9), 0)(1), math.sin(1), 1e-6), "Taylor sin value")
check(C.taylor(Formula("ln(x)"), 0, 3) is None, "Taylor refuses where undefined")

# linear algebra
A = L.parse_matrix("2 1 5; 1 -1 1"); res, red, steps = L.solve(A); check(res == ("unique", [Fraction(2), Fraction(1)]) and steps, "2x2 system")
check(L.solve(L.parse_matrix("1 1 2; 2 2 7"))[0][0] == "none", "inconsistent system"); check(L.solve(L.parse_matrix("1 1 2; 2 2 4"))[0] == ("infinite", 1), "dependent system")
r3 = L.solve(L.parse_matrix("1 1 1 6; 0 2 5 -4; 2 5 -1 27"))[0]; check(r3 == ("unique", [Fraction(5), Fraction(3), Fraction(-2)]), f"3x3 system {r3}")
check(L.det(L.parse_matrix("1 2; 3 4")) == -2 and L.det(L.parse_matrix("2 0 0; 0 3 0; 0 0 4")) == 24 and L.det(L.parse_matrix("1 2; 2 4")) == 0, "determinants")
lam, vecs = L.eigen2(2, 1, 1, 2); check(sorted(round(l, 9) for l in lam) == [1, 3] and len(vecs) == 2, "eigenvalues 3 and 1")
lam, vecs = L.eigen2(0, -1, 1, 0); check(vecs == [] and abs(lam[0].imag - 1) < 1e-12, "rotation has complex eigenvalues")
for bad in ("1 2; 3", "1 a; 2 3", ""):
    try: L.parse_matrix(bad); check(False, f"matrix {bad!r} should be refused")
    except ValueError: pass

# statistics
check(near(S.normal_cdf(1.96, 0, 1), .9750021, 1e-6) and near(S.normal_pdf(0, 0, 1), 1 / math.sqrt(math.tau)), "normal")
check(near(sum(S.binom_pmf(k, 20, .3) for k in range(21)), 1) and near(S.binom_pmf(2, 4, .5), .375), "binomial"); check(near(sum(S.poisson_pmf(k, 4) for k in range(80)), 1) and near(S.poisson_pmf(0, 2), math.exp(-2)), "poisson")
m, c, r2, r = S.regression([(1, 3), (2, 5), (3, 7)]); check(near(m, 2) and near(c, 1) and near(r2, 1), "perfect line")
s = S.summary([2, 4, 4, 4, 5, 5, 7, 9]); check(near(s["mean"], 5) and near(s["sd"], 2.13809, 1e-5) and s["median"] == 4.5, "summary")
check(S.parse_pairs("1,2; 3 4\n5,6") == [(1, 2), (3, 4), (5, 6)], "pairs")

# differential equations
check(near(ode.rk4(lambda x, y: y, 0, 1, 1, 100)[-1][1], math.e, 1e-8), "RK4 on y' = y"); e = ode.euler(lambda x, y: y, 0, 1, 1, 1000)[-1][1]; check(abs(e - math.e) < 2e-3 and abs(e - math.e) > 1e-6, "Euler is close but not exact")


# 1.6.1: complex numbers, limits, sequences, contours, surfaces
import cmath
from vibesimulation.workspaces.maths.core import contour
from vibesimulation.workspaces.maths.core.cexpr import ComplexFormula, fmt as cfmt
from vibesimulation.workspaces.maths.core.scene import surface_grid
def T(key, **kw):
    t = next(t for t in TOPICS if t.key == key); vals = t.defaults(); vals.update(kw); return t.compute(Values(t, vals))
check(abs(ComplexFormula("sqrt(-4)", ())() - 2j) < 1e-12 and abs(ComplexFormula("e^(i*pi)", ())() + 1) < 1e-12 and ComplexFormula("(1+2i)(3-i)", ())() == 5 + 5j, "complex formulas")
check(abs(ComplexFormula("conj(z)*z")(3 + 4j) - 25) < 1e-12 and cmath.isnan(ComplexFormula("1/z")(0)), "complex z, conj, division by zero is nan")
check(cfmt(3 + 2j) == "3 + 2i" and cfmt(1 - 1j) == "1 - i" and cfmt(-2j) == "-2i" and cfmt(2.5) == "2.5", "complex text")
for bad in ("2 +", "foo(1)", "__import__('os')", "z.real"):
    try: ComplexFormula(bad, ("z",)); check(False, f"complex {bad!r} should be refused")
    except ExprError: pass
r = T("cplx", z1="8", op="Roots", n="3"); check("w0 = 2" in r.text and "-1 + 1.7321i" in r.text, "cube roots of 8")
r = T("cplx", z1="i", z2="i", op="Multiply"); check("= -1" in r.text, "i times i")
r = T("cplx", z1="1 + i", op="Power", n="8"); check("z₁^8 = 16" in r.text, "(1+i)^8 = 16")
check("= 5 - i" in T("cplx").text, "(3+2i)(1-i)")
for expr, text in (("sin(x)/x", "= 1"), ("(x^2-1)/(x-1)", "= 2"), ("abs(x)/x", "jump"), ("1/x", "to −∞"), ("1/x^2", "+∞"), ("sin(1/x)", "does not exist")):
    a = "1" if "x-1" in expr else "0"; check(text in T("limit", f=expr, a=a).text or (expr == "1/x" and "does not exist" in T("limit", f=expr, a=a).text), f"limit {expr} at {a}")
check("= 2" in T("limit", f="(2x+1)/(x-3)", a="inf").text and "+∞" in T("limit", f="x^2", a="inf").text and "= 0" in T("limit", f="1/x", a="-inf").text, "limits at infinity")
d = T("limit", f="x^2", a="3", eps="0.5").text; import re; dl = float(re.search(r"about δ = ([0-9.e-]+)", d).group(1)); check(0.07 < dl < 0.09, f"epsilon-delta for x^2 at 3: delta {dl}")    # |x^2-9|<0.5 near 3 -> delta about 0.0825
check("0.5" in T("limit", f="(1-cos(x))/x^2", a="0").text, "limit (1-cos x)/x^2")
check("approaches 1.644" in T("seq", a="1/n^2").text, "sum 1/n^2"); check("does NOT settle" in T("seq", a="1/n").text, "harmonic series diverges"); check("approaches 0.693" in T("seq", a="(-1)^(n+1)/n").text, "alternating harmonic")
check("approaches 2.71" in T("seq", a="(1+1/n)^n", mode="Sequence").text, "(1+1/n)^n"); check("does NOT settle" in T("seq", a="(-1)^n", mode="Sequence").text, "(-1)^n bounces"); check("approaches 1" in T("seq", a="0.5^n").text, "geometric")
vals, xs, ys = contour.sample(lambda x, y: x * x + y * y, (-2, 2, -2, 2), 80); segs = contour.segments(vals, xs, ys, 1.0)
check(len(segs) > 60 and all(abs(math.hypot(*p) - 1) < 0.02 for sg in segs for p in sg), "contour of x^2+y^2 = 1 is a unit circle"); check(len(contour.levels(vals, 5)) == 5, "contour levels")
g = surface_grid(lambda x, y: x * y, -1, 1, -1, 1, 10); check(len(g) == 11 and len(g[0]) == 11 and g[10][10][2] == 1 and math.isnan(surface_grid(lambda x, y: math.nan, 0, 1, 0, 1, 2)[0][0][2]), "surface grid")
r = T("psurface"); pts = [p for row in r.surface.grid for p in row]; check(all(abs((math.hypot(p[0], p[1]) - 2) ** 2 + p[2] ** 2 - 1) < 1e-9 for p in pts), "torus points lie on the torus")
r = T("psurface", fx="cos(v)*cos(u)", fy="cos(v)*sin(u)", fz="sin(v)", v0="-pi/2", v1="pi/2"); check(all(abs(sum(c * c for c in p) - 1) < 1e-9 for row in r.surface.grid for p in row), "sphere points have radius 1")
r = T("levels", f="x^2 + 3y^2", x0="1", y0="2"); check("∂f/∂x = 2x" in r.text and "gradient ∇f = (2, 12)" in r.text, "gradient of x^2+3y^2 at (1,2)")

# every topic and example computes, builds and has words; the full run also stays quick
import time; t0 = time.time(); n = 0
for t in TOPICS:
    if t.view: continue
    for vals in [t.defaults()] + [{**t.defaults(), **p[1]} for p in t.presets]:
        try:
            r = t.compute(Values(t, vals)); sc = r.surface if r.surface else (r.build(r.view, (900, 340)) if r.pixels else r.build(r.view)); n += 1
            check(r.text and (r.surface or sc.items) and len(r.view) == 4 and r.view[1] > r.view[0] and r.view[3] > r.view[2], f"{t.key} {vals}")
        except Exception as e: check(False, f"{t.key} {vals}: {type(e).__name__} {e}")
check(len({t.key for t in TOPICS}) == len(TOPICS), "topic keys are unique")
# 1.6.2: the calculator engine
from vibesimulation.workspaces.maths.core.calc import calculate
def C(text, **kw): a = calculate(text, **kw); return a.error and ("ERR " + a.error) or a.text
for text, want in (("1+2*3", "7"), ("0.1+0.2", "0.3"), ("7/3", "7/3"), ("2^100", "1267650600228229401496703205376"), ("5!", "120"), ("10%", "0.1"), ("200+10%", "220"), ("100 + 5% - 10%", "94.5"), ("50% of 80", "40"), ("20 + 15% of 200", "50"),
                   ("5 km to mi", "3.10685596119 mi"), ("1 mi to km", "1.609344 km"), ("2 ft + 3 inch", "2.25 ft"), ("5 km / 2 h", "2.5 km/h"), ("10 m / 2 s", "5 m/s"), ("1 J / 1 N", "1 m"), ("30 min to h", "0.5 h"), ("1 kWh to J", "3600000 J"), ("1 GiB to MB", "1073.741824 MB"),
                   ("100 km/h to mph", "62.1371192237 mph"), ("72 °F to °C", "22.2222222222 °C"), ("100 degF to degC", "37.7777777778 °C"), ("0 degC to K", "273.15 K"), ("pi to deg", "180°"), ("255 to hex", "0xFF"), ("0xFF + 0b101", "260"), ("10 to bin", "0b1010"),
                   ("1/3 to fraction", "1/3"), ("0.75 to fraction", "3/4"), ("12 to roman", "XII"), ("1234567 to sci", "1.234567×10^6"), ("sqrt(16)", "4"), ("sqrt(-4)", "2i"), ("sqrt(2)^2", "2"), ("e^(i*pi)", "-1"), ("log10(1000)", "3"), ("log(8, 2)", "3"), ("ln(e)", "1"),
                   ("gcd(12,18)", "6"), ("lcm(4,6)", "12"), ("factor(360)", "360 = 2^3 × 3^2 × 5"), ("isprime(97)", "true"), ("mean(1,2,3,4)", "2.5"), ("median([5,3,1])", "3"), ("sum(k^2, k, 1, 10)", "385"), ("product(k, k, 1, 5)", "120"),
                   ("binomial(10,3)", "120"), ("round(2.567, 2)", "2.57"), ("2^10 mod 7", "2"), ("1/2x", None), ("2x = 8", "x = 4"), ("solve(x^2-4=0)", "x = -2  or  x = 2"), ("x^2-5x+6=0", "x = 2  or  x = 3"), ("x^2 - 2 = 0", "x = ±√2  ≈  -1.414213562  or  1.414213562"),
                   ("x^2+x-1=0", "x = (-1 ± √5) / 2  ≈  -1.618033989  or  0.6180339887"), ("x^3-6x^2+11x-6=0", "x ≈ 1 or x ≈ 2 or x ≈ 3   (exact: 1, 2, 3)"), ("solve(x+y=3, x-y=1)", "x = 2,   y = 1"), ("x+1=x+2", "no solution (the equation is never true)"),
                   ("diff(x^3, x, 2)", "12"), ("integrate(x^2, x, 0, 3)", "9"), ("limit(sin(x)/x, x, 0)", "1"), ("12345678901234567890 * 98765432109876543210", "1219326311370217952237463801111263526900")):
    got = C(text); check(got == want if want is not None else got.startswith("ERR"), f"calc {text!r}: {got!r} != {want!r}")
check(C("sin(30)", angle="deg") == "0.5" and C("asin(0.5)", angle="deg").startswith("30") and C("cos(pi)") == "-1", "angle modes")
check("-cos(x) + C" in C("integrate(sin(x), x)") and "3 * x^2" in C("diff(x^3, x)"), "symbolic diff / integrate")
for bad in ("5 km + 3 s", "1/0", "3 apples", "5 to km", "(1+", "sqrt(", "__import__('os')", "factor(x)", "solve(x^2 = y)"):
    check(C(bad).startswith("ERR"), f"calc refuses {bad!r}: {C(bad)!r}")
check(calculate("a * 2", variables={"a": calculate("21").value}).text == "42", "variables")
check(calculate("x^2 + 1").error and getattr(calculate("x^2 + 1"), "plot", None) == "x^2 + 1", "free x offers a plot")
from vibesimulation.workspaces.maths.core import numtheory as NT
check(NT.factorize(1000036000099) == {1000003: 1, 1000033: 1} and NT.is_prime(1000003) and NT.totient(36) == 12 and NT.divisors(28) == [1, 2, 4, 7, 14, 28] and NT.fib(50) == 12586269025 and NT.nth_prime(100) == 541, "number theory")
check(time.time() - t0 < 20, f"all examples in {time.time() - t0:.1f}s")
# bad entries give a plain message, never a crash
for key, field, text in (("deriv", "f", "x^^"), ("area", "b", "-5"), ("quad", "a", "0"), ("normal", "sd", "0"), ("matrix", "m", "1 2 3"), ("regress", "data", "1"), ("newton", "x0", "abc"), ("fourier", "n", "0"), ("cplx", "z1", "2 +"), ("limit", "a", "abc"), ("seq", "a", "1/(n-1)"), ("surface", "R", "0"), ("psurface", "u1", "-1"), ("domain", "f", "z^^"), ("levels", "f", "x +")):
    t = next(t for t in TOPICS if t.key == key); vals = t.defaults(); vals[field] = text
    try: t.compute(Values(t, vals)); check(False, f"{key}.{field}={text!r} should be refused")
    except (ExprError, ValueError): pass
print(f"maths_test: {n} topic examples drew;", "ALL OK" if not fails else f"{len(fails)} failed"); sys.exit(1 if fails else 0)
