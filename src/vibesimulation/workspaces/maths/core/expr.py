"""A small, safe maths-expression engine: parse text such as ``2x^2 - 3sin(x)/x`` into a tree, evaluate it fast, differentiate it and print it back.

Nothing here uses eval(): the text is tokenised and parsed by hand, so a typed formula can never run code.
Implicit multiplication works (``2x``, ``3sin(x)``, ``(x+1)(x-1)``, ``x y``), ``^`` and ``**`` are powers, and ``-x^2`` means ``-(x^2)``."""
import math
import re


class ExprError(ValueError):
    """A formula that cannot be read or used; the message is written for the person typing it."""


CONST = {"pi": math.pi, "e": math.e, "tau": math.tau, "inf": math.inf}
def _log(x, b=None): return math.log(x) if b is None else math.log(x) / math.log(b)
def _sign(x): return (x > 0) - (x < 0)
FUNC = {"sin": math.sin, "cos": math.cos, "tan": math.tan, "asin": math.asin, "acos": math.acos, "atan": math.atan, "arcsin": math.asin, "arccos": math.acos, "arctan": math.atan,
        "sinh": math.sinh, "cosh": math.cosh, "tanh": math.tanh, "exp": math.exp, "ln": math.log, "log": _log, "log10": math.log10, "log2": math.log2, "sqrt": math.sqrt,
        "abs": abs, "floor": math.floor, "ceil": math.ceil, "sign": _sign, "sec": lambda x: 1 / math.cos(x), "csc": lambda x: 1 / math.sin(x), "cot": lambda x: 1 / math.tan(x),
        "min": min, "max": max, "atan2": math.atan2, "cbrt": lambda x: math.copysign(abs(x) ** (1 / 3), x), "gamma": math.gamma, "erf": math.erf, "fact": lambda x: math.gamma(x + 1)}
TOKEN = re.compile(r"\s*(?:(\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|([A-Za-zπθ_][A-Za-z0-9_]*)|(\*\*|[-+*/^(),]))")


def tokenize(text):
    text = text.replace("π", " pi ").replace("θ", " theta ").replace("×", "*").replace("÷", "/").replace("−", "-").replace("²", "^2").replace("³", "^3")
    out, i = [], 0
    while i < len(text):
        if text[i:].strip() == "": break
        m = TOKEN.match(text, i)
        if not m: raise ExprError(f"I do not understand “{text[i:].strip()[:8]}”")
        i = m.end()
        if m.group(1) is not None: out.append(("num", float(m.group(1))))
        elif m.group(2) is not None: out.append(("name", m.group(2)))
        else: out.append(("op", "^" if m.group(3) == "**" else m.group(3)))
    return out


class Parser:
    def __init__(self, text, names, funcs=None):
        self.t, self.i, self.names, self.funcs = tokenize(text), 0, set(names), funcs or FUNC
        if not self.t: raise ExprError("the formula is empty")

    def peek(self): return self.t[self.i] if self.i < len(self.t) else (None, None)
    def take(self): tok = self.t[self.i]; self.i += 1; return tok
    def is_op(self, *ops): k, v = self.peek(); return k == "op" and v in ops

    def parse(self):
        node = self.sum()
        if self.i < len(self.t): raise ExprError(f"unexpected “{self.t[self.i][1]}”")
        return node

    def sum(self):
        a = self.product()
        while self.is_op("+", "-"): op = self.take()[1]; a = ("bin", op, a, self.product())
        return a

    def starts_factor(self):
        k, v = self.peek()
        return k in ("num", "name") or (k == "op" and v == "(")

    def product(self):
        a = self.unary()
        while True:
            if self.is_op("*", "/"): op = self.take()[1]; a = ("bin", op, a, self.unary())
            elif self.starts_factor(): a = ("bin", "*", a, self.unary())          # implicit multiplication: 2x, (a)(b), x sin(x)
            else: return a

    def unary(self):
        if self.is_op("-"): self.take(); return ("neg", self.unary())
        if self.is_op("+"): self.take(); return self.unary()
        return self.power()

    def power(self):
        base = self.atom()
        if self.is_op("^"): self.take(); return ("bin", "^", base, self.unary())       # right-associative, and 2^-x works
        return base

    def atom(self):
        k, v = self.peek()
        if k is None: raise ExprError("the formula ends too early")
        if k == "num": self.take(); return ("num", v)
        if k == "name":
            self.take()
            if v in self.funcs and self.is_op("("):
                self.take(); args = [self.sum()]
                while self.is_op(","): self.take(); args.append(self.sum())
                if not self.is_op(")"): raise ExprError(f"a closing bracket is missing after {v}(")
                self.take(); return ("call", v, args)
            if v in self.funcs:                                              # sin x  ->  sin(x)
                if not self.starts_factor(): raise ExprError(f"{v} needs a value, like {v}(x)")
                return ("call", v, [self.power()])
            if v in self.names: return ("var", v)
            if v in CONST: return ("num", CONST[v])
            if len(v) > 1 and all(c in self.names or c in CONST for c in v): return self._split(v)     # xy -> x*y
            raise ExprError(f"“{v}” is not a known variable or function here (known: {', '.join(sorted(self.names)) or 'no variables'})")
        if v == "(":
            self.take(); a = self.sum()
            if not self.is_op(")"): raise ExprError("a closing bracket is missing")
            self.take(); return a
        raise ExprError(f"unexpected “{v}”")

    def _split(self, v):
        node = None
        for c in v:
            leaf = ("var", c) if c in self.names else ("num", CONST[c])
            node = leaf if node is None else ("bin", "*", node, leaf)
        return node


def parse(text, names=("x",), funcs=None):
    """Text -> tree. `names` are the variables the formula may use (constants such as pi and e are always known)."""
    return Parser(str(text), names, funcs).parse()


# ---- evaluation: the tree becomes nested Python functions once, then runs fast
def _pow(a, b):
    try:
        r = a ** b
        return float("nan") if isinstance(r, complex) else r
    except ZeroDivisionError: return math.inf
    except OverflowError: return math.inf


def build(node):
    k = node[0]
    if k == "num": v = node[1]; return lambda env: v
    if k == "var": n = node[1]; return lambda env: env[n]
    if k == "neg": a = build(node[1]); return lambda env: -a(env)
    if k == "bin":
        op, a, b = node[1], build(node[2]), build(node[3])
        if op == "+": return lambda env: a(env) + b(env)
        if op == "-": return lambda env: a(env) - b(env)
        if op == "*": return lambda env: a(env) * b(env)
        if op == "/":
            def div(env):
                d = b(env)
                if d == 0: n = a(env); return math.nan if n == 0 else math.copysign(math.inf, n)
                return a(env) / d
            return div
        return lambda env: _pow(a(env), b(env))
    fn, args = FUNC[node[1]], [build(x) for x in node[2]]
    def call(env):
        try: return fn(*[g(env) for g in args])
        except (ValueError, ZeroDivisionError): return math.nan
        except OverflowError: return math.inf
    return call


class Formula:
    """A parsed formula you can call: ``Formula("x^2 + a", ("x",), a=3)(2) == 7``. Extra keyword values are constants such as sliders."""
    def __init__(self, text, names=("x",), **consts):
        self.text, self.names, self.consts = str(text).strip(), tuple(names), consts
        self.tree = parse(self.text, tuple(names) + tuple(consts)); self.fn = build(self.tree)

    def __call__(self, *vals):
        env = dict(self.consts); env.update(zip(self.names, vals))
        try: return self.fn(env)
        except (ValueError, ZeroDivisionError, OverflowError): return math.nan

    def uses(self, name): return name in variables(self.tree)

    def derivative(self, var=None):
        d = simplify(diff(self.tree, var or self.names[0])); f = Formula.__new__(Formula)
        f.text, f.names, f.consts, f.tree, f.fn = show(d), self.names, self.consts, d, build(d); return f


def variables(node, out=None):
    out = set() if out is None else out
    if node[0] == "var": out.add(node[1])
    elif node[0] == "neg": variables(node[1], out)
    elif node[0] == "bin": variables(node[2], out); variables(node[3], out)
    elif node[0] == "call":
        for a in node[2]: variables(a, out)
    return out


# ---- symbolic derivative
def N(v): return ("num", float(v))
def is_num(n, v=None): return n[0] == "num" and (v is None or n[1] == v)


def simplify(n):
    k = n[0]
    if k in ("num", "var"): return n
    if k == "neg":
        a = simplify(n[1])
        if is_num(a): return N(-a[1])
        if a[0] == "neg": return a[1]
        return ("neg", a)
    if k == "call": return ("call", n[1], [simplify(a) for a in n[2]])
    op, a, b = n[1], simplify(n[2]), simplify(n[3])
    if is_num(a) and is_num(b):
        try: r = build(("bin", op, a, b))({}); return N(r) if math.isfinite(r) else ("bin", op, a, b)
        except Exception: return ("bin", op, a, b)
    if op == "+":
        if is_num(a, 0): return b
        if is_num(b, 0): return a
        if b[0] == "neg": return simplify(("bin", "-", a, b[1]))
    if op == "-":
        if is_num(b, 0): return a
        if is_num(a, 0): return simplify(("neg", b))
        if a == b: return N(0)
    if op == "*":
        if is_num(a, 0) or is_num(b, 0): return N(0)
        if is_num(a, 1): return b
        if is_num(b, 1): return a
        if is_num(a, -1): return simplify(("neg", b))
        if is_num(b, -1): return simplify(("neg", a))
        if is_num(b) and not is_num(a): a, b = b, a                              # numbers first: 2*x, not x*2
        if a[0] == "neg": return simplify(("neg", ("bin", "*", a[1], b)))
        if b[0] == "neg": return simplify(("neg", ("bin", "*", a, b[1])))
    if op == "/":
        if is_num(a, 0): return N(0)
        if is_num(b, 1): return a
    if op == "^":
        if is_num(b, 0): return N(1)
        if is_num(b, 1): return a
        if is_num(a, 1): return N(1)
    return ("bin", op, a, b)


def diff(n, v):
    """d/dv of the tree (not simplified). Raises ExprError for a function it does not know how to differentiate."""
    k = n[0]
    if k == "num": return N(0)
    if k == "var": return N(1 if n[1] == v else 0)
    if k == "neg": return ("neg", diff(n[1], v))
    if k == "bin":
        op, a, b = n[1], n[2], n[3]; da, db = diff(a, v), diff(b, v)
        if op == "+": return ("bin", "+", da, db)
        if op == "-": return ("bin", "-", da, db)
        if op == "*": return ("bin", "+", ("bin", "*", da, b), ("bin", "*", a, db))
        if op == "/": return ("bin", "/", ("bin", "-", ("bin", "*", da, b), ("bin", "*", a, db)), ("bin", "^", b, N(2)))
        if v not in variables(b): return ("bin", "*", ("bin", "*", b, ("bin", "^", a, ("bin", "-", b, N(1)))), da)          # power rule
        return ("bin", "*", n, ("bin", "+", ("bin", "*", db, ("call", "ln", [a])), ("bin", "/", ("bin", "*", b, da), a)))      # a^b = e^(b ln a)
    f, args = n[1], n[2]; u = args[0]; du = diff(u, v)
    if len(args) > 1 and not (f == "log" and v not in variables(args[1])): raise ExprError(f"I cannot differentiate {f} with several arguments")
    one = N(1)
    table = {"sin": ("call", "cos", [u]), "cos": ("neg", ("call", "sin", [u])), "tan": ("bin", "^", ("call", "sec", [u]), N(2)), "exp": n, "ln": ("bin", "/", one, u),
             "log": ("bin", "/", one, ("bin", "*", u, ("call", "ln", [args[1]] if len(args) > 1 else [N(10)]))), "log10": ("bin", "/", one, ("bin", "*", u, N(math.log(10)))),
             "log2": ("bin", "/", one, ("bin", "*", u, N(math.log(2)))), "sqrt": ("bin", "/", one, ("bin", "*", N(2), n)), "abs": ("call", "sign", [u]),
             "sinh": ("call", "cosh", [u]), "cosh": ("call", "sinh", [u]), "tanh": ("bin", "-", one, ("bin", "^", n, N(2))),
             "asin": ("bin", "/", one, ("call", "sqrt", [("bin", "-", one, ("bin", "^", u, N(2)))])), "arcsin": ("bin", "/", one, ("call", "sqrt", [("bin", "-", one, ("bin", "^", u, N(2)))])),
             "acos": ("neg", ("bin", "/", one, ("call", "sqrt", [("bin", "-", one, ("bin", "^", u, N(2)))]))), "arccos": ("neg", ("bin", "/", one, ("call", "sqrt", [("bin", "-", one, ("bin", "^", u, N(2)))]))),
             "atan": ("bin", "/", one, ("bin", "+", one, ("bin", "^", u, N(2)))), "arctan": ("bin", "/", one, ("bin", "+", one, ("bin", "^", u, N(2)))),
             "sec": ("bin", "*", n, ("call", "tan", [u])), "csc": ("neg", ("bin", "*", n, ("call", "cot", [u]))), "cot": ("neg", ("bin", "^", ("call", "csc", [u]), N(2))),
             "sign": N(0), "floor": N(0), "ceil": N(0)}
    if f not in table: raise ExprError(f"I cannot differentiate {f}(…) symbolically")
    return ("bin", "*", table[f], du)


# ---- printing
PREC = {"+": 1, "-": 1, "*": 2, "/": 2, "^": 4}


def num_text(v):
    if v == int(v) and abs(v) < 1e12: return str(int(v))
    return f"{v:.6g}"


def show(n, parent=0, right=False):
    k = n[0]
    if k == "num":
        s = num_text(n[1]); return f"({s})" if n[1] < 0 and parent > 1 else s
    if k == "var": return n[1]
    if k == "neg":
        s = "-" + show(n[1], 3); return f"({s})" if parent > 1 else s
    if k == "call": return f"{n[1]}({', '.join(show(a) for a in n[2])})"
    op = n[1]; p = PREC[op]
    a = show(n[2], p if op != "^" else 5); b = show(n[3], p + (1 if op in "-/" else 0) if op != "^" else 3)
    if op == "*" and n[2][0] == "num" and n[3][0] in ("var", "call") : s = f"{a}{b}"      # 2x, 3sin(x)
    elif op == "^": s = f"{a}^{b}"
    else: s = f"{a} {op} {b}"
    return f"({s})" if p < parent else s
