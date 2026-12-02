"""Solving equations for the calculator: one unknown (exact for polynomials up to degree 2, numerical search otherwise) and linear systems (exact, with fractions)."""
import math
from fractions import Fraction as F

from vibesimulation.workspaces.maths.core import calculus as C
from vibesimulation.workspaces.maths.core import linalg as LA
from vibesimulation.workspaces.maths.core import units as UN
from vibesimulation.workspaces.maths.core.expr import ExprError


def free_names(node, known, out=None):
    out = [] if out is None else out; k = node[0]
    if k == "name":
        n = node[1]
        if n not in known and n not in out:
            try: from vibesimulation.workspaces.maths.core import calc as CA; CA.Calc().name(n, {})
            except CA.Unknown: out.append(n)
            except Exception: pass
    elif k in ("neg", "pct", "fact"): free_names(node[1], known, out)
    elif k in ("bin", "cmp"): free_names(node[2], known, out); free_names(node[3], known, out)
    elif k in ("eq", "of"): free_names(node[1], known, out); free_names(node[2], known, out)
    elif k == "to": free_names(node[1], known, out)
    elif k == "call":
        for a in node[2]: free_names(a, known, out)
    elif k == "list":
        for a in node[1]: free_names(a, known, out)
    return out


def residual(calc, node, env):
    """A function of the unknown values -> lhs - rhs."""
    from vibesimulation.workspaces.maths.core import calc as CA
    def r(vals):
        e = dict(env); e.update(vals)
        if node[0] == "eq": return CA.qop("-", calc.ev(node[1], e), calc.ev(node[2], e))
        return calc.ev(node, e)
    return r


def poly_fit(vals):
    """Exact coefficients (low to high) of the polynomial through the points (0, vals[0]) ... if it has degree <= 4 and passes the check points, else None."""
    n = len(vals); xs = list(range(n)); coef = [F(0)] * n
    for i in range(n):                                              # Lagrange form, expanded
        num = [F(1)]; den = F(1)
        for j in range(n):
            if j == i: continue
            num = [F(0)] + num
            for k in range(len(num) - 1): num[k] -= xs[j] * num[k + 1]
            den *= xs[i] - xs[j]
        for k in range(len(num)): coef[k] += vals[i] * num[k] / den
    while coef and coef[-1] == 0: coef.pop()
    return coef or [F(0)]


def sqrt_text(n):
    """Exact text of sqrt(n) for a positive Fraction: 3, 2√5, √7/2 ..."""
    if n.denominator != 1:
        t = sqrt_text(F(n.numerator * n.denominator)); return t + f"/{n.denominator}" if n.denominator != 1 else t
    k = int(n); out = 1
    for p in range(2, int(k ** .5) + 1):
        while k % (p * p) == 0: k //= p * p; out *= p
    return (str(out) if k == 1 else (f"{out}" if out != 1 else "") + f"√{k}")


def fnum(x): return f"{x.numerator}/{x.denominator}" if isinstance(x, F) and x.denominator != 1 else (str(x.numerator) if isinstance(x, F) else f"{x:.10g}")


def sq_parts(D):
    """D (a positive integer) = out^2 * rad with rad square-free -> (out, rad)."""
    out, k = 1, D
    for p in range(2, int(D ** .5) + 2):
        while p * p <= k and k % (p * p) == 0: k //= p * p; out *= p
    return out, k


def solve_poly(coef, var):
    deg = len(coef) - 1
    if deg == 0: return "every value works" if coef[0] == 0 else "no solution (the equation is never true)"
    if deg == 1: x = -coef[0] / coef[1]; return f"{var} = {fnum(x)}" + (f"  ≈ {float(x):.10g}" if x.denominator != 1 else "")
    if deg == 2:
        c, b, a = coef; D = b * b - 4 * a * c; two = 2 * a
        if D == 0: x = -b / two; return f"{var} = {fnum(x)}   (a double root)"
        if D > 0:
            s = sqrt_text(D); exact = s.isdigit()
            if exact: r1, r2 = sorted(((-b + int(s)) / two, (-b - int(s)) / two)); return f"{var} = {fnum(r1)}  or  {var} = {fnum(r2)}"
            x1, x2 = sorted(((-float(b) + math.sqrt(D)) / float(two), (-float(b) - math.sqrt(D)) / float(two)))
            L = math.lcm(a.denominator, b.denominator, c.denominator); ai, bi, ci = int(a * L), int(b * L), int(c * L); out, rad = sq_parts(bi * bi - 4 * ai * ci); g = math.gcd(math.gcd(abs(bi), out), 2 * abs(ai))
            nb, no, nd = -bi // g, out // g, 2 * ai // g
            if nd < 0: nb, nd = -nb, -nd
            rt = f"{no if no != 1 else ''}√{rad}"
            ex = (f"({nb} ± {rt})" if nb else f"±{rt}") + (f" / {nd}" if nd != 1 else "")
            return f"{var} = {ex}  ≈  {x1:.10g}  or  {x2:.10g}"
        re_, im = -float(b) / float(two), math.sqrt(-D) / abs(float(two)); return f"{var} = {re_:.10g} ± {im:.10g}i   (no real solutions)"
    f = lambda x: sum(float(c) * x ** k for k, c in enumerate(coef))
    for span in (10, 100, 1e4):
        rts = C.roots(f, -span, span, 20000)
        if rts: break
    else: rts = []
    exact = [r for r in (F(r).limit_denominator(1000) for r in rts) if sum(c * r ** k for k, c in enumerate(coef)) == 0]
    return (" or ".join(f"{var} ≈ {r:.10g}" for r in rts) + (f"   (exact: {', '.join(fnum(x) for x in exact)})" if exact else "")) if rts else "no real solutions found (degree 3+: only real roots are searched)"


def solve_nodes(calc, args, texts, env, auto=False):
    from vibesimulation.workspaces.maths.core import calc as CA
    eqs = [a for a in args if a[0] in ("eq",) or (a[0] != "name" and True)]
    names_given = [a[1] for a in args if a[0] == "name" and a[1] not in env]
    if args and args[-1][0] == "name" and len(args) > 1 and args[-1][1] not in env and not names_given[:0]: eqs = args[:-1]; chosen = [args[-1][1]]
    else: eqs = [a for a in args]; chosen = []
    free = []
    for e in eqs: free_names(e, set(env), free)
    unknowns = chosen or sorted(free)
    if not unknowns: raise ExprError("there is no unknown to solve for (write something like  solve(x^2 = 4)  or  2x + 1 = 7)")
    if len(eqs) == 1 and len(unknowns) == 1: return CA.Sym(solve_one(calc, eqs[0], unknowns[0], env))
    if len(eqs) == len(unknowns): return CA.Sym(solve_system(calc, eqs, unknowns, env))
    raise ExprError(f"{len(eqs)} equation(s) and {len(unknowns)} unknown(s) ({', '.join(unknowns)}): I need as many equations as unknowns")


def solve_one(calc, node, var, env):
    r = residual(calc, node, env); head = ""
    try: vals = [r({var: F(x)}) for x in range(0, 9)]
    except ExprError: vals = None
    if vals and all(isinstance(v, F) for v in vals):
        coef = poly_fit(vals[:6])
        if len(coef) <= 5 and all(sum(c * F(x) ** k for k, c in enumerate(coef)) == vals[x] for x in range(0, 9)):
            return head + solve_poly(coef, var)
    def f(x):
        try:
            v = r({var: x}); v = v.v if isinstance(v, UN.Quantity) else v
            return float(v) if not isinstance(v, complex) else math.nan
        except Exception: return math.nan
    found = []
    for span, n in ((10, 8000), (1000, 40000), (1e5, 80000)):
        found = C.roots(f, -span, span, n)
        if found: break
    if not found: return head + "no real solution found between −100000 and 100000"
    return head + "  or  ".join(f"{var} ≈ {x:.10g}" for x in found[:12]) + (" …" if len(found) > 12 else "")


def solve_system(calc, eqs, unknowns, env):
    n = len(unknowns); rs = [residual(calc, e, env) for e in eqs]
    def at(vec): return [r(dict(zip(unknowns, vec))) for r in rs]
    try:
        z = at([F(0)] * n); cols = [at([F(1) if i == j else F(0) for i in range(n)]) for j in range(n)]; test = [F(2 + i * 3, 2) for i in range(n)]; t = at(test)
        if not all(isinstance(v, F) for v in z + t + [x for c in cols for x in c]): raise ExprError("")
    except ExprError: raise ExprError("systems of several unknowns must be linear (numbers times the unknowns, no products or functions of them)")
    A = [[cols[j][i] - z[i] for j in range(n)] for i in range(n)]; b = [-z[i] for i in range(n)]
    if any(sum(A[i][j] * test[j] for j in range(n)) - b[i] != t[i] for i in range(n)): raise ExprError("systems of several unknowns must be linear (the equations are not)")
    res, red, steps = LA.solve([A[i] + [b[i]] for i in range(n)])
    if res[0] == "unique": return ",   ".join(f"{u} = {fnum(x)}" for u, x in zip(unknowns, res[1]))
    return "no solution (the equations contradict each other)" if res[0] == "none" else f"infinitely many solutions ({res[1]} free variable{'s' if res[1] != 1 else ''})"
