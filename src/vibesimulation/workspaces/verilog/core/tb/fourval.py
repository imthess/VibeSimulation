"""Expressions of a testbench evaluated with four values (see val4.py): the mixin of `Runtime`.

`ev4(e, W, S, N)` mirrors `Mod.ev`: the expression is evaluated in a W-bit context of signedness S and the low N bits are kept, but the
result is a pair (a, b) of planes.  Operators whose result is "all x" as soon as one operand bit is unknown (+ - * / % ** relational
operators, a variable shift amount ...) hand known operands to the old two-value evaluator, so both paths agree on every ordinary number.
"""
from vibesimulation.workspaces.logisim.core.bits import mask
from vibesimulation.workspaces.verilog.core.astutil import walk
from vibesimulation.workspaces.verilog.core.elab import Mod
from vibesimulation.workspaces.verilog.core.tb import val4 as V4


class FourValue:
    xmode = False                                           # set by the simulation: variables start as x and unknown bits are tracked

    # ------------------------------------------------------------------ when is the four-value path needed?
    def x_scan(self, e):
        cache = self.__dict__.setdefault("_scan", {}); r = cache.get(id(e))
        if r is None:
            names, special = set(), False
            for n in walk(e):
                k = n.kind
                if k == "id" and n.name in self.nets: names.add(n.name)
                elif k in ("index", "slice", "islice", "fcall") or (k == "bin" and n.op in ("/", "%")): special = True            # a select can be out of range (x); a call can get an x argument
                elif k == "num" and (n.num.xmask or n.num.zmask): special = True
                elif k == "sysfn" and n.fn == "$isunknown": special = True
            r = cache[id(e)] = (tuple(names), special, e)
        return r

    def touches(self, e):
        if not self.xmode: return False
        names, special, _ = self.x_scan(e)
        return special or any(self.bvals.get(n) for n in names)

    # ------------------------------------------------------------------ reading variables and memories
    def read4(self, name):
        n = self.nets[name]; m = mask(n.w)
        if n.pre is not None or (self.env is not None and name in self.env.rd):          # a local of a function being built is a constant
            return self.readnet(name).x & m, 0
        return self.values.get(name, 0) & m, self.bvals.get(name, 0) & m

    def mem_word4(self, name, i):
        m = self.mems[name]
        if not 0 <= i < m.depth: return V4.all_x(m.w)
        a = self.arrays[name].get(i)
        if a is None: return V4.all_x(m.w) if self.xmode else (0, 0)
        return a & mask(m.w), self.barrays.get(name, {}).get(i, 0) & mask(m.w)

    # ------------------------------------------------------------------ entry points
    def self4(self, e):
        w, s, _ = self.info(e); a, b = self.ev4(e, w, s, w); return a, b, w, s

    def val_any(self, e, width):
        """(a, b) of `e` assigned to something `width` bits wide: the four-value path only when it is needed."""
        if self.touches(e) and not self.is_real(e): return self.val4_in(e, width)
        return self.value_in(e, width), 0

    def val4_in(self, e, width):
        """The expression assigned to something `width` bits wide (Verilog assignment rules), as (a, b)."""
        w, s, _ = self.info(e)
        return self.ev4(e, max(width, w), s, width)

    def truth4(self, e):
        a, b, w, s = self.self4(e); return V4.truth(a, b)

    def sample(self, e):
        """(a, b) of the whole value: what an event control compares."""
        if self.touches(e): a, b, w, s = self.self4(e); return a, b
        return self.value(e)[0], 0

    # ------------------------------------------------------------------ the evaluator
    def ev4(self, e, W, S, Nn):
        k = e.kind; self.line = e.line or self.line
        if k == "paren": return self.ev4(e.x, W, S, Nn)
        if k == "str" or self.is_real(e): return Mod.ev(self, e, W, S, Nn).x, 0          # text and reals have no unknown bits
        if k == "num":
            n = e.num; w = n.width or 32
            a, b = (n.bits | n.xmask) & mask(w), (n.xmask | n.zmask) & mask(w)
            sign = S
            if n.width is None and n.based and (n.xmask | n.zmask) >> (w - 1) & 1 and Nn > w: sign = True        # 'bx fills the whole context
            return V4.ext(a, b, w, Nn, sign)
        if k == "id" and e.name in self.params:
            val, w, sg = self.params[e.name]; a = val & mask(w); return V4.ext(a, 0, w, Nn, S)
        if k in ("id", "index", "slice", "islice", "concat", "repl", "fcall", "sysfn", "call"):
            a, b, w = self.leaf4(e); return V4.ext(a, b, w, Nn, S)
        if k == "un": return self.un4(e, W, S, Nn)
        if k == "bin": return self.bin4(e, W, S, Nn)
        if k == "cond":
            t = self.truth4(e.c)
            if t == 1: return self.ev4(e.a, W, S, Nn)
            if t == 0: return self.ev4(e.b, W, S, Nn)
            return V4.merge(self.ev4(e.a, W, S, Nn), self.ev4(e.b, W, S, Nn), Nn)
        self.err("this kind of expression is not supported", e.line)

    def known_or_x(self, e, W, S, Nn, parts):
        """Evaluate `e` the old way when none of `parts` (pairs) has an unknown bit; otherwise the result is all x."""
        if any(b for a, b in parts): return V4.all_x(Nn)
        return Mod.ev(self, e, W, S, Nn).x, 0

    # ---- unary
    def un4(self, e, W, S, Nn):
        op = e.op
        if op == "+": return self.ev4(e.x, W, S, Nn)
        if op == "~": a, b = self.ev4(e.x, W, S, Nn); return V4.b_not(a, b, Nn)
        if op == "-":
            a, b = self.ev4(e.x, W, S, Nn)
            return V4.all_x(Nn) if b else ((-a) & mask(Nn), 0)
        a, b, w, s = self.self4(e.x)
        if op == "!": return V4.ext(*V4.from_truth(V4.t_not(V4.truth(a, b))), 1, Nn, False)
        return V4.ext(*V4.reduce(op, a, b, w), 1, Nn, False)

    # ---- binary
    def bin4(self, e, W, S, Nn):
        o = e.op
        if o in ("&", "|", "^", "~^"):
            x, y = self.ev4(e.a, W, S, Nn), self.ev4(e.b, W, S, Nn)
            return {"&": V4.b_and, "|": V4.b_or, "^": V4.b_xor, "~^": V4.b_xnor}[o](x, y, Nn)
        if o in ("+", "-", "*"):
            x, y = self.ev4(e.a, W, S, Nn), self.ev4(e.b, W, S, Nn)
            if x[1] or y[1]: return V4.all_x(Nn)
            r = x[0] + y[0] if o == "+" else x[0] - y[0] if o == "-" else x[0] * y[0]
            return r & mask(Nn), 0
        if o in ("/", "%"):
            x, y = self.ev4(e.a, W, S, W), self.ev4(e.b, W, S, W)
            if x[1] or y[1] or y[0] == 0: return V4.all_x(Nn)
            return self.known_or_x(e, W, S, Nn, [x, y])
        if o == "**":
            x, y = self.self4(e.a), self.self4(e.b)
            return self.known_or_x(e, W, S, Nn, [x[:2], y[:2]])
        if o in ("==", "!=", "===", "!==", "<", "<=", ">", ">="):
            wa, sa, _ = self.info(e.a); wb, sb, _ = self.info(e.b); Wc, Sc = max(wa, wb), sa and sb
            x, y = self.ev4(e.a, Wc, Sc, Wc), self.ev4(e.b, Wc, Sc, Wc)
            if o in ("===", "!=="):
                r = V4.ceq(x, y, Wc); r = r if o == "===" else 1 - r
            elif o in ("==", "!="):
                r = V4.eq(x, y, Wc); r = r if o == "==" else V4.t_not(r)
            elif x[1] or y[1]: r = "x"
            else:
                p, q = V4.to_int(x[0], Wc, Sc), V4.to_int(y[0], Wc, Sc)
                r = int({"<": p < q, "<=": p <= q, ">": p > q, ">=": p >= q}[o])
            return V4.ext(*V4.from_truth(r), 1, Nn, False)
        if o in ("&&", "||"):
            p, q = self.truth4(e.a), self.truth4(e.b)
            r = V4.t_and(p, q) if o == "&&" else V4.t_or(p, q)
            return V4.ext(*V4.from_truth(r), 1, Nn, False)
        if o in ("<<", ">>", "<<<", ">>>"):
            left = o in ("<<", "<<<"); arith = o == ">>>" and S; wa = self.info(e.a)[0]
            if left: Wr, x = Nn, self.ev4(e.a, W, S, Nn)
            elif not S and self.info(e.a)[2]: Wr = wa; x = self.ev4(e.a, wa, False, wa)
            else: Wr = W; x = self.ev4(e.a, W, S, W)
            amt = self.self4(e.b)
            if amt[1]: return V4.all_x(Nn)
            r = V4.shift(x[0], x[1], Wr, amt[0], "ll" if left else "ar" if arith else "lr") if amt[0] < Wr else (
                V4.shift(x[0], x[1], Wr, Wr, "ar") if arith else (0, 0))
            return V4.ext(r[0], r[1], Wr, Nn, False)
        self.err(f"the operator '{o}' is not supported", e.line)

    # ---- self-determined leaves
    def leaf4(self, e):
        """(a, b, width) of a context-free node at its own width."""
        k = e.kind
        if k == "paren": return self.leaf4(e.x)
        if k == "id":
            if e.name in self.params: val, w, sg = self.params[e.name]; return val & mask(w), 0, w
            n = self.net(e.name, e.line); a, b = self.read4(e.name); return a, b, n.w
        if k == "num": a, b = self.ev4(e, *(self.info(e)[0], self.info(e)[1], self.info(e)[0])); return a, b, self.info(e)[0]
        if k == "call":
            if e.fn == "$clog2": return Mod.leaf(self, e).x, 0, 32
            a, b, w, s = self.self4(e.arg); return a, b, w
        if k == "concat":
            a = b = w = 0
            for p in reversed(e.parts):
                pa, pb, pw, ps = self.self4(p); a |= pa << w; b |= pb << w; w += pw
            return a, b, w
        if k == "repl":
            cnt = self.ci(e.count); pa = pb = pw = 0
            for p in reversed(e.parts):
                x, y, w, s = self.self4(p); pa |= x << pw; pb |= y << pw; pw += w
            a = b = 0
            for i in range(cnt): a |= pa << (i * pw); b |= pb << (i * pw)
            return a, b, cnt * pw
        if k == "sysfn": return self.sysfn4(e)
        if k == "fcall":
            args = [self.self4(x) for x in e.args]; w, s, _ = self.info(e)
            if any(b for a, b, _, _ in args): return (*V4.all_x(w), w)
            return Mod.leaf(self, e).x & mask(w), 0, w
        if k == "index" and self.is_mem_ref(e):
            ia, ib, iw, _ = self.self4(e.idx); m = self.mems[e.base.name]
            if ib: return (*V4.all_x(m.w), m.w)
            a, b = self.mem_word4(m.name, ia); return a, b, m.w
        if k in ("index", "slice", "islice"): return self.select4(e)
        self.err("this kind of expression is not supported", e.line)

    def sysfn4(self, e):
        if e.fn == "$isunknown":
            a, b, w, s = self.self4(e.args[0]); return int(b != 0), 0, 1
        w, s, _ = self.info(e)
        return self.sysfn_value(e).x & mask(w), 0, w

    def select4(self, e):
        k = e.kind; base = e.base
        ba, bb, bw = self.leaf4(base)
        off = self.nets[base.name].lsb if base.kind == "id" and base.name in self.nets else 0
        if k == "index":
            ia, ib, iw, isg = self.self4(e.idx)
            if ib: return 1, 1, 1
            i = V4.to_int(ia, iw, isg) - off
            if not 0 <= i < bw: return 1, 1, 1                               # outside the vector: x
            return ba >> i & 1, bb >> i & 1, 1
        if k == "slice":
            hi, lo = self.ci(e.msb) - off, self.ci(e.lsb) - off
        else:
            sa, sb_, sw, ssg = self.self4(e.start); w = self.ci(e.width)
            if sb_: return (*V4.all_x(w), w)
            st = V4.to_int(sa, sw, ssg) - off; lo, hi = (st, st + w - 1) if e.dir == "+:" else (st - w + 1, st)
        w = hi - lo + 1; a = b = 0
        for j in range(w):                                                   # bits outside the vector read as x
            i = lo + j
            if 0 <= i < bw: a |= (ba >> i & 1) << j; b |= (bb >> i & 1) << j
            else: a |= 1 << j; b |= 1 << j
        return a, b, w
