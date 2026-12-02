"""Parser: tokens -> statement and expression trees (tuples). Statements carry (kind, line, ...)."""
from .lexer import tokenize
from .values import LabError

COMMANDS = {"hold", "grid", "close", "clear", "clc", "format", "figure", "clf", "axis", "box", "more", "warning", "clearvars", "echo", "colorbar", "shading"}


class Parser:
    def __init__(self, src):
        self.t = tokenize(src); self.p = 0; self.src_lines = src.split("\n"); self.funcs = []

    # ---- token helpers
    @property
    def cur(self): return self.t[self.p]
    def peek(self, k=1): return self.t[min(self.p + k, len(self.t) - 1)]
    def at(self, k, v=None): c = self.cur; return c.k == k and (v is None or c.v == v)
    def at_op(self, *vs): c = self.cur; return c.k == "op" and c.v in vs
    def eat(self): c = self.cur; self.p += 1; return c
    def expect(self, k, v=None):
        if not self.at(k, v): raise LabError(f"expected {v or k} but found '{self.cur.v if self.cur.k != 'nl' else 'end of line'}'", self.cur.line)
        return self.eat()
    def skip_nl(self):
        while self.cur.k in ("nl", ";", ","): self.eat()

    # ---- statements
    def program(self):
        out = []
        self.skip_nl()
        while not self.at("eof"): out.append(self.statement()); self.skip_nl()
        return out

    def block(self, *stops):
        out = []; self.skip_nl()
        while not (self.at("kw") and self.cur.v in stops) and not self.at("eof"): out.append(self.statement()); self.skip_nl()
        return out

    def end_stmt(self):
        """returns True if the result is to be shown (no semicolon)"""
        show = True
        if self.at(";"): show = False
        if self.cur.k in (";", ",", "nl"): self.eat()
        return show

    def statement(self):
        c = self.cur; line = c.line
        if c.k == "kw":
            w = c.v
            if w == "if": return self.s_if()
            if w == "for": return self.s_for()
            if w == "while":
                self.eat(); cond = self.expr(); body = self.block("end"); self.expect("kw", "end"); return ("while", line, cond, body)
            if w == "switch": return self.s_switch()
            if w == "try":
                self.eat(); body = self.block("catch", "end"); name = None; handler = []
                if self.at("kw", "catch"):
                    self.eat()
                    if self.at("id") and self.peek().k in ("nl", ";"): name = self.eat().v
                    handler = self.block("end")
                self.expect("kw", "end"); return ("try", line, body, name, handler)
            if w == "function": return self.s_function()
            if w in ("return", "break", "continue"): self.eat(); self.end_stmt(); return (w, line)
            if w in ("global", "persistent"):
                self.eat(); names = []
                while self.at("id"): names.append(self.eat().v)
                self.end_stmt(); return ("global", line, names)
            raise LabError(f"unexpected '{w}'", line)
        # command syntax:  hold on / grid on / close all
        if c.k == "id" and c.v in COMMANDS and self.peek().k in ("id", "nl", ";", "num") and not (self.peek().k == "op"):
            self.eat(); args = []
            while self.cur.k in ("id", "num", "str"): a = self.eat(); args.append(a.v if a.k != "num" else str(a.v))
            self.end_stmt(); return ("expr", line, ("index", ("id", c.v), [("str", a) for a in args]), False)
        # multi-assignment [a, b] = ...
        if self.at("["):
            save = self.p
            try:
                names = self.try_multi()
            except LabError: names = None
            if names is not None:
                rhs = self.expr(); show = self.end_stmt(); return ("massign", line, names, rhs, show)
            self.p = save
        e = self.expr()
        if self.at_op("="):
            self.eat(); rhs = self.expr(); show = self.end_stmt()
            if e[0] not in ("id", "index", "field", "cellidx"): raise LabError("cannot assign to that", line)
            return ("assign", line, e, rhs, show)
        show = self.end_stmt(); return ("expr", line, e, show)

    def try_multi(self):
        self.expect("[")
        names = []
        while not self.at("]"):
            if self.at(","): self.eat(); continue
            if self.at_op("~"): self.eat(); names.append(None); continue
            e = self.postfix(self.primary())
            if e[0] not in ("id", "index", "field"): return None
            names.append(e)
        self.expect("]")
        if not self.at_op("="): return None
        self.eat(); return names

    def s_if(self):
        line = self.eat().line; arms = []
        cond = self.expr(); body = self.block("elseif", "else", "end"); arms.append((cond, body)); other = []
        while True:
            if self.at("kw", "elseif"): self.eat(); cond = self.expr(); body = self.block("elseif", "else", "end"); arms.append((cond, body))
            elif self.at("kw", "else"): self.eat(); other = self.block("end")
            else: break
        self.expect("kw", "end"); return ("if", line, arms, other)

    def s_for(self):
        line = self.eat().line; paren = False
        if self.at("("): paren = True; self.eat()
        var = self.expect("id").v; self.expect("op", "="); rng = self.expr()
        if paren and self.at(")"): self.eat()
        body = self.block("end"); self.expect("kw", "end"); return ("for", line, var, rng, body)

    def s_switch(self):
        line = self.eat().line; subject = self.expr(); self.skip_nl(); cases = []; other = []
        while True:
            self.skip_nl()
            if self.at("kw", "case"): self.eat(); val = self.expr(); body = self.block("case", "otherwise", "end"); cases.append((val, body))
            elif self.at("kw", "otherwise"): self.eat(); other = self.block("case", "otherwise", "end")
            else: break
        self.expect("kw", "end"); return ("switch", line, subject, cases, other)

    def s_function(self):
        line = self.eat().line; outs = []
        if self.at("["):
            self.eat()
            while not self.at("]"):
                if self.at(","): self.eat(); continue
                outs.append(self.expect("id").v)
            self.eat(); self.expect("op", "="); name = self.expect("id").v
        else:
            first = self.expect("id").v
            if self.at_op("="): self.eat(); outs = [first]; name = self.expect("id").v
            else: name = first
        while self.at("op", ".") : self.eat(); name += "." + self.expect("id").v
        params = []
        if self.at("("):
            self.eat()
            while not self.at(")"):
                if self.at(","): self.eat(); continue
                if self.at_op("~"): self.eat(); params.append("~"); continue
                params.append(self.expect("id").v)
                if self.at_op("="): raise LabError("default argument values are not supported", self.cur.line)
            self.eat()
        body = self.block("end", "function")
        if self.at("kw", "end"): self.eat()
        return ("function", line, name, params, outs, body)

    # ---- expressions (lowest to highest precedence)
    def expr(self): return self.oror()

    def oror(self):
        a = self.andand()
        while self.at_op("||"): self.eat(); a = ("oror", a, self.andand())
        return a

    def andand(self):
        a = self.elor()
        while self.at_op("&&"): self.eat(); a = ("andand", a, self.elor())
        return a

    def elor(self):
        a = self.eland()
        while self.at_op("|"): self.eat(); a = ("bin", "|", a, self.eland())
        return a

    def eland(self):
        a = self.cmp()
        while self.at_op("&"): self.eat(); a = ("bin", "&", a, self.cmp())
        return a

    def cmp(self):
        a = self.range_()
        while self.at_op("==", "~=", "<", ">", "<=", ">="): op = self.eat().v; a = ("bin", op, a, self.range_())
        return a

    def range_(self):
        if self.at_op(":") and self.peek().k in (")", ",") : self.eat(); return ("colon",)
        a = self.additive()
        if self.at_op(":") and self.peek().k not in (")", ",", "]"):
            self.eat(); b = self.additive()
            if self.at_op(":") and self.peek().k not in (")", ",", "]"): self.eat(); c = self.additive(); return ("range", a, b, c)
            return ("range", a, None, b)
        return a

    def additive(self):
        a = self.mult()
        while self.at_op("+", "-") and not (self.cur.sp and not self.peek().sp and self.in_matrix()): op = self.eat().v; a = ("bin", op, a, self.mult())
        return a

    def in_matrix(self): return False

    def mult(self):
        a = self.unary()
        while self.at_op("*", "/", ".*", "./", "\\", ".\\"): op = self.eat().v; a = ("bin", op, a, self.unary())
        return a

    def unary(self):
        if self.at_op("-", "+", "~"):
            op = self.eat().v; a = self.unary(); return ("neg", a) if op == "-" else a if op == "+" else ("not", a)
        return self.power()

    def power(self):
        a = self.postfix(self.primary())
        while self.at_op("^", ".^"):
            op = self.eat().v
            if self.at_op("-", "+", "~"): s = self.eat().v; b = self.power_operand(); b = ("neg", b) if s == "-" else ("not", b) if s == "~" else b
            else: b = self.power_operand()
            a = ("bin", op, a, b)
        return a

    def power_operand(self): return self.postfix(self.primary())

    def args(self, close):
        out = []
        while not self.at(close):
            if self.at(","): self.eat(); continue
            out.append(self.expr())
        self.expect(close); return out

    def postfix(self, a):
        while True:
            c = self.cur
            if c.k == "(" and not (c.sp and self.in_brackets_hint): a = ("index", a, self.eat() and self.args(")"))
            elif c.k == "{" and not c.sp: self.eat(); a = ("cellidx", a, self.args("}"))
            elif c.k == "op" and c.v == "." and self.peek().k == "id" and not c.sp: self.eat(); a = ("field", a, self.eat().v)
            elif c.k == "op" and c.v == "." and self.peek().k == "(": self.eat(); self.eat(); e = self.expr(); self.expect(")"); a = ("dynfield", a, e)
            elif c.k in ("'", ".'"): self.eat(); a = ("transpose", a, c.k == "'")
            else: return a
    in_brackets_hint = False

    def primary(self):
        c = self.cur
        if c.k == "num": self.eat(); return ("num", c.v)
        if c.k == "str": self.eat(); return ("str", c.v)
        if c.k == "id": self.eat(); return ("id", c.v)
        if c.k == "end": self.eat(); return ("end",)
        if c.k == "(":
            self.eat(); e = self.expr(); self.expect(")"); return ("paren", e)
        if c.k == "[":
            self.eat(); return ("matrix", self.matrix_rows("]"))
        if c.k == "{":
            self.eat(); return ("cell", self.matrix_rows("}"))
        if c.k == "op" and c.v == "@":
            self.eat()
            if self.at("("):
                self.eat(); params = []
                while not self.at(")"):
                    if self.at(","): self.eat(); continue
                    params.append("~" if self.at_op("~") and self.eat() else self.expect("id").v)
                self.eat(); start = self.p; body = self.expr(); return ("anon", params, body, self.text_of(start))
            name = self.expect("id").v
            while self.at_op(".") and self.peek().k == "id": self.eat(); name += "." + self.eat().v
            return ("fhandle", name)
        if c.k == "op" and c.v == ":": self.eat(); return ("colon",)
        raise LabError(f"unexpected '{c.v if c.k != 'nl' else 'end of line'}'", c.line)

    def text_of(self, start):
        return " ".join((t.raw or str(t.v)) if t.k != "str" else repr(t.v) for t in self.t[start:self.p] if t.k not in ("nl",))

    def matrix_rows(self, close):
        rows = [[]]
        while not self.at(close):
            if self.at("eof") or self.at("nl"): raise LabError("missing closing bracket", self.cur.line)
            if self.at(";"): self.eat(); rows.append([]); continue
            if self.at(","): self.eat(); continue
            rows[-1].append(self.matrix_elem())
        self.eat(); return [r for r in rows if r]

    def matrix_elem(self):
        self.in_brackets_hint = True
        try: return self.expr()
        finally: self.in_brackets_hint = False


def parse(src):
    p = Parser(src); return p.program()
