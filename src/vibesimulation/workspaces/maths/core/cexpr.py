"""Formulas over complex numbers: the same text language as expr.py, evaluated with complex arithmetic. ``i`` is the imaginary unit and ``z`` the usual variable.
``ComplexFormula("(z^2 - 1)/(z^2 + 1)", ("z",))(1+2j)``; a formula with no variable is a constant: ``ComplexFormula("3 + 2i", ())()``."""
import cmath
import math

from vibesimulation.workspaces.maths.core.expr import parse


def _log(x, b=None): return cmath.log(x) if b is None else cmath.log(x) / cmath.log(b)
CFUNC = {"sin": cmath.sin, "cos": cmath.cos, "tan": cmath.tan, "asin": cmath.asin, "acos": cmath.acos, "atan": cmath.atan, "sinh": cmath.sinh, "cosh": cmath.cosh, "tanh": cmath.tanh,
         "exp": cmath.exp, "ln": cmath.log, "log": _log, "sqrt": cmath.sqrt, "abs": abs, "conj": lambda z: z.conjugate() if isinstance(z, complex) else z, "re": lambda z: complex(z).real, "im": lambda z: complex(z).imag,
         "arg": lambda z: cmath.phase(z), "mod": abs}
NAN = complex(math.nan, math.nan)


def cbuild(n):
    k = n[0]
    if k == "num": v = complex(n[1]); return lambda env: v
    if k == "var": name = n[1]; return lambda env: env[name]
    if k == "neg": a = cbuild(n[1]); return lambda env: (lambda r: complex(r.real + 0.0, r.imag + 0.0))(-a(env))      # + 0.0 turns -0.0 into 0.0 so sqrt(-4) is 2i, not -2i
    if k == "bin":
        op, a, b = n[1], cbuild(n[2]), cbuild(n[3])
        def run(env):
            try:
                x, y = a(env), b(env)
                if op == "+": return x + y
                if op == "-": return x - y
                if op == "*": return x * y
                if op == "/": return x / y
                return x ** y
            except (ZeroDivisionError, OverflowError, ValueError): return NAN
        return run
    fn, args = CFUNC[n[1]], [cbuild(x) for x in n[2]]
    def call(env):
        try: return complex(fn(*[g(env) for g in args]))
        except (ValueError, ZeroDivisionError, OverflowError): return NAN
    return call


class ComplexFormula:
    def __init__(self, text, names=("z",)):
        self.text, self.names = str(text).strip(), tuple(names)
        self.tree = parse(self.text, self.names + ("i",), CFUNC)
        self.fn = cbuild(self.tree)

    def __call__(self, *vals):
        env = {"i": 1j}; env.update(zip(self.names, vals))
        return self.fn(env)


def fmt(z, digits=5):
    """3+2i style text: 2, -1.5i, 3 - 2i."""
    z = complex(z)
    if not (math.isfinite(z.real) and math.isfinite(z.imag)): return "undefined"
    re_, im = round(z.real, 12) + 0.0, round(z.imag, 12) + 0.0
    b = f"{abs(im):.{digits}g}"
    if im == 0: return f"{re_:.{digits}g}"
    bi = "i" if b == "1" else b + "i"
    if re_ == 0: return ("-" if im < 0 else "") + bi
    return f"{re_:.{digits}g} {'-' if im < 0 else '+'} {bi}"
