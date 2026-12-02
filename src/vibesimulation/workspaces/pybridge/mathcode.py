"""Mathematics <-> Python: turns a maths problem into Python code, and finds the maths inside Python code.
Pure text work (no Tk, no running of user code): formulas are read with the calculator's parser or Python's `ast` module. Kept in pybridge so the Python side stays separate from the maths and Lab files."""
import ast
import re

from vibesimulation.workspaces.maths.core import calcparse
from vibesimulation.workspaces.maths.core.expr import ExprError

PYFUNCS = {"sin", "cos", "tan", "asin", "acos", "atan", "sinh", "cosh", "tanh", "asinh", "acosh", "atanh", "exp", "sqrt", "floor", "ceil", "atan2", "gamma", "erf", "hypot"}
RENAME = {"arcsin": "asin", "arccos": "acos", "arctan": "atan", "ln": "log", "log2": "log2", "log10": "log10", "ceiling": "ceil", "factorial": "factorial", "pow": "pow"}
CONSTS = {"pi": ("pi", "pi"), "e": ("e", "E"), "tau": ("tau", "2*pi"), "inf": ("inf", "oo")}
BUILTIN_FN = {"abs", "min", "max", "round", "sum"}
MATHNAMES = PYFUNCS | set(RENAME) | set(CONSTS) | {"log", "cbrt", "sec", "csc", "cot", "sign"}
BINOP = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/", ast.Pow: "^", ast.Mod: "mod", ast.FloorDiv: "//"}


# ---------------------------------------------------------------- formula (calculator text) -> Python
def _num(v):
    return str(v.numerator) if v.denominator == 1 else repr(float(v))


def _prec(n):
    if n[0] == "bin": return {"+": 1, "-": 1, "*": 2, "/": 2, "%": 2, "^": 4}.get(n[1], 1)
    if n[0] in ("neg", "pct", "of"): return 3
    if n[0] == "num" and n[1] < 0: return 3
    return 9


def _kid(n, need, lib):
    s = _py(n, lib)
    return "(" + s + ")" if _prec(n) < need else s


def _py(n, lib):
    k = n[0]; pre = lib + "."
    if k == "num": return _num(n[1])
    if k == "name":
        nm = n[1]
        if nm in CONSTS: return pre + CONSTS[nm][0 if lib == "math" else 1]
        return nm
    if k == "neg": return "-" + _kid(n[1], 3, lib)
    if k == "bin":
        op = n[1]; p = _prec(n)
        if op == "^": return f"{_kid(n[2], p + 1, lib)} ** {_kid(n[3], p, lib)}"
        return f"{_kid(n[2], p, lib)} {op} {_kid(n[3], p + (op in '-/%'), lib)}"
    if k == "pct": return f"{_kid(n[1], 3, lib)} / 100"
    if k == "of": return f"{_kid(n[1], 3, lib)} / 100 * {_kid(n[2], 3, lib)}"
    if k == "fact": return f"{pre}factorial({_py(n[1], lib)})"
    if k == "list": return "[" + ", ".join(_py(x, lib) for x in n[1]) + "]"
    if k == "call":
        name, args = n[1], [_py(a, lib) for a in n[2]]; name = RENAME.get(name, name)
        if name == "log" and len(args) == 2: return f"{pre}log({args[0]}, {args[1]})"
        if name == "log10" and lib == "sp": return f"{pre}log({args[0]}, 10)"
        if name == "log2" and lib == "sp": return f"{pre}log({args[0]}, 2)"
        if name == "cbrt": return f"({args[0]}) ** (1 / 3)"
        if name == "sec": return f"1 / {pre}cos({args[0]})"
        if name == "csc": return f"1 / {pre}sin({args[0]})"
        if name == "cot": return f"1 / {pre}tan({args[0]})"
        if name == "sign": return f"(({args[0]}) > 0) - (({args[0]}) < 0)"
        if name in BUILTIN_FN: return f"{name}({', '.join(args)})"
        if name in PYFUNCS or name in ("log", "log2", "log10", "factorial", "pow"): return f"{pre}{name}({', '.join(args)})"
        return f"{name}({', '.join(args)})"
    if k == "to": return _py(n[1], lib)
    raise ExprError("cannot turn this into Python")


def formula_to_python(text, lib="math"):
    """'x^2 - 3x + 1'  ->  '((x ** 2) - (3 * x)) + 1' written for the `math` module (or `sympy` as sp)."""
    try: return _py(calcparse.parse(text), lib)
    except ExprError: raise
    except Exception as e: raise ExprError(str(e))



def free_names(text):
    """Names in a formula that are not constants or functions: the variables ('x', 'y', 'a')."""
    out = []
    def walk(n):
        if not isinstance(n, tuple): return
        if n[0] == "name" and n[1] not in CONSTS and n[1] not in out: out.append(n[1])
        for c in n[1:]:
            if isinstance(c, tuple): walk(c)
            elif isinstance(c, (list,)): [walk(x) for x in c]
    try: walk(calcparse.parse(text))
    except ExprError: pass
    return out


# ---------------------------------------------------------------- Python expression -> formula
def _fm(n, top=False):
    t = type(n)
    if t is ast.Constant:
        if isinstance(n.value, bool): return "1" if n.value else "0"
        if isinstance(n.value, (int, float)): return repr(n.value) if not (isinstance(n.value, float) and n.value == int(n.value) and abs(n.value) < 1e15) else str(int(n.value))
        raise ValueError("not a number")
    if t is ast.Name: return {"math": "math"}.get(n.id, n.id) if n.id not in ("pi", "e", "tau", "inf") else n.id
    if t is ast.Attribute:
        if isinstance(n.value, ast.Name) and n.value.id in ("math", "np", "numpy", "cmath", "sp", "sympy", "scipy"): return {"pi": "pi", "e": "e", "inf": "inf", "oo": "inf", "E": "e", "tau": "tau"}.get(n.attr, n.attr)
        raise ValueError("attribute")
    if t is ast.UnaryOp:
        if isinstance(n.op, ast.USub): return "-" + _fk(n.operand, 3)
        if isinstance(n.op, ast.UAdd): return _fm(n.operand)
        raise ValueError("unary")
    if t is ast.BinOp:
        op = BINOP.get(type(n.op))
        if op is None or op in ("//", "mod"): raise ValueError("operator")
        p = _fp(n)
        if op == "^": return f"{_fk(n.left, p + 1)}^{_fk(n.right, p + 1)}"
        return f"{_fk(n.left, p)} {op} {_fk(n.right, p + (op in '-/'))}"
    if t is ast.Call:
        f = n.func
        name = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else None
        if name is None or n.keywords: raise ValueError("call")
        name = {"arcsin": "asin", "arccos": "acos", "arctan": "atan", "log": "ln" if len(n.args) == 1 else "log", "power": "pow", "absolute": "abs", "fabs": "abs"}.get(name, name)
        if name == "pow" and len(n.args) == 2: return f"{_fk(n.args[0], 5)}^{_fk(n.args[1], 5)}"
        if name == "log10": name = "log"
        if name not in MATHNAMES and name not in BUILTIN_FN and name not in ("pow", "ln", "log", "log2", "cbrt", "sec", "csc", "cot", "sign", "abs"): raise ValueError("not a maths function: " + name)
        return f"{name}(" + ", ".join(_fm(a, True) for a in n.args) + ")"
    raise ValueError("unsupported")


def _fp(n):
    if isinstance(n, ast.BinOp): return {ast.Add: 1, ast.Sub: 1, ast.Mult: 2, ast.Div: 2, ast.Pow: 4}.get(type(n.op), 1)
    if isinstance(n, ast.UnaryOp): return 3
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and n.value < 0: return 3
    return 9


def _fk(n, need):
    s = _fm(n)
    return "(" + s + ")" if _fp(n) < need else s


def python_to_formula(src):
    """'math.sin(x)**2 + 3*x'  ->  'sin(x)^2 + 3 * x'  (calculator / Mathematics-tab notation). Raises ValueError when it is not plain maths."""
    try: tree = ast.parse(src.strip(), mode="eval")
    except SyntaxError as e: raise ValueError(str(e))
    return _fm(tree.body, True)


# ---------------------------------------------------------------- finding the maths in code
def _free_in(node):
    return sorted({n.id for n in ast.walk(node) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)})


def _is_fn_name(nm): return nm in MATHNAMES or nm in BUILTIN_FN or nm in ("math", "np", "numpy", "sp", "sympy", "cmath")


def _literal_matrix(node):
    """[[1,2],[3,4]] or np.array([[1,2],[3,4]]) / np.matrix(...) -> list of rows of numbers, else None."""
    if isinstance(node, ast.Call) and node.args and (isinstance(node.func, ast.Attribute) and node.func.attr in ("array", "matrix", "asarray", "Matrix") or isinstance(node.func, ast.Name) and node.func.id in ("array", "matrix", "Matrix")): node = node.args[0]
    try: v = ast.literal_eval(node)
    except Exception: return None
    if not isinstance(v, (list, tuple)) or not v: return None
    if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v): return [list(v)]
    if all(isinstance(r, (list, tuple)) and r and len(r) == len(v[0]) and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in r) for r in v): return [list(r) for r in v]
    return None


def _item(kind, name, formula, line, **kw):
    d = {"kind": kind, "name": name, "formula": formula, "line": line}; d.update(kw)
    args = kw.get("args") or []; d["label"] = {"function": f"{name}({', '.join(args)}) = {formula}", "expression": f"{name} = {formula}", "equation": formula, "value": f"{name} = {formula}", "matrix": f"{name} = {kw.get('rows')}", "ode": formula}.get(kind, formula)
    return d


def extract_math(code):
    """Every piece of maths in Python source: functions that return a formula, lambdas, expressions, equations, constants and matrices.
    Returns a list of dicts {kind, name, args, formula, line, label}; kind is function / expression / equation / value / matrix."""
    out = []
    try: tree = ast.parse(code)
    except SyntaxError:
        tree = ast.Module(body=[], type_ignores=[])
        for i, ln in enumerate(code.split("\n"), 1):
            try: n = ast.parse(ln.strip()); [setattr(s, "lineno", i) for s in n.body]; tree.body += n.body
            except SyntaxError: pass
    inner = {id(x) for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) for st in f.body for x in ast.walk(st)}
    for node in ast.walk(tree):
        if id(node) in inner: continue
        try:
            if isinstance(node, ast.FunctionDef):
                body = [s for s in node.body if not (isinstance(s, ast.Expr) and isinstance(getattr(s, "value", None), ast.Constant))]
                args = [a.arg for a in node.args.args]
                env = {}
                for s in body[:-1]:
                    if isinstance(s, ast.Assign) and len(s.targets) == 1 and isinstance(s.targets[0], ast.Name): env[s.targets[0].id] = s.value
                    else: env = None; break
                if env is not None and body and isinstance(body[-1], ast.Return) and body[-1].value is not None:
                    expr = body[-1].value
                    for _ in range(4):
                        expr = _subst(expr, env)
                    f = python_to_formula(ast.unparse(expr))
                    out.append(_item("function", node.name, f, node.lineno, args=args))
            elif isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                nm, v = node.targets[0].id, node.value
                if isinstance(v, ast.Lambda):
                    out.append(_item("function", nm, python_to_formula(ast.unparse(v.body)), node.lineno, args=[a.arg for a in v.args.args])); continue
                rows = _literal_matrix(v)
                if rows is not None and not (len(rows) == 1 and len(rows[0]) < 2 and False):
                    out.append(_item("matrix", nm, "; ".join(" ".join(repr(x) if isinstance(x, float) else str(x) for x in r) for r in rows), node.lineno, rows=rows)); continue
                if isinstance(v, (ast.BinOp, ast.UnaryOp, ast.Call, ast.Constant)) and not (isinstance(v, ast.Constant) and not isinstance(v.value, (int, float))):
                    free = [x for x in _free_in(v) if not _is_fn_name(x)]
                    f = python_to_formula(ast.unparse(v))
                    out.append(_item("value" if not free else "expression", nm, f, node.lineno, args=free))
            elif isinstance(node, (ast.Assert, ast.Expr)):
                v = node.test if isinstance(node, ast.Assert) else node.value
                if isinstance(v, ast.Compare) and len(v.ops) == 1 and isinstance(v.ops[0], ast.Eq):
                    out.append(_item("equation", "", python_to_formula(ast.unparse(v.left)) + " = " + python_to_formula(ast.unparse(v.comparators[0])), node.lineno))
                elif isinstance(v, ast.Call) and getattr(v.func, "id", getattr(v.func, "attr", "")) == "Eq" and len(v.args) == 2:
                    out.append(_item("equation", "", python_to_formula(ast.unparse(v.args[0])) + " = " + python_to_formula(ast.unparse(v.args[1])), node.lineno))
        except (ValueError, ExprError, RecursionError): continue
    seen, res = set(), []
    for d in sorted(out, key=lambda d: d["line"]):
        key = (d["kind"], d["name"], d["formula"])
        if key not in seen: seen.add(key); res.append(d)
    return res


def _subst(expr, env):
    class T(ast.NodeTransformer):
        def visit_Name(self, n): return self.visit(env[n.id]) if n.id in env else n
    return T().visit(ast.parse(ast.unparse(expr), mode="eval").body)


# ---------------------------------------------------------------- maths -> Python code
HEAD = "# ---- from Mathematics: {} ----"
IMPORT = "import math\n"


def _fn(name, formula, args=("x",)):
    return f"def {name}({', '.join(args)}):\n    return {formula_to_python(formula)}\n"


def _val(s):
    s = str(s).strip()
    try: return formula_to_python(s)
    except ExprError: return repr(s)


def _args(formula, default=("x",)):
    names = [n for n in free_names(formula) if n not in ("a", "b", "c")] or list(default)
    return names[:1] if len(names) > 1 and "x" in names else names or list(default)



def code_for_calc(text, answer=""):
    """Python for something typed in the Calculator."""
    text = text.strip()
    if not text: return ""
    try: node = calcparse.parse(text)
    except ExprError as e: return f"# could not read: {text}\n# {e}\n"
    out = [HEAD.format("Calculator"), f"# {text}"]
    if answer: out.append(f"# the calculator answered: {answer}")
    k = node[0]
    if k == "call" and node[1] in ("diff", "integrate", "limit", "solve", "sum", "product") and node[2]:
        nm, tx = node[1], node[3]
        f = tx[0] if tx else ""; var = tx[1].strip() if len(tx) > 1 and re.fullmatch(r"[A-Za-z_]\w*", tx[1].strip()) else (_args(f)[0] if f else "x")
        if nm == "solve": return "\n".join(out) + "\n" + _solve_code(f, var)
        if nm == "diff": return "\n".join(out) + "\n" + _diff_code(f, var, tx[2] if len(tx) > 2 else None)
        if nm == "integrate": return "\n".join(out) + "\n" + _int_code(f, var, tx[2] if len(tx) > 3 else None, tx[3] if len(tx) > 3 else None)
        if nm == "limit": return "\n".join(out) + "\n" + _limit_code(f, var, tx[2] if len(tx) > 2 else "0")
        if nm in ("sum", "product") and len(tx) >= 4:
            op = "sum" if nm == "sum" else "math.prod"
            return "\n".join(out) + f"\nimport math\n\nresult = {op}({formula_to_python(f)} for {var} in range(int({formula_to_python(tx[2])}), int({formula_to_python(tx[3])}) + 1))\nprint(result)\n"
    if k == "eq":
        return "\n".join(out) + "\n" + _solve_code(text, (_args(text) or ["x"])[0])
    if k == "bin" or k in ("call", "neg", "num", "name", "pct", "of", "fact", "list"):
        try: ex = formula_to_python(text)
        except ExprError as e: return "\n".join(out) + f"\n# (no Python form: {e})\n"
        names = [n for n in free_names(text)]
        pre = "".join(f"{n} = 1.0  # set a value\n" for n in names)
        return "\n".join(out) + f"\nimport math\n\n{pre}result = {ex}\nprint(result)\n"
    return "\n".join(out) + f"\n# (no Python form for this: {text})\n"


def _diff_code(f, var, at):
    ex = formula_to_python(f); sp = formula_to_python(f, "sp")
    s = f"try:\n    import sympy as sp\n    {var} = sp.symbols('{var}')\n    d = sp.diff({sp}, {var})\n    print('derivative:', d)\n"
    if at: s += f"    print('at {var} = {at.strip()}:', d.subs({var}, {formula_to_python(at, 'sp')}))\n"
    s += f"except ImportError:\n    import math\n\n    def f({var}):\n        return {ex}\n\n    h = 1e-6\n    x0 = {formula_to_python(at) if at else 1.0}\n    print('slope near', x0, ':', (f(x0 + h) - f(x0 - h)) / (2 * h))\n"
    return s


def _int_code(f, var, a, b):
    ex = formula_to_python(f); sp = formula_to_python(f, "sp"); definite = a is not None and b is not None
    s = f"try:\n    import sympy as sp\n    {var} = sp.symbols('{var}')\n"
    if definite: s += f"    print(sp.integrate({sp}, ({var}, {formula_to_python(a, 'sp')}, {formula_to_python(b, 'sp')})))\n"
    else: s += f"    print(sp.integrate({sp}, {var}), '+ C')\nexcept ImportError:\n    print('install sympy for the antiderivative:  pip install sympy')\n"; return s
    s += f"except ImportError:\n    import math\n\n    def f({var}):\n        return {ex}\n\n    a, b, n = {formula_to_python(a)}, {formula_to_python(b)}, 1000      # Simpson's rule\n    h = (b - a) / n\n    s = f(a) + f(b) + sum((4 if i % 2 else 2) * f(a + i * h) for i in range(1, n))\n    print(s * h / 3)\n"
    return s


def _limit_code(f, var, a):
    ex = formula_to_python(f); sp = formula_to_python(f, "sp")
    return f"try:\n    import sympy as sp\n    {var} = sp.symbols('{var}')\n    print(sp.limit({sp}, {var}, {formula_to_python(a, 'sp')}))\nexcept ImportError:\n    import math\n\n    def f({var}):\n        return {ex}\n\n    a = {formula_to_python(a)}\n    for h in (1e-1, 1e-2, 1e-3, 1e-4, 1e-5):\n        print(h, f(a - h), f(a + h))        # both sides should approach the same number\n"


def _solve_code(eq, var):
    lhs, rhs = (eq.split("=", 1) + ["0"])[:2] if "=" in eq else (eq, "0")
    expr = formula_to_python(f"({lhs}) - ({rhs})"); sp = formula_to_python(f"({lhs}) - ({rhs})", "sp")
    return (f"try:\n    import sympy as sp\n    {var} = sp.symbols('{var}')\n    print(sp.solve({sp}, {var}))\nexcept ImportError:\n    import math\n\n    def f({var}):\n        return {expr}          # solving f({var}) = 0\n\n"
            f"    lo, hi = -10.0, 10.0\n    xs = [lo + (hi - lo) * i / 2000 for i in range(2001)]\n    for u, v in zip(xs, xs[1:]):\n        if f(u) == 0 or f(u) * f(v) < 0:      # sign change: bisect\n            for _ in range(60):\n                m = (u + v) / 2\n                u, v = (m, v) if f(u) * f(m) > 0 else (u, m)\n            print({var!r}, '=', round((u + v) / 2, 10))\n")


def _t_plot(v):
    s = IMPORT + "\n".join(f"{k} = {_val(v.get(k, 0))}" for k in ("a", "b", "c") if k in v) + "\n\n"
    for k in ("f", "g", "h"):
        if v.get(k, "").strip(): s += _fn(k, v[k]) + "\n"
    names = [k for k in ("f", "g", "h") if v.get(k, "").strip()]
    return s + _plot_block(names)


def _plot_block(names, lo=-10, hi=10):
    lines = [f"xs = [{lo} + ({hi} - {lo}) * i / 400 for i in range(401)]"]
    lines += [f"print('{n}(1) =', {n}(1))" for n in names[:1]]
    lines += ["try:", "    import matplotlib.pyplot as plt     # pip install matplotlib", "    for fn in (" + ", ".join(names) + ",):", "        plt.plot(xs, [fn(x) for x in xs], label=fn.__name__)",
              "    plt.grid(True); plt.legend(); plt.show()", "except ImportError:", "    print('matplotlib is not installed; the values are in xs and fn(x)')"]
    return "\n".join(lines) + "\n"


def _t_deriv(v): return _diff_code(v["f"], "x", v.get("x0")) if v.get("f") else ""
def _t_area(v): return _int_code(v["f"], "x", v.get("a", "0"), v.get("b", "1"))
def _t_integral(v): return _int_code(v["f"], "x", v.get("a") or None, v.get("b") or None) if v.get("a", "").strip() and v.get("b", "").strip() else _int_code(v["f"], "x", None, None)
def _t_limit(v): return _limit_code(v["f"], "x", v.get("a", "0"))
def _t_solve(v): return _solve_code(v["eq"], (_args(v["eq"]) or ["x"])[0])


def _t_newton(v):
    return IMPORT + "\n" + _fn("f", v["f"]) + f"\ndef df(x, h=1e-7):\n    return (f(x + h) - f(x - h)) / (2 * h)\n\n\nx = {_val(v.get('x0', 1))}\nfor step in range(int({_val(v.get('steps', 6))})):\n    x = x - f(x) / df(x)           # Newton's step\n    print(step + 1, x, f(x))\n"


def _t_quad(v):
    return f"import cmath\n\na, b, c = {_val(v['a'])}, {_val(v['b'])}, {_val(v['c'])}\nd = b * b - 4 * a * c\nr1 = (-b + cmath.sqrt(d)) / (2 * a)\nr2 = (-b - cmath.sqrt(d)) / (2 * a)\nprint('discriminant', d)\nprint('roots', r1, r2)\n"


def _t_taylor(v):
    f = v["f"]
    return (f"try:\n    import sympy as sp\n    x = sp.symbols('x')\n    print(sp.series({formula_to_python(f, 'sp')}, x, {formula_to_python(v.get('x0', '0'), 'sp')}, {int(float(v.get('deg', 3))) + 1}))\n"
            f"except ImportError:\n    print('pip install sympy for symbolic Taylor series')\n")


def _t_ode(v):
    return (IMPORT + "\n" + _fn("f", v["f"], ("x", "y")) + f"\nx, y = {_val(v['x0'])}, {_val(v['y0'])}\nx1, n = {_val(v['x1'])}, int({_val(v.get('n', 8))})\nh = (x1 - x) / n\nfor _ in range(n):             # Euler's method; use Runge-Kutta (rk4) for more accuracy\n    y += h * f(x, y)\n    x += h\n    print(round(x, 6), y)\n")


def _t_normal(v):
    return (IMPORT + f"\nmu, sd = {_val(v['mu'])}, {_val(v['sd'])}\na, b = {_val(v['a'])}, {_val(v['b'])}\n\n\ndef cdf(x):\n    return 0.5 * (1 + math.erf((x - mu) / (sd * math.sqrt(2))))\n\n\nprint('P(a < X < b) =', cdf(b) - cdf(a))\n")


def _t_regress(v):
    pts = [tuple(p.replace(" ", "").split(",")) for p in v.get("data", "").split(";") if "," in p]
    xs = ", ".join(p[0] for p in pts); ys = ", ".join(p[1] for p in pts)
    return (f"xs = [{xs}]\nys = [{ys}]\nn = len(xs)\nmx, my = sum(xs) / n, sum(ys) / n\nslope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sum((x - mx) ** 2 for x in xs)\nintercept = my - slope * mx\n"
            f"print('y =', slope, '* x +', intercept)\nprint('prediction at {v.get('xq', '0')}:', slope * {_val(v.get('xq', 0))} + intercept)\n")


def _mat_rows(txt): return [[_val(x) for x in r.split()] for r in txt.split(";") if r.strip()]


def _t_matrix(v):
    rows = _mat_rows(v["m"])
    return IMPORT + "\nA = [" + ", ".join("[" + ", ".join(r) + "]" for r in rows) + "]\ndet = A[0][0] * A[1][1] - A[0][1] * A[1][0]\nprint('determinant', det)\ntry:\n    import numpy as np      # pip install numpy\n    print(np.linalg.eig(np.array(A)))\nexcept ImportError:\n    tr = A[0][0] + A[1][1]\n    print('eigenvalues', (tr + math.sqrt(tr * tr - 4 * det)) / 2, (tr - math.sqrt(tr * tr - 4 * det)) / 2)\n"


def _t_linear(v):
    rows = _mat_rows(v["m"]); n = len(rows)
    A = "[" + ", ".join("[" + ", ".join(r[:-1]) + "]" for r in rows) + "]"; b = "[" + ", ".join(r[-1] for r in rows) + "]"
    return f"A = {A}\nb = {b}\ntry:\n    import numpy as np      # pip install numpy\n    print(np.linalg.solve(np.array(A, float), np.array(b, float)))\nexcept ImportError:\n    # Gaussian elimination\n    n = {n}\n    M = [row[:] + [bi] for row, bi in zip(A, b)]\n    for i in range(n):\n        p = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]\n        for r in range(n):\n            if r != i:\n                k = M[r][i] / M[i][i]; M[r] = [a - k * c for a, c in zip(M[r], M[i])]\n    print([M[i][n] / M[i][i] for i in range(n)])\n"


def _t_units(v): return f"# {v.get('value')} {v.get('from')} -> {v.get('to')}\n# plain Python has no units; the 'pint' package does:  pip install pint\ntry:\n    import pint\n    u = pint.UnitRegistry()\n    print((float({v.get('value', 1)}) * u('{v.get('from')}')).to('{v.get('to')}'))\nexcept ImportError:\n    print('pip install pint')\n"
def _t_numtheory(v): return f"import math\n\nn, m = {int(float(v.get('n', 360)))}, {int(float(v.get('m', 84)))}\nprint('gcd', math.gcd(n, m), 'lcm', math.lcm(n, m))\nfactors, k, r = [], 2, n\nwhile k * k <= r:\n    while r % k == 0: factors.append(k); r //= k\n    k += 1\nprint('prime factors of n:', factors + ([r] if r > 1 else []))\n"


def _t_param(v):
    return IMPORT + "\n" + _fn("fx", v["fx"], ("t",)) + "\n" + _fn("fy", v["fy"], ("t",)) + f"\nt0, t1 = {_val(v['t0'])}, {_val(v['t1'])}\nts = [t0 + (t1 - t0) * i / 400 for i in range(401)]\npoints = [(fx(t), fy(t)) for t in ts]\ntry:\n    import matplotlib.pyplot as plt\n    plt.plot(*zip(*points)); plt.axis('equal'); plt.show()\nexcept ImportError:\n    print(points[:5], '...')\n"


def _t_polar(v):
    return IMPORT + "\n" + _fn("r", v["r"], ("t",)) + f"\nt0, t1 = {_val(v['t0'])}, {_val(v['t1'])}\nts = [t0 + (t1 - t0) * i / 600 for i in range(601)]\npoints = [(r(t) * math.cos(t), r(t) * math.sin(t)) for t in ts]\ntry:\n    import matplotlib.pyplot as plt\n    plt.plot(*zip(*points)); plt.axis('equal'); plt.show()\nexcept ImportError:\n    print(points[:5], '...')\n"


def _t_surface(v):
    return IMPORT + "\n" + _fn("f", v["f"], ("x", "y")) + f"\nR, n = {_val(v.get('R', 3))}, int({_val(v.get('n', 36))})\nxs = [-R + 2 * R * i / n for i in range(n + 1)]\nZ = [[f(x, y) for x in xs] for y in xs]\ntry:\n    import numpy as np, matplotlib.pyplot as plt      # pip install numpy matplotlib\n    X, Y = np.meshgrid(xs, xs)\n    ax = plt.figure().add_subplot(projection='3d'); ax.plot_surface(X, Y, np.array(Z)); plt.show()\nexcept ImportError:\n    print(Z[n // 2][n // 2])\n"


def _t_cplx(v):
    return f"z1 = complex({v['z1'].replace(' ', '').replace('i', 'j')!r})\nz2 = complex({v['z2'].replace(' ', '').replace('i', 'j')!r})\nprint(z1 + z2, z1 * z2, z1 / z2)\nimport cmath\nprint('modulus', abs(z1), 'angle', cmath.phase(z1))\n"


TEMPLATES = {"plot": _t_plot, "deriv": _t_deriv, "area": _t_area, "integral": _t_integral, "limit": _t_limit, "solve": _t_solve, "newton": _t_newton, "quad": _t_quad, "taylor": _t_taylor, "ode": _t_ode, "normal": _t_normal,
             "regress": _t_regress, "matrix": _t_matrix, "linear": _t_linear, "units": _t_units, "numtheory": _t_numtheory, "param": _t_param, "polar": _t_polar, "surface": _t_surface, "cplx": _t_cplx}


def _generic(title, vals):
    """A topic without its own template: every input becomes a variable, formulas become functions of their free names."""
    lines = [IMPORT, f"# no ready-made Python for “{title}” yet; its inputs are written out below:"]
    for k, x in vals.items():
        x = str(x).strip(); nm = re.sub(r"\W", "_", k)
        if not x or not nm.isidentifier(): continue
        try: node = calcparse.parse(x)
        except ExprError: lines.append(f"{nm} = {x!r}"); continue
        if node[0] == "name" and node[1] not in CONSTS: lines.append(f"{nm} = {x!r}"); continue
        names = free_names(x)
        try: lines.append(f"def {nm}({', '.join(names)}):\n    return {formula_to_python(x)}\n" if names else f"{nm} = {formula_to_python(x)}")
        except ExprError: lines.append(f"{nm} = {x!r}")
    return "\n".join(lines) + "\n"


def code_for_topic(key, title, vals):
    """Python code for the current state of a Mathematics topic. `vals` is {field: text}. Always returns something: unknown topics get their inputs as variables."""
    vals = {k: str(x) for k, x in (vals or {}).items()}
    head = HEAD.format(title); body = None
    if key in TEMPLATES:
        try: body = TEMPLATES[key](vals)
        except (ExprError, KeyError, ValueError) as e: body = f"# could not translate this problem ({e}); inputs:\n"
    if body is None: body = _generic(title, vals)
    return head + "\n" + body


# ---------------------------------------------------------------- Lab (MATLAB-style) -> Python
_LAB_FN = {"sin", "cos", "tan", "exp", "sqrt", "abs", "log", "floor", "ceil", "atan", "asin", "acos", "sinh", "cosh", "tanh"}


def _lab_expr(e):
    e = e.strip().rstrip(";").strip()
    e = e.replace(".^", "**").replace("^", "**").replace(".*", "*").replace("./", "/").replace("~=", "!=")
    e = re.sub(r"\b(sin|cos|tan|exp|sqrt|log|floor|ceil|atan|asin|acos|sinh|cosh|tanh)\(", r"math.\1(", e)
    e = re.sub(r"\bpi\b", "math.pi", e)
    return e


def lab_to_python(src):
    """Best-effort Lab (MATLAB-style) -> Python. Simple assignments, anonymous functions, loops and disp become real Python; anything else is run through lab.eval so it still works."""
    out = [HEAD.format("Lab"), "import math", ""]; used_lab = False; depth = 0; stack = []
    for raw in src.split("\n"):
        ln = raw.strip(); ind = "    " * depth
        if not ln: out.append(""); continue
        if ln.startswith("%"): out.append(ind + "#" + ln.lstrip("%")); continue
        code = ln.split("%")[0].strip() if "'" not in ln and '"' not in ln else ln
        m = re.fullmatch(r"(\w+)\s*=\s*@\(([\w, ]*)\)\s*(.+?);?", code)
        if m: out.append(f"{ind}{m.group(1)} = lambda {m.group(2)}: {_lab_expr(m.group(3))}"); continue
        m = re.fullmatch(r"for\s+(\w+)\s*=\s*(-?\w+):(-?\w+)", code)
        if m: out.append(f"{ind}for {m.group(1)} in range({m.group(2)}, {m.group(3)} + 1):"); depth += 1; stack.append("for"); continue
        m = re.fullmatch(r"(if|while)\s+(.+)", code)
        if m: out.append(f"{ind}{m.group(1)} {_lab_expr(m.group(2)).replace('&&', 'and').replace('||', 'or')}:"); depth += 1; stack.append(m.group(1)); continue
        if code in ("else",): depth = max(0, depth - 1); out.append("    " * depth + "else:"); depth += 1; continue
        if code == "end" and stack: stack.pop(); depth = max(0, depth - 1); continue
        m = re.fullmatch(r"disp\((.+)\);?", code)
        if m and "[" not in m.group(1): out.append(f"{ind}print({_lab_expr(m.group(1))})"); continue
        m = re.fullmatch(r"(\w+)\s*=\s*([^=\[\]'\"{}()]*(?:\([^\[\]'\"]*\))?[^=\[\]'\"{}]*?);?", code)
        if m and not re.search(r"[\\']|\bend\b|:", m.group(2)) and not re.search(r"[A-Za-z_]\w*\(", re.sub(r"\b(sin|cos|tan|exp|sqrt|log|floor|ceil|atan|asin|acos|sinh|cosh|tanh)\(", "", m.group(2))):
            out.append(f"{ind}{m.group(1)} = {_lab_expr(m.group(2))}"); continue
        m = re.fullmatch(r"(\w+)\s*=\s*\[([^\[\];]*(?:;[^\[\];]*)*)\];?", code)
        if m:
            rows = [r.replace(",", " ").split() for r in m.group(2).split(";")]
            out.append(f"{ind}{m.group(1)} = " + (str([[_lab_expr(x) for x in rows[0]]]).replace("'", "") if len(rows) == 1 else str([[_lab_expr(x) for x in r] for r in rows]).replace("'", ""))); continue
        used_lab = True; out.append(f"{ind}lab.eval({raw.strip()!r})        # no direct Python form: run by the Lab")
    if used_lab: out.insert(2, "# lines using lab.eval are run by the Lab (the Mathematics tab must be open)")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- what to open in Mathematics for an extracted item
def to_lab(item):
    """The Lab (MATLAB-style) statement for an extracted item, e.g. f = @(x) x.^2 + 1."""
    if item["kind"] == "matrix": return f"{item['name']} = [" + "; ".join(" ".join(repr(x) if isinstance(x, float) else str(x) for x in r) for r in item["rows"]) + "]"
    f = item["formula"]; f = f.replace("^", ".^")
    f = re.sub(r"(?<=[\w)])\s\*\s(?=[\w(])", " .* ", f)
    if item["kind"] == "function": return f"{item['name']} = @({', '.join(item['args'])}) {f}"
    if item["kind"] in ("expression", "value"): return f"{item['name']} = {f.replace('.^', '^').replace(' .* ', ' * ')}" if item["kind"] == "value" else f"{item['name']} = @({', '.join(item['args'])}) {f}"
    return f"% {item['label']}"


def variable_of(item):
    a = item.get("args") or []
    return a[0] if a else "x"


# ---------------------------------------------------------------- settings: how the generated code is dressed
def stdlib_only(code):
    """Keep only the standard-library branch of every top-level  try: import X ... except ImportError:  block
    (Settings > Mathematics > Python code from maths: libraries = Standard library only)."""
    lines, out, i = code.split("\n"), [], 0
    while i < len(lines):
        if lines[i] == "try:" and i + 1 < len(lines) and lines[i + 1].lstrip().startswith("import ") and lines[i + 1].startswith("    "):
            j = i + 1
            while j < len(lines) and (lines[j].startswith("    ") or not lines[j].strip()): j += 1
            if j < len(lines) and lines[j].startswith("except ImportError"):
                k = j + 1
                while k < len(lines) and (lines[k].startswith("    ") or not lines[k].strip()): k += 1
                body = [l[4:] if l.startswith("    ") else l for l in lines[j + 1:k]]
                out.extend(body)
                i = k; continue
        out.append(lines[i]); i += 1
    return "\n".join(out)


def dress(code, cfg):
    """Apply the user's code settings to generated Python."""
    if cfg.get("code_libs", "auto") == "stdlib": code = stdlib_only(code)
    if not cfg.get("code_banner", True): code = "\n".join(l for l in code.split("\n") if not l.startswith("# ---- from Mathematics:")).lstrip("\n")
    return code
