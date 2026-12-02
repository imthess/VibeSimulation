"""Reads what is typed into the calculator: numbers (0xFF, 1.5e3), units (5 km, 20 °C), percent (10%), factorial (5!), lists [1, 2, 3], equations (x^2 = 4) and conversions (5 km to mi).
Gives a tree of tuples; calc.py evaluates it. Nothing is ever run as code."""
import re
from fractions import Fraction

from vibesimulation.workspaces.maths.core.expr import ExprError

TOKEN = re.compile(r"\s*(?:(0[xX][0-9a-fA-F]+|0[bB][01]+|0[oO][0-7]+|\d+\.?\d*(?:[eE][+-]?\d+)?|\.\d+(?:[eE][+-]?\d+)?)|(°[CF]|[A-Za-zµΩπθ°_][A-Za-z0-9_µΩ]*)|(->|\*\*|[-+*/^(),\[\]=!%<>]))")
KEYWORDS = {"to", "in", "as"}


def tokenize(text):
    text = (text.replace("×", "*").replace("÷", "/").replace("−", "-").replace("·", "*").replace("²", "^2").replace("³", "^3").replace("√", "sqrt").replace("∞", "inf").replace("≠", "!=").replace(" ", " "))
    out, i = [], 0
    while i < len(text):
        if not text[i:].strip(): break
        m = TOKEN.match(text, i)
        if not m: raise ExprError(f"I do not understand “{text[i:].strip()[:8]}”")
        i = m.end()
        if m.group(1) is not None:
            t = m.group(1)
            out.append(("num", Fraction(int(t, 0)) if t[:2].lower() in ("0x", "0b", "0o") else Fraction(t)))
        elif m.group(2) is not None:
            n = m.group(2).replace("π", "pi").replace("θ", "theta")
            out.append(("name", {"°C": "degC", "°F": "degF"}.get(n, n)))
        else: out.append(("op", "^" if m.group(3) == "**" else "->" if m.group(3) == "->" else m.group(3)))
    return out


class Parser:
    def __init__(self, text):
        self.text, self.t, self.i = text, tokenize(text), 0
        if not self.t: raise ExprError("nothing to calculate")

    def peek(self, k=0): return self.t[self.i + k] if self.i + k < len(self.t) else (None, None)
    def take(self): tok = self.t[self.i]; self.i += 1; return tok
    def op(self, *ops): k, v = self.peek(); return k == "op" and v in ops
    def kw(self): k, v = self.peek(); return k == "name" and v in KEYWORDS

    def parse(self):
        node = self.convert()
        if self.i < len(self.t): raise ExprError(f"unexpected “{self.t[self.i][1]}”")
        return node

    def convert(self):
        a = self.equation()
        while self.kw() or self.op("->"):
            self.take(); a = ("to", a, self.product(stop_kw=True))
        return a

    def equation(self):
        a = self.sum()
        if self.op("="): self.take(); return ("eq", a, self.sum())
        if self.op("<", ">"): o = self.take()[1]; return ("cmp", o, a, self.sum())
        if self.op("!") and self.peek(1) == ("op", "="): self.take(); self.take(); return ("cmp", "!=", a, self.sum())
        return a

    def sum(self):
        a = self.product()
        while self.op("+", "-"): o = self.take()[1]; a = ("bin", o, a, self.product())
        return a

    def starts_factor(self, stop_kw):
        k, v = self.peek()
        if k == "name" and v in KEYWORDS: return False
        if k == "name" and v in ("of", "mod"): return False
        return k in ("num", "name") or (k == "op" and v in ("(", "["))

    def implicit(self, stop_kw):
        """Things written side by side multiply, and bind tighter than / :  10 m / 2 s  is  10m / 2s,  1/2x is 1/(2x)."""
        a = self.unary()
        while self.starts_factor(stop_kw): a = ("bin", "*", a, self.unary())
        return a

    def product(self, stop_kw=False):
        a = self.implicit(stop_kw)
        while True:
            if self.op("*", "/"): o = self.take()[1]; a = ("bin", o, a, self.implicit(stop_kw))
            elif self.peek() == ("name", "mod") and self.peek(1)[0] is not None: self.take(); a = ("bin", "mod", a, self.implicit(stop_kw))
            elif self.peek() == ("name", "of"): self.take(); a = ("of", a, self.implicit(stop_kw))
            else: return a

    def unary(self):
        if self.op("-"): self.take(); return ("neg", self.unary())
        if self.op("+"): self.take(); return self.unary()
        return self.power()

    def power(self):
        a = self.postfix()
        if self.op("^"): self.take(); return ("bin", "^", a, self.unary())
        return a

    def postfix(self):
        a = self.atom()
        while True:
            if self.op("!") and self.peek(1) != ("op", "="): self.take(); a = ("fact", a)
            elif self.op("%"): self.take(); a = ("pct", a)
            else: return a

    def atom(self):
        k, v = self.peek()
        if k is None: raise ExprError("the expression ends too early")
        if k == "num": self.take(); return ("num", v)
        if k == "name":
            self.take()
            if self.op("("):
                self.take(); args, texts = [], []
                if not self.op(")"):
                    while True:
                        start = self.i; args.append(self.convert()); texts.append(self.source(start, self.i))
                        if self.op(","): self.take(); continue
                        break
                if not self.op(")"): raise ExprError(f"a closing bracket is missing after {v}(")
                self.take(); return ("call", v, args, texts)
            return ("name", v)
        if v == "(":
            self.take(); a = self.convert()
            if not self.op(")"): raise ExprError("a closing bracket is missing")
            self.take(); return a
        if v == "[":
            self.take(); items = []
            if not self.op("]"):
                while True:
                    items.append(self.convert())
                    if self.op(","): self.take(); continue
                    break
            if not self.op("]"): raise ExprError("a closing ] is missing")
            self.take(); return ("list", items)
        raise ExprError(f"unexpected “{v}”")

    def source(self, a, b):
        """The text of tokens a..b-1 again (used to hand a formula to diff / integrate / sum / solve as text)."""
        parts = []
        for k, v in self.t[a:b]: parts.append(("{}".format(v) if k != "num" else (str(v.numerator) if v.denominator == 1 else f"({v.numerator}/{v.denominator})")))
        out = ""
        for p in parts:
            if out and (out[-1].isalnum() or out[-1] in "_)") and (p[0].isalnum() or p[0] == "_"): out += " "
            out += p
        return out


def parse(text): return Parser(str(text)).parse()
