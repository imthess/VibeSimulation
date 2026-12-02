"""Numbers behind the calculus pictures: slopes, areas, roots, extremes, Taylor polynomials. Plain Python, no libraries."""
import math


def finite(v): return isinstance(v, (int, float)) and math.isfinite(v)


def slope(f, x, h=1e-5): return (f(x + h) - f(x - h)) / (2 * h)


def riemann(f, a, b, n, mode="left"):
    """(sum, rectangles) with rectangles as (x0, x1, height). mode: left, right, mid, trap (trapezoid heights are the left value; see trapezoids)."""
    n = max(1, int(n)); w = (b - a) / n; rects, total = [], 0.0
    for i in range(n):
        x0, x1 = a + i * w, a + (i + 1) * w
        h = {"left": f(x0), "right": f(x1), "mid": f((x0 + x1) / 2)}.get(mode, (f(x0) + f(x1)) / 2)
        rects.append((x0, x1, h)); total += h * w
    return total, rects


def simpson(f, a, b, n=2000):
    n += n % 2; w = (b - a) / n; s = f(a) + f(b)
    for i in range(1, n): s += (4 if i % 2 else 2) * f(a + i * w)
    return s * w / 3


def bisect(f, a, b, tol=1e-12, it=200):
    fa, fb = f(a), f(b)
    if fa == 0: return a
    if fb == 0: return b
    if not (finite(fa) and finite(fb)) or fa * fb > 0: return None
    for _ in range(it):
        m = (a + b) / 2; fm = f(m)
        if fm == 0 or (b - a) / 2 < tol: return m
        if fa * fm < 0: b, fb = m, fm
        else: a, fa = m, fm
    return (a + b) / 2


def roots(f, a, b, n=2000):
    """Every sign change of f on [a, b] (a jump through a pole is not a root)."""
    out, xs = [], [a + (b - a) * i / n for i in range(n + 1)]; ys = [f(x) for x in xs]
    for i in range(n):
        y0, y1 = ys[i], ys[i + 1]
        if not (finite(y0) and finite(y1)): continue
        if y0 == 0: out.append(xs[i])
        elif y0 * y1 < 0:
            r = bisect(f, xs[i], xs[i + 1])
            if r is not None and abs(f(r)) < 1e-6 * max(1, abs(y0), abs(y1)): out.append(r)
    if finite(ys[-1]) and ys[-1] == 0: out.append(xs[-1])
    return sorted(set(round(r, 10) for r in out))


def newton(f, df, x0, steps=12, tol=1e-12):
    """The list of guesses x0, x1, ... (stops when the step is tiny or the slope is zero)."""
    xs = [x0]
    for _ in range(steps):
        d = df(xs[-1])
        if not finite(d) or d == 0: break
        nx = xs[-1] - f(xs[-1]) / d
        if not finite(nx): break
        xs.append(nx)
        if abs(nx - xs[-2]) < tol: break
    return xs


def extremes(f, df, a, b):
    """Turning points of f on [a, b]: (x, y, 'min'|'max'|'flat') found as the roots of f'."""
    out = []
    for x in roots(df, a, b):
        h = (b - a) * 1e-4; l, r = f(x - h), f(x + h); y = f(x)
        if not (finite(l) and finite(r) and finite(y)): continue
        out.append((x, y, "min" if l > y < r else "max" if l < y > r else "flat"))
    return out


def taylor(f_formula, x0, degree):
    """Coefficients c_k of the Taylor polynomial at x0 (so p(x) = sum c_k (x - x0)^k), from exact derivatives. None if it cannot differentiate."""
    from vibesimulation.workspaces.maths.core.expr import ExprError
    coef, g = [], f_formula
    try:
        for k in range(degree + 1):
            v = g(x0)
            if not finite(v): return None
            coef.append(v / math.factorial(k))
            if k < degree: g = g.derivative()
    except ExprError: return None
    return coef


def poly(coef, x0):
    def p(x):
        t, s = x - x0, 0.0
        for c in reversed(coef): s = s * t + c
        return s
    return p


def poly_text(coef, x0=0.0, digits=4):
    terms = []
    for k, c in enumerate(coef):
        if abs(c) < 1e-12: continue
        base = "x" if x0 == 0 else f"(x - {x0:g})" if x0 > 0 else f"(x + {-x0:g})"
        mono = "" if k == 0 else base if k == 1 else f"{base}^{k}"
        terms.append(f"{c:.{digits}g}" + (" " + mono if mono else ""))
    return " + ".join(terms).replace("+ -", "- ") or "0"
