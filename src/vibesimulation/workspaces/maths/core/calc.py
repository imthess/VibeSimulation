"""The calculator engine (a pocket Qalculate): exact fractions, units and conversions, percent, number bases, equations, derivatives, integrals, sums and more.
calculate("5 km/h to m/s") -> Answer.  Everything is parsed by hand (calcparse.py); nothing is evaluated as code."""
import cmath
import math
import statistics
from fractions import Fraction as F

from vibesimulation.workspaces.maths.core import integrate as INT
from vibesimulation.workspaces.maths.core import numtheory as NT
from vibesimulation.workspaces.maths.core import units as UN
from vibesimulation.workspaces.maths.core.calcparse import parse
from vibesimulation.workspaces.maths.core.cexpr import fmt as cfmt
from vibesimulation.workspaces.maths.core.expr import ExprError, Formula, show as tree_show
from vibesimulation.workspaces.maths.core.units import Quantity

PHI = (1 + 5 ** .5) / 2
CONST = {"pi": math.pi, "e": math.e, "tau": math.tau, "phi": PHI, "inf": math.inf, "infinity": math.inf, "nan": math.nan, "i": 1j, "euler_gamma": 0.5772156649015329}
FORMS = {"hex", "bin", "oct", "dec", "fraction", "frac", "sci", "scientific", "eng", "percent", "roman", "float", "decimal"}


class Unknown(ExprError):
    def __init__(self, name): super().__init__(f"“{name}” is not a known variable, constant, unit or function"); self.name = name


class Show:
    """How to write a quantity: its unit label, the factor of that unit in base units, and an offset (temperature scales)."""
    def __init__(self, label, factor, offset=0): self.label, self.factor, self.offset = label, factor, offset


class Sym:
    """A symbolic result such as the derivative 2x."""
    def __init__(self, text): self.text = text


class Form:
    def __init__(self, value, form): self.value, self.form = value, form


class OffsetUnit:
    def __init__(self, name, factor, dims, off): self.name, self.factor, self.dims, self.off = name, factor, dims, off


# ---------- exact / inexact numbers
def isnum(x): return isinstance(x, (F, float, complex, int)) and not isinstance(x, bool)
def tof(x):
    x = x.v if isinstance(x, Quantity) else x
    return complex(x) if isinstance(x, complex) else float(x)
def real(x):
    x = x.v if isinstance(x, Quantity) else x
    if isinstance(x, complex):
        if abs(x.imag) < 1e-12 * max(1, abs(x.real)): return x.real
        raise ExprError("this needs a real number")
    return x
def norm(x):
    if isinstance(x, bool): return x
    if isinstance(x, int): return F(x)
    if isinstance(x, complex) and x.imag == 0 and not isinstance(x, bool): return x
    if isinstance(x, float) and x.is_integer() and abs(x) < 1e15: return x
    return x


def coerce(a, b):
    if isinstance(a, complex) or isinstance(b, complex): return complex(a), complex(b)
    if isinstance(a, float) or isinstance(b, float): return float(a), float(b)
    return F(a), F(b)


def iroot(n, k):
    """Exact integer k-th root of n >= 0 or None."""
    if n < 2: return n
    r = round(n ** (1.0 / k)) if n < 2 ** 1000 else int(round(math.exp(math.log(n) / k)))
    for c in (r - 1, r, r + 1):
        if c >= 0 and c ** k == n: return c
    return None


def power(a, b):
    if isinstance(a, F) and isinstance(b, F):
        if b.denominator == 1:
            e = int(b)
            if a == 0 and e < 0: raise ExprError("division by zero")
            if abs(e) * max(1, a.numerator.bit_length(), a.denominator.bit_length()) > 200000: return float(a) ** e if abs(e) < 10 ** 6 else math.inf
            return a ** e
        if a >= 0:
            rn, rd = iroot(a.numerator, b.denominator), iroot(a.denominator, b.denominator)
            if rn is not None and rd is not None: return F(rn, rd) ** b.numerator
        elif b.denominator % 2 == 1:
            r = power(-a, b); return -r if b.numerator % 2 == 1 else r
    x, y = coerce(a, b)
    try:
        r = x ** y
        if isinstance(r, complex) and abs(r.imag) < 1e-15 * max(1, abs(r.real)) and not isinstance(x, complex): return r.real
        return r
    except ZeroDivisionError: raise ExprError("division by zero")
    except OverflowError: return math.inf


def arith(op, a, b):
    if op == "+": x, y = coerce(a, b); return x + y
    if op == "-": x, y = coerce(a, b); return x - y
    if op == "*": x, y = coerce(a, b); return x * y
    if op == "/":
        x, y = coerce(a, b)
        if y == 0: raise ExprError("division by zero")
        return x / y
    if op == "^": return power(a, b)
    if op == "mod":
        a, b = real(a), real(b)
        if b == 0: raise ExprError("division by zero")
        return a % b if isinstance(a, F) and isinstance(b, F) else float(a) % float(b)
    raise ExprError(f"unknown operator {op}")


# ---------- quantities
def q_of(x): return x if isinstance(x, Quantity) else Quantity(x, UN.NONE)
def compound(a, b, op):
    if a is None and b is None: return None
    la = a or Show("", 1); lb = b or Show("", 1)
    if op == "*": return Show((la.label + "·" + lb.label).strip("·"), la.factor * lb.factor) if (a and b) else (a or b)
    if not b: return a
    if not a: return Show(f"1/{lb.label}" if "/" not in lb.label and "·" not in lb.label else f"1/({lb.label})", 1 / lb.factor)
    return Show(f"{la.label}/{lb.label}" if "/" not in lb.label and "·" not in lb.label else f"{la.label}/({lb.label})", la.factor / lb.factor)


def qop(op, a, b):
    if isinstance(a, OffsetUnit) or isinstance(b, OffsetUnit):
        if op == "*" and isnum(a) and isinstance(b, OffsetUnit): return Quantity((a + b.off) * b.factor if not isinstance(a, float) else (a + float(b.off)) * float(b.factor), b.dims, Show(b.name, b.factor, b.off))
        raise ExprError("write a number before °C / °F, e.g. 20 °C")
    qa, qb = isinstance(a, Quantity), isinstance(b, Quantity)
    if not qa and not qb: return norm(arith(op, a, b))
    A, Bq = q_of(a), q_of(b)
    if op in "+-":
        if A.dims != Bq.dims: raise ExprError(f"cannot {'add' if op == '+' else 'subtract'} {UN.base_text(A.dims) or 'a number'} and {UN.base_text(Bq.dims) or 'a number'}: the units differ")
        return Quantity(arith(op, A.v, Bq.v), A.dims, A.show or Bq.show)
    if op == "*": return fold(Quantity(arith("*", A.v, Bq.v), UN.mul(A.dims, Bq.dims), compound(A.show, Bq.show, "*")))
    if op == "/":
        if A.dims == Bq.dims and not (qa and qb and (A.show or Bq.show) and not A.scalar): pass
        return fold(Quantity(arith("/", A.v, Bq.v), UN.div(A.dims, Bq.dims), compound(A.show, Bq.show, "/")))
    if op == "^":
        if qb: raise ExprError("an exponent cannot have a unit")
        n = real(b)
        if isinstance(n, F) and n.denominator == 1:
            k = int(n); sh = A.show and Show(f"{A.show.label}^{k}" if "/" not in A.show.label and "·" not in A.show.label else f"({A.show.label})^{k}", A.show.factor ** k)
            return fold(Quantity(power(A.v, b), UN.pw(A.dims, k), sh))
        if A.scalar: return Quantity(power(A.v, b), UN.NONE, None)
        raise ExprError("a unit can only be raised to a whole-number power")
    if op == "mod": return Quantity(arith("mod", A.v, Bq.v), A.dims, A.show)
    raise ExprError(f"cannot use {op} with units")


SIMPLE = {UN.L: "m", UN.M: "kg", UN.T: "s", UN.d(m=1, s=-1): "m/s", UN.d(m=1, s=-2): "m/s^2", UN.d(m=2): "m^2", UN.d(m=3): "m^3"}


def fold(q):
    """A quantity with no dimensions and no remembered unit is just a number. A coherent SI combination that reduces to a simple unit is written with it (1 J / 1 N = 1 m)."""
    if q.show is not None and q.show.factor == 1 and q.dims in SIMPLE and q.show.label != SIMPLE[q.dims]: q.show = Show(SIMPLE[q.dims], 1)
    return q.v if q.scalar and q.show is None else q


# ---------- formatting
def dec_text(x, digits):
    if x == 0: return "0"
    den = x.denominator
    for p in (2, 5):
        while den % p == 0: den //= p
    if den == 1:                                            # a terminating decimal: write it exactly
        n, s = abs(x), "-" if x < 0 else ""; ip = n.numerator // n.denominator; r = n - ip; out = ""
        for _ in range(60):
            if r == 0: break
            r *= 10; d = r.numerator // r.denominator; out += str(d); r -= d
        return f"{s}{ip}" + ("." + out if out else "")
    return None


def sci_text(x, digits):
    if not x: return "0"
    m, e = f"{x:.{max(0, digits - 1)}e}".split("e"); m = m.rstrip("0").rstrip(".") if "." in m else m; return f"{m}×10^{int(e)}"


def float_text(x, digits):
    if math.isnan(x): return "undefined"
    if math.isinf(x): return "∞" if x > 0 else "−∞"
    if x == int(x) and abs(x) < 1e15: return str(int(x))
    t = f"{x:.{digits}g}"
    if "e" in t:
        m, e = t.split("e"); t = f"{m}×10^{int(e)}"
    return t


def int_text(n, digits):
    s = str(n)
    if len(s) > 40: return f"{s[0]}.{s[1:digits]}×10^{len(s) - 1}".replace("-", "−", 1) if n > 0 else f"−{s[1]}.{s[2:digits + 1]}×10^{len(s) - 2}"
    return s


def base_text(x, base, digits=16):
    pre = {16: "0x", 2: "0b", 8: "0o"}[base]; sym = "0123456789ABCDEF"; x = F(x); neg = x < 0; x = abs(x)
    ip = x.numerator // x.denominator; fr = x - ip; s = ""
    if ip == 0: s = "0"
    while ip: s = sym[ip % base] + s; ip //= base
    if fr:
        s += "."
        for _ in range(digits):
            fr *= base; d = fr.numerator // fr.denominator; s += sym[d]; fr -= d
            if fr == 0: break
    return ("-" if neg else "") + pre + s


def roman(n):
    if not (isinstance(n, F) and n.denominator == 1 and 1 <= n <= 3999): raise ExprError("Roman numerals need a whole number from 1 to 3999")
    n = int(n); out = ""
    for v, s in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
        while n >= v: out += s; n -= v
    return out


def fmt_number(x, digits=12, form="auto"):
    if isinstance(x, bool): return "true" if x else "false"
    if isinstance(x, complex): return cfmt(x, min(digits, 12))
    if isinstance(x, F):
        if form in ("hex", "bin", "oct"): return base_text(x, {"hex": 16, "bin": 2, "oct": 8}[form])
        if form == "roman": return roman(x)
        if form == "percent": return fmt_number(x * 100, digits) + "%"
        if form in ("fraction", "frac"): return f"{x.numerator}/{x.denominator}" if x.denominator != 1 else str(x.numerator)
        if form in ("sci", "scientific", "eng"): x = float(x)
        elif form in ("float", "decimal", "dec"): return float_text(float(x), digits) if x.denominator != 1 else int_text(x.numerator, digits)
        else:
            if x.denominator == 1: return int_text(x.numerator, digits)
            dt = dec_text(x, digits)
            if dt is not None and len(dt) <= digits + 4: return dt
            return f"{x.numerator}/{x.denominator}" if len(str(x.numerator)) + len(str(x.denominator)) < 30 else float_text(float(x), digits)
    if isinstance(x, float):
        if form in ("sci", "scientific"): return sci_text(x, digits)
        if form == "eng" and x: e = int(math.floor(math.log10(abs(x)) / 3) * 3); return f"{x / 10 ** e:.{max(0, digits - 1)}g}e{e}"
        if form == "fraction" or form == "frac": fr = F(x).limit_denominator(10 ** 9); return f"{fr.numerator}/{fr.denominator}" if fr.denominator != 1 else str(fr.numerator)
        if form == "percent": return float_text(x * 100, digits) + "%"
        if form in ("hex", "bin", "oct"): return base_text(F(x), {"hex": 16, "bin": 2, "oct": 8}[form])
        return float_text(x, digits)
    return str(x)


def fmt_value(v, digits=12, form="auto"):
    if isinstance(v, Quantity): return fmt_quantity(v, digits, form)
    if isinstance(v, Sym): return v.text
    if isinstance(v, Form): return fmt_value(v.value, digits, v.form)
    if isinstance(v, list): return "[" + ", ".join(fmt_value(x, digits, form) for x in v) + "]"
    if isinstance(v, tuple): return "{" + ", ".join(fmt_value(x, digits, form) for x in v) + "}"
    if isinstance(v, str): return v
    return fmt_number(v, digits, form)


def fmt_quantity(q, digits, form="auto"):
    if q.show:
        v = q.v / q.show.factor - q.show.offset
        label = q.show.label
    else:
        nat = UN.natural_unit(q.dims)
        if nat: f = UN.U[nat][0]; v, label = q.v / f, nat
        else: v, label = q.v, UN.base_text(q.dims)
    if isinstance(v, F) and form == "auto" and v.denominator != 1 and dec_text(v, digits) is None: v = float(v)
    label = {"degC": "°C", "degF": "°F", "deg": "°"}.get(label, label)
    return (fmt_number(v, digits, form) + ((label if label == "°" else " " + label) if label else "")).strip()


class Answer:
    def __init__(self): self.value, self.text, self.alt, self.error, self.free, self.expr, self.kind, self.note = None, "", [], None, None, "", "", ""


# ---------- evaluation
class Calc:
    def __init__(self, angle="rad", digits=12, variables=None):
        self.angle, self.digits, self.vars = angle, digits, dict(variables or {}); self.steps = 0

    def ang_in(self, x):
        if isinstance(x, Quantity): return x.v if x.dims == UN.NONE else (_ for _ in ()).throw(ExprError("an angle must be a plain number or an angle unit (deg, rad)"))
        x = real(x); return x * (math.pi / 180 if self.angle == "deg" else math.pi / 200 if self.angle == "grad" else 1)

    def ang_out(self, r): return r * (180 / math.pi if self.angle == "deg" else 200 / math.pi if self.angle == "grad" else 1)

    def ev(self, n, env=None):
        env = self.vars if env is None else env; k = n[0]
        self.steps += 1
        if self.steps > 3_000_000: raise ExprError("that calculation is too long")
        if k == "num": return n[1]
        if k == "name": return self.name(n[1], env)
        if k == "neg":
            v = self.ev(n[1], env)
            if isinstance(v, Quantity): return Quantity(-v.v, v.dims, v.show)
            return -v if not isinstance(v, (list, OffsetUnit)) else self.listmap(v, lambda x: -x)
        if k == "bin":
            op = n[1]
            if op in "+-" and n[3][0] == "pct":                                   # 200 + 10%  means  200 + 10% of 200
                a = self.ev(n[2], env); p = self.ev(n[3][1], env)
                return qop("*", a, qop(op, F(1), qop("/", p, F(100))))
            a, b = self.ev(n[2], env), self.ev(n[3], env)
            if isinstance(a, list) or isinstance(b, list): return self.broadcast(op, a, b)
            return qop(op, a, b)
        if k == "pct": return qop("/", self.ev(n[1], env), F(100))
        if k == "of": return qop("*", self.ev(n[1], env), self.ev(n[2], env))              # 50% of 80: the % already divided by 100
        if k == "fact": return self.fn("fact", [self.ev(n[1], env)])
        if k == "list": return [self.ev(x, env) for x in n[1]]
        if k == "call": return self.call(n, env)
        if k == "to": return self.to(n, env)
        if k == "eq": return self.eq(n, env)
        if k == "cmp":
            a, b = real(self.ev(n[2], env)), real(self.ev(n[3], env)); return {"<": a < b, ">": a > b, "!=": a != b}[n[1]]
        raise ExprError("cannot evaluate this")

    def listmap(self, v, f): return [f(x) for x in v] if isinstance(v, list) else f(v)
    def broadcast(self, op, a, b):
        if isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b): raise ExprError("the two lists have different lengths")
            return [qop(op, x, y) for x, y in zip(a, b)]
        return [qop(op, x, b) for x in a] if isinstance(a, list) else [qop(op, a, y) for y in b]

    def name(self, nm, env):
        if nm in env: return env[nm]
        if nm in UN.CONSTANTS: v, dm = UN.CONSTANTS[nm]; return Quantity(v if isinstance(v, F) else v, dm, None)
        if nm in CONST: return CONST[nm]
        if nm in ("true", "false"): return nm == "true"
        t = UN.lookup(nm)
        if t is not None:
            f, dm, off = t
            if off: return OffsetUnit(nm, f, dm, off)
            return Quantity(f, dm, Show(nm, f))
        raise Unknown(nm)

    # -- conversion
    def to(self, n, env):
        v = self.ev(n[1], env); tg = n[2]
        if tg[0] == "name" and tg[1] in FORMS: return Form(v, tg[1])
        if tg[0] == "name" and tg[1] == "percent": return Form(v, "percent")
        t = self.ev(tg, {}) if not (tg[0] == "name" and tg[1] in env) else self.ev(tg, env)
        if isinstance(t, OffsetUnit):
            q = q_of(v)
            if q.dims != t.dims: raise ExprError(f"cannot convert to {t.name}: the dimensions differ")
            return Quantity(q.v, q.dims, Show(t.name, t.factor, t.off))
        if not isinstance(t, Quantity): raise ExprError("convert to a unit, e.g.  5 km to mi, or to hex / bin / fraction / sci")
        q = q_of(v)
        if isinstance(v, list): return [self.to_one(x, t) for x in v]
        return self.to_one(q, t)

    def to_one(self, q, t):
        q = q_of(q)
        if q.dims != t.dims: raise ExprError(f"cannot convert {UN.base_text(q.dims) or 'a plain number'} to {t.show.label if t.show else UN.base_text(t.dims)}: the dimensions differ ({UN.base_text(t.dims) or 'plain number'})")
        return Quantity(q.v, q.dims, t.show or Show(UN.base_text(t.dims), 1))

    # -- equations
    def eq(self, n, env):
        a, b = self.ev(n[1], env), self.ev(n[2], env)
        try: return bool(abs(tof(a) - tof(b)) <= 1e-12 * max(1, abs(tof(a)), abs(tof(b))))
        except (TypeError, ExprError): return a == b

    # -- functions
    def call(self, n, env):
        name, args, texts = n[1], n[2], n[3]; low = name.lower()
        sp = {"diff": self.sp_diff, "derivative": self.sp_diff, "integrate": self.sp_int, "integral": self.sp_int, "int": self.sp_int, "sum": self.sp_sum, "product": self.sp_prod, "prod": self.sp_prod,
              "solve": self.sp_solve, "limit": self.sp_limit, "lim": self.sp_limit}.get(low)
        if sp: return sp(args, texts, env)
        return self.fn(low, [self.ev(a, env) for a in args])

    def var_formula(self, text, var):
        try: return Formula(text, (var,))
        except ExprError as e: raise ExprError(f"{text}: {e}")

    def sp_diff(self, args, texts, env):
        if not 1 <= len(args) <= 3: raise ExprError("diff(f, x) or diff(f, x, point)")
        var = texts[1] if len(texts) > 1 else "x"; f = self.var_formula(texts[0], var); d = f.derivative(var)
        if len(args) == 3: return float(d(tof(self.ev(args[2], env))))
        return Sym(f"d/d{var} [{f.text}] = {d.text}")

    def sp_int(self, args, texts, env):
        k = len(args)
        if k == 1: var, lim = "x", []
        elif k == 2: var, lim = texts[1], []
        elif k == 3: var, lim = "x", args[1:]
        elif k == 4: var, lim = texts[1], args[2:]
        else: raise ExprError("integrate(f), integrate(f, x), integrate(f, a, b) or integrate(f, x, a, b)")
        f = self.var_formula(texts[0], var)
        if not lim:
            F_ = INT.antiderivative(f.tree, var)
            if F_ is None: raise ExprError("no closed form found for this antiderivative; give limits (integrate(f, a, b)) for a numerical value")
            return Sym(f"∫ {f.text} d{var} = {tree_show(F_)} + C")
        a, b = (real(self.ev(x, env)) for x in lim)
        val, how = INT.definite(f.tree, var, float(a), float(b)); self.note = how; return float(val)

    def sp_sum(self, args, texts, env): return self.series(args, texts, env, False)
    def sp_prod(self, args, texts, env): return self.series(args, texts, env, True)

    def series(self, args, texts, env, prod):
        if len(args) != 4: raise ExprError("sum(expression, variable, from, to)")
        var = texts[1]; a, b = int(real(self.ev(args[2], env))), int(real(self.ev(args[3], env)))
        if b - a > 200000: raise ExprError("that sum has too many terms")
        acc = F(1) if prod else F(0); e2 = dict(env)
        for k in range(a, b + 1):
            e2[var] = F(k); t = self.ev(args[0], e2); acc = qop("*" if prod else "+", acc, t)
        return acc

    def sp_limit(self, args, texts, env):
        if len(args) != 3: raise ExprError("limit(f, x, point)")
        var = texts[1]; a = real(self.ev(args[2], env)); a = float(a)
        def f(x): e2 = dict(env); e2[var] = x; return tof(self.ev(args[0], e2))
        l, r = f(a - 1e-8), f(a + 1e-8)
        if abs(l - r) <= 1e-4 * max(1, abs(l)): return float((l + r) / 2)
        raise ExprError(f"the limit does not exist: {l:.6g} from the left, {r:.6g} from the right")

    def sp_solve(self, args, texts, env):
        return solve(self, args, texts, env)

    def fn(self, f, a):
        if f in ("sum", "total") and len(a) == 1 and isinstance(a[0], list): a = a[0]
        flat = a[0] if len(a) == 1 and isinstance(a[0], list) else a
        if f in ("mean", "average", "avg", "median", "stdev", "std", "var", "variance", "min", "max", "sum", "total", "count", "product", "range", "mode", "geomean", "rms"):
            xs = flat if isinstance(flat, list) else [flat]
            if any(isinstance(x, Quantity) for x in xs) and f in ("min", "max", "sum", "total", "mean", "average", "avg", "median"):
                qs = [q_of(x) for x in xs]
                if len({q.dims for q in qs}) != 1: raise ExprError("the values have different units")
                vals = [q.v for q in qs]; r = {"min": min, "max": max, "sum": lambda v: sum(v, F(0)), "total": lambda v: sum(v, F(0)), "mean": lambda v: sum(v, F(0)) / len(v), "average": lambda v: sum(v, F(0)) / len(v), "avg": lambda v: sum(v, F(0)) / len(v), "median": statistics.median}[f](vals)
                return Quantity(r, qs[0].dims, qs[0].show)
            v = [real(x) for x in xs]
            if not v: raise ExprError(f"{f} needs at least one value")
            fv = [float(x) for x in v]
            if f in ("mean", "average", "avg"): return sum(v, F(0)) / len(v) if all(isinstance(x, F) for x in v) else sum(fv) / len(fv)
            if f == "median": return F(statistics.median(v)) if all(isinstance(x, F) for x in v) else statistics.median(fv)
            if f in ("stdev", "std"): return statistics.stdev(fv) if len(fv) > 1 else 0.0
            if f in ("var", "variance"): return statistics.variance(fv) if len(fv) > 1 else 0.0
            if f == "min": return min(v)
            if f == "max": return max(v)
            if f in ("sum", "total"): return sum(v, F(0)) if all(isinstance(x, F) for x in v) else sum(fv)
            if f == "count": return F(len(v))
            if f == "product": p = F(1) if all(isinstance(x, F) for x in v) else 1.0; [p := p * x for x in v]; return p
            if f == "range": return max(v) - min(v)
            if f == "geomean": return math.exp(sum(math.log(x) for x in fv) / len(fv))
            if f == "rms": return math.sqrt(sum(x * x for x in fv) / len(fv))
            if f == "mode": return statistics.mode(v)
        if len(a) == 1 and isinstance(a[0], list) and f not in ("sort", "reverse", "len", "length"): return [self.fn(f, [x]) for x in a[0]]
        if f in ("sort", "reverse", "len", "length") and a and isinstance(a[0], list): return {"sort": lambda l: sorted(l, key=real), "reverse": lambda l: l[::-1], "len": lambda l: F(len(l)), "length": lambda l: F(len(l))}[f](a[0])
        if a and isinstance(a[0], Quantity):
            q = a[0]
            if f == "abs": return Quantity(abs(q.v), q.dims, q.show)
            if f in ("round", "floor", "ceil", "trunc"): return Quantity(self.fn(f, [q.v]), q.dims, q.show)
            if f == "sqrt" and all(x % 2 == 0 for x in q.dims): return fold(Quantity(self.fn("sqrt", [q.v]), tuple(x // 2 for x in q.dims), None))
            if f == "cbrt" and all(x % 3 == 0 for x in q.dims): return fold(Quantity(self.fn("cbrt", [q.v]), tuple(x // 3 for x in q.dims), None))
            if q.dims != UN.NONE or f in ("sin", "cos", "tan") and q.dims == UN.NONE and q.show is None: pass
            if q.dims != UN.NONE: raise ExprError(f"{f} needs a plain number, not {UN.base_text(q.dims)}")
        arg = [x for x in a]
        if f in ("sin", "cos", "tan", "sec", "csc", "cot"):
            x = self.ang_in(arg[0])
            try:
                if f == "sin" and isinstance(arg[0], F) and arg[0] == 0: return F(0)
                if f == "cos" and isinstance(arg[0], F) and arg[0] == 0: return F(1)
                r = {"sin": cmath.sin, "cos": cmath.cos, "tan": cmath.tan, "sec": lambda t: 1 / cmath.cos(t), "csc": lambda t: 1 / cmath.sin(t), "cot": lambda t: 1 / cmath.tan(t)}[f](x)
            except ZeroDivisionError: raise ExprError("undefined here")
            if abs(r.imag) < 1e-15: r = r.real
            if isinstance(r, float) and abs(r) < 1e-15 * 10: r = 0.0
            return r
        if f in ("asin", "acos", "atan", "arcsin", "arccos", "arctan", "acot"):
            x = tof(arg[0]); r = {"asin": cmath.asin, "arcsin": cmath.asin, "acos": cmath.acos, "arccos": cmath.acos, "atan": cmath.atan, "arctan": cmath.atan, "acot": lambda t: cmath.atan(1 / t)}[f](x)
            return self.ang_out(r.real) if abs(r.imag) < 1e-12 else r
        if f == "atan2": return self.ang_out(math.atan2(float(real(arg[0])), float(real(arg[1]))))
        if f in ("sinh", "cosh", "tanh", "asinh", "acosh", "atanh"): return _c(getattr(cmath, f)(tof(arg[0])))
        if f == "sqrt":
            x = real(arg[0]) if not isinstance(arg[0], complex) else arg[0]
            if isinstance(x, complex): return _c(cmath.sqrt(x))
            if x < 0: r = power(-x, F(1, 2)); return complex(0, r)
            return power(x, F(1, 2))
        if f == "cbrt": x = real(arg[0]); return power(x, F(1, 3)) if x >= 0 else -power(-x, F(1, 3))
        if f == "root":
            x, k = real(arg[0]), real(arg[1])
            if isinstance(x, F) and x < 0 and isinstance(k, F) and k.denominator == 1 and int(k) % 2 == 1: return -power(-x, F(1) / k)
            return power(x, F(1) / k)
        if f == "exp": x = arg[0]; return F(1) if isinstance(x, F) and x == 0 else _c(cmath.exp(tof(x)))
        if f == "ln": x = arg[0]; return F(0) if isinstance(x, F) and x == 1 else _c(self.log(x))
        if f == "log10": x = arg[0]; e = _exact_log(x, F(10)) if isinstance(x, F) else None; return e if e is not None else _c(self.log(x) / math.log(10))
        if f == "log2": x = arg[0]; e = _exact_log(x, F(2)) if isinstance(x, F) else None; return e if e is not None else _c(self.log(x) / math.log(2))
        if f == "log":
            if len(arg) == 1: return self.fn("ln", arg)
            e = _exact_log(arg[0], arg[1]) if isinstance(arg[0], F) and isinstance(arg[1], F) else None; return e if e is not None else _c(self.log(arg[0]) / self.log(arg[1]))
        if f == "abs": x = arg[0]; return abs(x) if not isinstance(x, complex) else abs(x)
        if f in ("floor", "ceil", "trunc", "round", "frac"):
            x = real(arg[0]); d = int(real(arg[1])) if len(arg) > 1 else 0
            if f == "frac": return x - math.floor(x)
            if f == "round": r = round(F(x) * 10 ** d) / F(10 ** d) if isinstance(x, F) else round(x, d); return F(r) if isinstance(x, F) else r
            fn = {"floor": math.floor, "ceil": math.ceil, "trunc": math.trunc}[f]; return F(fn(x)) if abs(x) < 1e300 else x
        if f == "sign": x = real(arg[0]); return F((x > 0) - (x < 0))
        if f in ("fact", "factorial"):
            x = real(arg[0])
            if isinstance(x, F) and x.denominator == 1 and x >= 0:
                if x > 5000: raise ExprError("factorial is limited to 5000!")
                return F(math.factorial(int(x)))
            return math.gamma(float(x) + 1)
        if f == "gamma": return math.gamma(float(real(arg[0])))
        if f in ("binomial", "ncr", "choose"): return F(math.comb(int(real(arg[0])), int(real(arg[1]))))
        if f in ("npr", "perm"): return F(math.perm(int(real(arg[0])), int(real(arg[1]))))
        if f == "gcd": return F(math.gcd(*[int(real(x)) for x in (arg[0] if isinstance(arg[0], list) else arg)]))
        if f == "lcm": return F(math.lcm(*[int(real(x)) for x in (arg[0] if isinstance(arg[0], list) else arg)]))
        if f == "rem": return F(math.fmod(float(real(arg[0])), float(real(arg[1]))))
        if f == "mod": return arith("mod", arg[0], arg[1])
        if f == "hypot": return math.hypot(*[float(real(x)) for x in arg])
        if f in ("deg2rad", "radians"): return float(real(arg[0])) * math.pi / 180
        if f in ("rad2deg", "degrees"): return float(real(arg[0])) * 180 / math.pi
        if f in ("isprime",): return NT.is_prime(int(real(arg[0])))
        if f == "nextprime": return F(NT.next_prime(int(real(arg[0]))))
        if f == "prime": return F(NT.nth_prime(int(real(arg[0]))))
        if f in ("factor", "factorize"): return Sym(NT.factor_text(int(real(arg[0]))))
        if f == "divisors": return [F(d) for d in NT.divisors(int(real(arg[0])))]
        if f in ("totient", "phi_euler", "eulerphi"): return F(NT.totient(int(real(arg[0]))))
        if f in ("fib", "fibonacci"): return F(NT.fib(int(real(arg[0]))))
        if f == "numerator": return F(F(real(arg[0])).numerator)
        if f == "denominator": return F(F(real(arg[0])).denominator)
        if f in ("re", "real"): return F(arg[0].real).limit_denominator(10 ** 12) if isinstance(arg[0], complex) else arg[0]
        if f in ("im", "imag"): return arg[0].imag if isinstance(arg[0], complex) else F(0)
        if f in ("conj", "conjugate"): return arg[0].conjugate() if isinstance(arg[0], complex) else arg[0]
        if f == "arg": return self.ang_out(cmath.phase(tof(arg[0])))
        if f == "rand" or f == "random": import random; return random.random()
        if f == "hex": return Form(arg[0], "hex")
        if f == "bin": return Form(arg[0], "bin")
        if f == "oct": return Form(arg[0], "oct")
        if f in ("range", "seq"): return [F(x) for x in range(int(real(arg[0])), int(real(arg[1])) + 1)]
        raise Unknown(f + "(…)")

    def log(self, x):
        x = tof(x)
        try: return math.log(x) if not isinstance(x, complex) and x > 0 else cmath.log(x)
        except ValueError: raise ExprError("the logarithm of 0 is undefined")


def _c(z):
    return z.real if isinstance(z, complex) and abs(z.imag) < 1e-14 * max(1, abs(z.real)) else z
def _exact_log(x, b):
    if x <= 0 or b <= 0 or b == 1: return None
    if x == 1: return F(0)
    k, v = 0, F(1)
    while v < x and k < 2000: v *= b; k += 1
    return F(k) if v == x else None


def solve(calc, args, texts, env):
    from vibesimulation.workspaces.maths.core.equations import solve_nodes
    return solve_nodes(calc, args, texts, env)


def calculate(text, angle="rad", digits=12, variables=None):
    """Evaluate one line. Always returns an Answer (check .error)."""
    ans = Answer(); ans.expr = text.strip()
    try:
        tree = parse(text); calc = Calc(angle, digits, variables); calc.note = ""
        if tree[0] == "eq":                                              # an equation with an unknown: solve it for you
            try: val = calc.ev(tree)
            except Unknown as u:
                from vibesimulation.workspaces.maths.core.equations import solve_nodes
                val = solve_nodes(calc, [tree], [text], calc.vars, auto=True)
        else: val = calc.ev(tree)
        ans.value = val; ans.text = fmt_value(val, digits); ans.note = calc.note; ans.kind = type(val).__name__
        ans.alt = alternatives(val, digits)
    except Unknown as u:
        ans.error = str(u); ans.free = u.name
        if len(u.name) <= 2 and u.name.isalpha():
            ans.plot = text.strip()                                      # a formula in x: the view can draw it
            ans.error = f"{u.name} has no value. To plot it, press Plot; to solve it write an equation, e.g.  solve({text.strip()} = 0)"
    except (ExprError, ValueError, ZeroDivisionError, OverflowError, TypeError, ArithmeticError) as e:
        ans.error = str(e) or "this cannot be calculated"
    return ans


def alternatives(v, digits):
    out = []
    if isinstance(v, F):
        if v.denominator != 1:
            out.append(("fraction", f"{v.numerator}/{v.denominator}")); out.append(("decimal", float_text(float(v), digits + 3)))
        else:
            out.append(("hex", base_text(v, 16)))
            if abs(v) < 2 ** 64: out.append(("binary", base_text(v, 2)))
            if abs(v) >= 10 ** 6: out.append(("scientific", fmt_number(float(v), digits, "sci")))
            if 1 <= v <= 3999: out.append(("roman", roman(v)))
    elif isinstance(v, float) and math.isfinite(v) and v != int(v):
        fr = F(v).limit_denominator(10 ** 6)
        if abs(float(fr) - v) < 1e-12 * max(1, abs(v)): out.append(("fraction", f"{fr.numerator}/{fr.denominator}"))
        out.append(("scientific", fmt_number(v, digits, "sci")))
    elif isinstance(v, Quantity) and not v.scalar: out.append(("in base units", f"{float_text(float(v.v), digits)} {UN.base_text(v.dims)}"))
    return out
