"""Symbolic antiderivatives for the common cases (powers, sums, constant multiples, exp, sin, cos, sinh, cosh, 1/x, 1/(1+x²), sqrt, and linear insides like sin(3x + 1)), plus numeric integration for everything else."""
import math

from vibesimulation.workspaces.maths.core.expr import N, build, diff, show, simplify, variables


def has(n, v): return v in variables(n)
def num(n): return n[0] == "num"
def B(op, a, b): return ("bin", op, a, b)
def call(f, a): return ("call", f, [a])


def slope_of(u, v):
    """If u is a*v + b return the constant a (a tree), else None."""
    if not has(u, v): return None
    try: du = simplify(diff(u, v))
    except Exception: return None
    return du if not has(du, v) else None


def antiderivative(n, v="x"):
    """Tree of an antiderivative of n with respect to v, or None when no rule applies."""
    r = _int(n, v)
    return simplify(r) if r is not None else None


def _int(n, v):
    k = n[0]
    if not has(n, v): return B("*", n, ("var", v))
    if k == "var": return B("/", B("^", n, N(2)), N(2))
    if k == "neg": a = _int(n[1], v); return ("neg", a) if a is not None else None
    if k == "bin":
        op, a, b = n[1], n[2], n[3]
        if op in "+-":
            x, y = _int(a, v), _int(b, v)
            return B(op, x, y) if x is not None and y is not None else None
        if op == "*":
            if not has(a, v): y = _int(b, v); return B("*", a, y) if y is not None else None
            if not has(b, v): x = _int(a, v); return B("*", b, x) if x is not None else None
            return None
        if op == "/":
            if not has(b, v): x = _int(a, v); return B("/", x, b) if x is not None else None
            if not has(a, v):                                           # c / u
                s = slope_of(b, v)
                if s is not None: return B("*", B("/", a, s), call("ln", call("abs", b)))
                if b[0] == "bin" and b[1] == "+" and _is_one(b[2]) and b[3] == B("^", ("var", v), N(2)) and _is_one(a): return call("atan", ("var", v))
                if b[0] == "bin" and b[1] == "+" and _is_one(b[3]) and b[2] == B("^", ("var", v), N(2)) and _is_one(a): return call("atan", ("var", v))
                if b[0] == "bin" and b[1] == "^" and not has(b[3], v):   # c / u^n  ->  c * u^-n
                    return _int(B("*", a, B("^", b[2], simplify(("neg", b[3])))), v)
                if b[0] == "call" and b[1] == "sqrt": return _int(B("*", a, B("^", b[2][0], N(-0.5))), v)
            return None
        if op == "^":
            if not has(b, v):
                s = slope_of(a, v)
                if s is None: return None
                if num(b) and b[1] == -1: return B("/", call("ln", call("abs", a)), s)
                return B("/", B("^", a, simplify(B("+", b, N(1)))), B("*", simplify(B("+", b, N(1))), s))
            if not has(a, v):                                           # c^u
                s = slope_of(b, v)
                if s is None: return None
                if num(a) and a[1] == math.e: return B("/", n, s)
                return B("/", n, B("*", s, call("ln", a)))
            return None
    if k == "call":
        f, u = n[1], n[2][0]
        if len(n[2]) != 1: return None
        s = slope_of(u, v)
        if s is None: return None
        G = {"sin": ("neg", call("cos", u)), "cos": call("sin", u), "exp": call("exp", u), "sinh": call("cosh", u), "cosh": call("sinh", u), "tan": ("neg", call("ln", call("abs", call("cos", u)))),
             "sqrt": B("/", B("*", N(2), B("^", u, N(1.5))), N(3)), "ln": B("-", B("*", u, call("ln", u)), u), "tanh": call("ln", call("cosh", u))}.get(f)
        if G is None: return None
        return B("/", G, s)
    return None


def _is_one(n): return num(n) and n[1] == 1


def evaluate(tree, v, x):
    try: return build(tree)({v: x})
    except Exception: return math.nan


def definite(f_tree, v, a, b):
    """-> (value, how). Exact antiderivative when one is known, otherwise Simpson's rule (infinite limits are mapped onto [0, 1))."""
    F = antiderivative(f_tree, v)
    g = build(f_tree)
    if F is not None and math.isfinite(a) and math.isfinite(b):
        val = evaluate(F, v, b) - evaluate(F, v, a)
        if math.isfinite(val): return val, "antiderivative " + show(F)
    def fn(x):
        try: return g({v: x})
        except Exception: return math.nan
    if math.isinf(a) or math.isinf(b):
        if math.isinf(a) and math.isinf(b): h = lambda t: (lambda x: fn(x) * (1 + t * t) / (1 - t * t) ** 2 * (1 + t * t) * 0 + fn(t / (1 - t * t)) * (1 + t * t) / (1 - t * t) ** 2)(t); lo, hi = -1.0, 1.0
        elif math.isinf(b): h = lambda t: fn(a + t / (1 - t)) / (1 - t) ** 2; lo, hi = 0.0, 1.0
        else: h = lambda t: fn(b - t / (1 - t)) / (1 - t) ** 2; lo, hi = 0.0, 1.0
        n = 40000; w = (hi - lo) / n; s = sum(h(lo + (i + .5) * w) for i in range(n)) * w
        return s, "numerical (midpoint rule on a stretched interval)"
    n = 4000; w = (b - a) / n; s = fn(a) + fn(b)
    for i in range(1, n): s += (4 if i % 2 else 2) * fn(a + i * w)
    return s * w / 3, "numerical (Simpson's rule)"
