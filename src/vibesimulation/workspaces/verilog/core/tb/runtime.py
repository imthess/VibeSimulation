"""Evaluating Verilog expressions on live values.

It reuses the circuit builder (`Mod`): every net reads as a constant, so each operator folds into a number at once and
the width and sign rules are exactly the ones used to build circuits.
"""
import math
import struct
from vibesimulation.workspaces.logisim.core.bits import mask
from vibesimulation.workspaces.verilog.core.elab import Mod, V
from vibesimulation.workspaces.verilog.core.tb.format import unescape
from vibesimulation.workspaces.verilog.core.tb.fourval import FourValue
REAL_MATH = {"$sqrt": math.sqrt, "$pow": math.pow, "$exp": math.exp, "$ln": math.log, "$log10": math.log10, "$sin": math.sin, "$cos": math.cos, "$tan": math.tan,
             "$asin": math.asin, "$acos": math.acos, "$atan": math.atan, "$atan2": math.atan2, "$floor": math.floor, "$ceil": math.ceil, "$hypot": math.hypot,
             "$sinh": math.sinh, "$cosh": math.cosh, "$tanh": math.tanh}
REAL_FNS = set(REAL_MATH) | {"$itor", "$realtime", "$bitstoreal"}
ARITH = {"+", "-", "*", "/", "**"}
CMP = {"<", "<=", ">", ">=", "==", "!=", "&&", "||"}


class Runtime(FourValue, Mod):
    """The testbench module seen as values: `values` maps a name to its current number, `arrays` holds memories."""
    live = True                     # numbers, not a circuit: recursion and text strings are allowed
    def __init__(self, ctx, ast, values, arrays, clock, rng):
        super().__init__(ctx, ast, {}, ast.name)
        self.values, self.arrays, self.clock, self.prng = values, arrays, clock, rng
        self.bvals = {}; self.barrays = {}                  # the "unknown" planes of values and memories (see val4.py)
        self.eval_params({})
        self.items = self.expand_items(ast.items); self.register_subprograms(self.items)
        self.declare()
        self.call_depth = 0

    # ---- real numbers: kept as 64-bit IEEE patterns in `values`, calculated with Python floats
    def real_set(self): return self.__dict__.setdefault("_reals", {nm for it in self.items if it.kind == "net" and getattr(it, "isreal", False) for nm, _, _ in it.names})

    def is_real(self, e):
        k = e.kind
        if k == "real": return True
        if k == "paren": return self.is_real(e.x)
        if k == "id": return e.name in self.real_set()
        if k == "sysfn": return e.fn in REAL_FNS
        if k == "un": return e.op in ("+", "-") and self.is_real(e.x)
        if k == "bin": return e.op in ARITH and (self.is_real(e.a) or self.is_real(e.b))
        if k == "cond": return self.is_real(e.a) or self.is_real(e.b)
        return False

    def has_real(self, e):
        """An integer-valued expression that compares or tests real values (r < 2.5, !r, a && r)."""
        k = e.kind
        if k == "bin" and e.op in CMP: return self.is_real(e.a) or self.is_real(e.b) or self.has_real(e.a) or self.has_real(e.b)
        if k == "un" and e.op == "!": return self.is_real(e.x) or self.has_real(e.x)
        if k == "paren": return self.has_real(e.x)
        return False

    @staticmethod
    def bits_of(v): return struct.unpack(">Q", struct.pack(">d", float(v)))[0]

    @staticmethod
    def float_of(bits): return struct.unpack(">d", struct.pack(">Q", bits & mask(64)))[0]

    def rv(self, e):
        """The value of any expression as a float."""
        k = e.kind
        if k == "real": return e.val
        if k == "paren": return self.rv(e.x)
        if k == "id" and e.name in self.real_set(): return self.float_of(self.values.get(e.name, 0))
        if k == "sysfn" and e.fn in REAL_FNS: return self.real_fn(e)
        if k == "un" and e.op in ("-", "+") and self.is_real(e.x): x = self.rv(e.x); return -x if e.op == "-" else x
        if k == "bin" and self.is_real(e):
            a, b = self.rv(e.a), self.rv(e.b); op = e.op
            try:
                if op == "+": return a + b
                if op == "-": return a - b
                if op == "*": return a * b
                if op == "/": return a / b
                if op == "**": return float(a ** b)
            except ZeroDivisionError: return math.copysign(math.inf, a) if a else math.nan
            except (OverflowError, ValueError): return math.nan
        if k == "cond" and self.is_real(e): return self.rv(e.a) if self.truth(e.c) else self.rv(e.b)
        v, w, s = self.value(e)
        return float(v - (1 << w) if s and v >> (w - 1) & 1 else v)

    def real_fn(self, e):
        f = e.fn; a = [self.rv(x) for x in e.args]
        if f == "$itor": return a[0]
        if f == "$realtime": return float(self.clock())
        if f == "$bitstoreal": return self.float_of(int(a[0]))
        fn = REAL_MATH.get(f)
        if fn is None: self.err(f"{f} is not supported", e.line)
        try: return float(fn(*a))
        except (ValueError, OverflowError, ZeroDivisionError): return math.nan

    def to_int(self, x):
        if x != x or x in (math.inf, -math.inf): return 0
        return int(math.floor(abs(x) + 0.5)) * (-1 if x < 0 else 1)

    def real_test(self, e):
        if e.kind == "paren": return self.real_test(e.x)
        if e.kind == "un": return not self.rv(e.x)
        a, b = self.rv(e.a), self.rv(e.b); op = e.op
        return {"<": a < b, "<=": a <= b, ">": a > b, ">=": a >= b, "==": a == b, "!=": a != b, "&&": bool(a) and bool(b), "||": bool(a) or bool(b)}[op]

    # ---- text strings are numbers (one byte per character, first character in the high bits)
    def text(self, e): return unescape(e.val)

    def info(self, e):
        if self.is_real(e): return (32, True, True)
        if self.has_real(e): return (1, False, True)
        if e.kind == "bin" and e.op == "**" and not self.is_real(e):            # the result is as wide as the left operand (not 32 bits)
            wa, sa, _ = self.info(e.a); return (wa, sa, False)
        if e.kind == "str": return (max(8, 8 * len(self.text(e))), False, True)
        return super().info(e)

    def ev(self, e, W, S, Nn):
        if self.xmode and self.touches(e) and not self.is_real(e):
            a, b = self.ev4(e, W, S, Nn); return self.b.const(a & ~b & mask(Nn), Nn)      # a caller that needs a plain number reads x and z as 0
        if self.is_real(e): return self.b.const(self.to_int(self.rv(e)) & mask(Nn), Nn)       # a real used as an integer is rounded
        if self.has_real(e): return self.b.const(int(self.real_test(e)), Nn)
        if e.kind == "str":
            t = self.text(e); v = int.from_bytes(t.encode("latin-1", "replace"), "big") if t else 0
            return self.b.const(v & mask(Nn), Nn)
        return super().ev(e, W, S, Nn)

    # ---- names
    def readnet(self, name, line=None):
        n = self.net(name, line)
        if self.env is not None and name in self.env.rd: return self.mat_var(n, self.env.rd[name])      # a local of a function being built
        if n.pre is not None: return n.pre
        return V("c", self.values.get(name, 0) & mask(n.w), n.w)

    def read_bits(self, n, lo, hi, e): return self.b.slice(self.readnet(n.name), lo, hi)

    def ci_name(self, e):
        if e.name in self.params: return self.params[e.name][0]
        n = self.nets.get(e.name)
        if n is None: self.err(f"'{e.name}' is not declared", e.line)
        ev = self.env.rd.get(e.name) if self.env is not None else None
        if isinstance(ev, V) and ev.k == "c": v = ev.x
        elif n.pre is not None and n.pre.k == "c": v = n.pre.x
        else: v = self.values.get(e.name, 0) & mask(n.w)
        return v - (1 << n.w) if n.signed and v >> (n.w - 1) & 1 else v

    # ---- memories
    def mem_read(self, e):
        m = self.mems[e.base.name]; i = self.ci(e.idx)
        return self.b.const(self.arrays[m.name].get(i, 0) if 0 <= i < m.depth else 0, m.w)

    # ---- system functions
    def sysfn_info(self, e):
        f = e.fn
        if f in ("$rtoi", "$realtobits"): return (32 if f == "$rtoi" else 64, f == "$rtoi", True)
        if f in ("$time", "$realtime"): return (64, False, True)
        if f == "$stime": return (32, False, True)
        if f == "$random": return (32, True, True)
        if f in ("$urandom", "$urandom_range"): return (32, False, True)
        if f == "$bits": return (32, False, True)
        self.err(f"{f} is not supported", e.line)

    def sysfn_value(self, e):
        f = e.fn; b = self.b
        if f == "$rtoi": return b.const(int(math.trunc(self.rv(e.args[0])) if math.isfinite(self.rv(e.args[0])) else 0) & 0xFFFFFFFF, 32)
        if f == "$realtobits": return b.const(self.bits_of(self.rv(e.args[0])), 64)
        if f in ("$time", "$realtime"): return b.const(self.clock(), 64)
        if f == "$stime": return b.const(self.clock() & 0xFFFFFFFF, 32)
        if f == "$random":
            if e.args:
                seed = self.ci(e.args[0]); v, new = self.prng.random(seed)
                self.store_seed(e.args[0], new)
            else: v, _ = self.prng.random()
            return b.const(v & 0xFFFFFFFF, 32)
        if f == "$urandom": return b.const(self.prng.urandom(), 32)
        if f == "$urandom_range":
            hi = self.ci(e.args[0]); lo = self.ci(e.args[1]) if len(e.args) > 1 else 0
            return b.const(self.prng.urandom_range(hi, lo), 32)
        if f == "$bits": return b.const(self.info(e.args[0])[0], 32)
        self.err(f"{f} is not supported", e.line)

    def store_seed(self, lv, value):
        parts = self.lv_parts(lv)
        for n, lo, hi in parts: self.values[n.name] = value & mask(n.w)

    # ---- evaluating
    def value(self, e):
        """(number, width, signed) of an expression on its own."""
        w, s, _ = self.info(e)
        v = self.ev(e, w, s, w)
        if v.k != "c": self.err("internal: this expression did not reduce to a number", e.line)
        return v.x, w, s

    def value_in(self, e, width):
        """The expression assigned to something `width` bits wide (Verilog assignment rules)."""
        w, s, _ = self.info(e)
        v = self.ev(e, max(width, w), s, width)
        if v.k != "c": self.err("internal: this expression did not reduce to a number", e.line)
        return v.x

    def truth(self, e):
        if self.xmode and self.touches(e) and not self.is_real(e): return self.truth4(e) == 1     # x is not true
        v, w, s = self.value(e); return v != 0
