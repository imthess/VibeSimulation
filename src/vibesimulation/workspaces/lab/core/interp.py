"""The Lab interpreter: runs parsed statements. Supports scripts, functions, anonymous functions, structs, cells, try/catch, a step debugger and a stop flag."""
import math
import random
import threading

from . import indexing as IX
from . import ops
from .parser import parse
from .values import Cell, Handle, LabError, Mat, Struct, Table, boolean, show_value

REG = {}            # builtin name -> fn(interp, args, nargout)
MAX_DEPTH = 120


class BreakSig(Exception): pass
class ContinueSig(Exception): pass
class ReturnSig(Exception): pass
class StopRun(Exception): pass


class Interp:
    def __init__(self, out=None):
        self.globals = {}; self.funcs = {}; self.out_cb = out or (lambda s: None)
        self.frames = [{"name": "base workspace", "line": 0, "env": self.globals, "src": "command"}]
        self.end_stack = []; self.stop = False; self.rng = random.Random(1); self.lock = threading.RLock()
        self.breakpoints = set(); self.debugging = False; self.debug_hook = None; self.step_mode = None; self.step_depth = 0
        self.figs = None; self.state = {}; self.nargin_stack = []; self.py = None; self.warnings = []; self.global_names = {}; self.global_vals = {}
        from . import builtins, numerics, dataio  # noqa: F401  (registers the functions)
        from vibesimulation.workspaces.pybridge import labfuncs  # noqa: F401
        from .figure import FigureSet
        self.figs = FigureSet()

    # ---- output
    def out(self, text): self.out_cb(text)
    def warn(self, msg): self.out_cb(f"Warning: {msg}\n")

    # ---- running
    def run_text(self, src, label="command", show=True):
        """Parse and run text in the base workspace. Raises LabError (with .line, .src, .stack)."""
        with self.lock:
            self.stop = False
            try: tree = parse(src)
            except LabError as e: e.src = e.src or label; raise
            for st in tree:
                if st[0] == "function": self.define(st, label)
            fr = self.frames[-1]; saved = fr["src"]; fr["src"] = label
            try: self.exec_block([s for s in tree if s[0] != "function"], fr["env"], show)
            except (ReturnSig, BreakSig, ContinueSig): pass
            finally: fr["src"] = saved

    def run_nested(self, src, label="python"):
        """Run text in the base workspace on behalf of another thread (the Python engine) while a Lab call is waiting: takes no lock, keeps the stop flag."""
        tree = parse(src)
        for st in tree:
            if st[0] == "function": self.define(st, label)
        saved_dbg = self.debugging; self.debugging = False
        try: self.exec_block([s for s in tree if s[0] != "function"], self.globals, True)
        except (ReturnSig, BreakSig, ContinueSig): pass
        finally: self.debugging = saved_dbg

    def define(self, node, src): self.funcs[node[2]] = (node, src)

    def exec_block(self, stmts, env, show=True):
        for st in stmts: self.exec(st, env, show)

    # ---- statements
    def tick(self, st):
        if self.stop: raise StopRun()
        fr = self.frames[-1]; fr["line"] = st[1]
        if self.debugging and self.debug_hook:
            d = len(self.frames)
            hit = (fr["src"], st[1]) in self.breakpoints
            m = self.step_mode
            if hit or m == "in" or (m == "over" and d <= self.step_depth) or (m == "out" and d < self.step_depth):
                self.debug_hook(self)

    def exec(self, st, env, show=True):
        k = st[0]
        try:
            self.tick(st) if k != "function" else None
            if k == "expr": self.s_expr(st, env, show)
            elif k == "assign": self.s_assign(st, env, show)
            elif k == "massign": self.s_massign(st, env, show)
            elif k == "if":
                for cond, body in st[2]:
                    if ops.truthy(self.ev(cond, env)): self.exec_block(body, env, show); break
                else: self.exec_block(st[3], env, show)
            elif k == "for": self.s_for(st, env, show)
            elif k == "while":
                while ops.truthy(self.ev(st[2], env)):
                    try: self.exec_block(st[3], env, show)
                    except BreakSig: break
                    except ContinueSig: continue
                    self.tick(st)
            elif k == "switch": self.s_switch(st, env, show)
            elif k == "try": self.s_try(st, env, show)
            elif k == "function": self.define(st, self.frames[-1]["src"])
            elif k == "return": raise ReturnSig()
            elif k == "break": raise BreakSig()
            elif k == "continue": raise ContinueSig()
            elif k == "global":
                for n in st[2]:
                    self.global_names.setdefault(id(env), set()).add(n)
                    if n not in self.global_vals: self.global_vals[n] = Mat(0, 0, [])
                    env[n] = self.global_vals[n]
        except LabError as e:
            if e.line is None: e.line, e.src = st[1], self.frames[-1]["src"]; e.stack = [(f["name"], f["line"]) for f in self.frames]
            raise

    def s_expr(self, st, env, show):
        node = st[2]
        vals = self.ev_multi(node, env, 0)
        if not vals: return
        v = vals[0]
        is_var = node[0] == "id" and node[1] in env
        if not is_var: env["ans"] = v
        if show and st[3]: self.out(show_value(node[1] if is_var else "ans", v) + "\n")

    def s_assign(self, st, env, show):
        v = self.ev(st[3], env)
        if getattr(v, "own", None) is not None: v.own = None
        self.assign_into(st[2], env, v)
        if show and st[4]:
            t = st[2]
            while t[0] != "id": t = t[1]
            self.out(show_value(t[1], env[t[1]]) + "\n")

    def s_massign(self, st, env, show):
        names = st[2]; vals = self.ev_multi(st[3], env, len(names))
        if len(vals) < len([n for n in names if n is not None]) and len(vals) < len(names):
            raise LabError("Too many output arguments requested." if vals else "Value on the right side produced no output.")
        for n, v in zip(names, vals):
            if n is None: continue
            if getattr(v, "own", None) is not None: v.own = None
            self.assign_into(n, env, v)
            if show and st[4]:
                t = n
                while t[0] != "id": t = t[1]
                self.out(show_value(t[1], env[t[1]]) + "\n")

    def s_for(self, st, env, show):
        rng = self.ev(st[3], env); var = st[2]
        if isinstance(rng, str): rng = ops.as_mat(rng)
        if isinstance(rng, Mat): items = (Mat.scalar(rng.d[k], rng.kind) if rng.r == 1 else Mat(rng.r, 1, rng.d[k * rng.r:(k + 1) * rng.r], rng.kind) for k in range(rng.c if rng.r else 0))
        elif isinstance(rng, Cell): items = (Cell(rng.d[k * rng.r:(k + 1) * rng.r], rng.r, 1) for k in range(rng.c))
        else: items = iter([rng])
        for it in items:
            env[var] = it
            try: self.exec_block(st[4], env, show)
            except BreakSig: break
            except ContinueSig: pass
            self.tick(st)

    def s_switch(self, st, env, show):
        subj = self.ev(st[2], env)
        def match(c):
            if isinstance(c, Cell): return any(match(x) for x in c.d)
            if isinstance(subj, str) or isinstance(c, str): return isinstance(subj, str) and isinstance(c, str) and subj == c
            return isinstance(subj, Mat) and isinstance(c, Mat) and subj.n >= 1 and c.n >= 1 and subj.d[0] == c.d[0]
        for val, body in st[3]:
            if match(self.ev(val, env)): self.exec_block(body, env, show); return
        self.exec_block(st[4], env, show)

    def s_try(self, st, env, show):
        depth = len(self.frames); ends = len(self.end_stack)
        try: self.exec_block(st[2], env, show)
        except LabError as e:
            del self.frames[depth:]; del self.end_stack[ends:]
            if st[3]: env[st[3]] = Struct({"message": e.msg, "identifier": "Lab:error", "line": Mat.scalar(float(e.line or 0))})
            self.state["lasterr"] = e.msg
            self.exec_block(st[4], env, show)

    # ---- assignment into variables, fields and elements
    def lv_get(self, node, env):
        k = node[0]
        if k == "id": return env.get(node[1])
        if k == "field":
            cur = self.lv_get(node[1], env)
            return cur.f.get(node[2]) if isinstance(cur, Struct) else None
        if k in ("index", "cellidx"):
            cur = self.lv_get(node[1], env)
            if cur is None: return None
            try:
                if k == "index": return self.index_value(cur, node[2], env)
                r = self.cell_get(cur, self.index_args(cur, node[2], env)); return r[0] if len(r) == 1 else None
            except LabError: return None
        return None

    def assign_into(self, node, env, value):
        k = node[0]
        if k == "id":
            env[node[1]] = value
            if node[1] in self.global_names.get(id(env), ()): self.global_vals[node[1]] = value
            return
        if k in ("field", "dynfield"):
            name = node[2] if k == "field" else self.text_of(self.ev(node[2], env))
            cur = self.lv_get(node[1], env)
            if cur is None or (isinstance(cur, Mat) and cur.n == 0): cur = Struct()
            if isinstance(cur, Table):
                new = cur.copy(); new.cols[name] = self.column_of(value)
                if name not in new.names: new.names.append(name)
            elif isinstance(cur, Struct):
                new = cur if cur.own is env else cur.copy()
                if new is not cur:
                    for v in new.f.values():
                        if hasattr(v, "own"): v.own = None
                new.own = env; new.f[name] = value
            else: raise LabError("Cannot use a dot to add a field to a value that is not a struct.")
            self.assign_into(node[1], env, new); return
        if k == "index":
            cur = self.lv_get(node[1], env)
            if cur is None: cur = Cell() if isinstance(value, Cell) else Mat(0, 0, [])
            ixs = self.index_args(cur, node[2], env)
            if isinstance(cur, Cell): new = IX.set_cell(cur, ixs, value, env, True)
            elif isinstance(cur, str): new = IX.set_mat(ops.as_mat(cur), ixs, value, env); new = "".join(chr(int(v)) for v in new.d)
            elif isinstance(cur, Mat): new = IX.set_mat(cur, ixs, value, env)
            else: raise LabError("Indexed assignment is not supported for this kind of value.")
            self.assign_into(node[1], env, new); return
        if k == "cellidx":
            cur = self.lv_get(node[1], env)
            if cur is None or (isinstance(cur, Mat) and cur.n == 0): cur = Cell()
            if not isinstance(cur, Cell): raise LabError("Matrix index is out of range or the variable is not a cell array.")
            ixs = self.index_args(cur, node[2], env); new = IX.set_cell(cur, ixs, value, env, False)
            self.assign_into(node[1], env, new); return
        raise LabError("cannot assign to that expression")

    def column_of(self, v):
        if isinstance(v, Mat): return list(v.d)
        if isinstance(v, Cell): return list(v.d)
        if isinstance(v, str): return [v]
        return [v]

    @staticmethod
    def text_of(v):
        if isinstance(v, str): return v
        raise LabError("A dynamic field name must be text.")

    # ---- expressions
    def ev(self, node, env):
        vals = self.ev_multi(node, env, 1)
        if not vals: raise LabError("This expression produced no value (a function with no output cannot be used in an expression).")
        return vals[0]

    def ev_multi(self, node, env, nargout=1):
        k = node[0]
        if k == "num": return [Mat.scalar(node[1])]
        if k == "str": return [node[1]]
        if k == "id":
            n = node[1]
            if n in env: v = env[n]; (setattr(v, "own", None) if hasattr(v, "own") else None); return [v]
            return self.call_named(n, [], nargout)
        if k == "paren": return [self.ev(node[1], env)]
        if k == "bin": return [self.binop(node[1], self.ev(node[2], env), self.ev(node[3], env))]
        if k == "neg":
            v = self.ev(node[1], env); return [ops.mapm(v, lambda x: -x)]
        if k == "not": return [ops.mapm(self.ev(node[1], env), lambda x: 1.0 if x == 0 else 0.0, "logical")]
        if k == "oror":
            a = self.ev(node[1], env)
            if self.scalar_truth(a): return [boolean(True)]
            return [boolean(self.scalar_truth(self.ev(node[2], env)))]
        if k == "andand":
            a = self.ev(node[1], env)
            if not self.scalar_truth(a): return [boolean(False)]
            return [boolean(self.scalar_truth(self.ev(node[2], env)))]
        if k == "transpose":
            v = self.ev(node[1], env)
            if isinstance(v, Cell): return [Cell(IX.get_cell(v, [Mat.row([1.0 + i for i in range(len(v.d))])]).d, v.c, v.r)]
            m = ops.as_mat(v); t = m.T()
            if node[2] and t.is_complex: t = Mat(t.r, t.c, [x.conjugate() if isinstance(x, complex) else x for x in t.d], t.kind)
            return [t]
        if k == "range": return [self.make_range(node, env)]
        if k == "matrix": return [self.build_matrix(node[1], env)]
        if k == "cell": return [self.build_cell(node[1], env)]
        if k == "index": return self.ev_index(node, env, nargout)
        if k == "cellidx":
            base = self.ev(node[1], env); return self.cell_get(base, self.index_args(base, node[2], env))
        if k in ("field", "dynfield"):
            base = self.ev(node[1], env); name = node[2] if k == "field" else self.text_of(self.ev(node[2], env))
            if isinstance(base, Struct):
                if name not in base.f: raise LabError(f"Reference to non-existent field '{name}'.")
                return [base.f[name]]
            if isinstance(base, Table):
                if name not in base.cols: raise LabError(f"Unrecognized table variable '{name}'.")
                col = base.cols[name]
                return [Mat.col([float(x) for x in col]) if all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in col) else Cell(col, len(col), 1)]
            if base is not None and k == "field" and node[1][0] == "id" and node[1][1] in ("py", "lab"): return self.call_named(node[1][1] + "." + name, [], nargout)
            raise LabError(f"Dot indexing is only for structs and tables, not {type(base).__name__}.")
        if k == "colon": return [IX.COLON]
        if k == "end":
            if not self.end_stack: raise LabError("'end' can only be used inside an index.")
            v, pos, n = self.end_stack[-1]; r, c = self.dims(v)
            return [Mat.scalar(float(r * c if n == 1 else (r if pos == 0 else c if pos == 1 else 1)))]
        if k == "anon":
            env2 = {n: v for n, v in env.items()}
            for v in env2.values():
                if hasattr(v, "own"): v.own = None
            return [Handle(node[1], node[2], env2, None, "@(" + ", ".join(node[1]) + ") " + node[3])]
        if k == "fhandle": return [Handle(None, None, None, node[1], "@" + node[1])]
        raise LabError(f"cannot evaluate {k}")

    @staticmethod
    def dims(v):
        from .values import size_of
        return size_of(v)

    def scalar_truth(self, v):
        if isinstance(v, Mat) and v.n != 1 and v.n > 0:
            raise LabError("Operands to the || and && operators must be convertible to logical scalar values.")
        return ops.truthy(v)

    def binop(self, op, a, b):
        if isinstance(a, (Struct, Cell, Handle, Table)) or isinstance(b, (Struct, Cell, Handle, Table)):
            if op in ("==", "~=") and isinstance(a, str) and isinstance(b, str): pass
            else: raise LabError(f"Operator '{op}' is not supported for operands of type {type(a if not isinstance(a, (Mat, str)) else b).__name__.lower()}.")
        return ops.binary(op, a, b, self.warn)

    def make_range(self, node, env):
        a = self.ev(node[1], env); st = self.ev(node[2], env) if node[2] is not None else None; b = self.ev(node[3], env)
        for v in (a, st, b):
            if v is not None and (not isinstance(v, Mat) or v.n < 1): 
                if isinstance(v, Mat) and v.n == 0: return Mat(1, 0, [])
                raise LabError("Colon operands must be real scalars.")
        a0, b0 = ops.as_mat(a).d[0], ops.as_mat(b).d[0]; s0 = ops.as_mat(st).d[0] if st is not None else 1.0
        a0, b0, s0 = (x.real if isinstance(x, complex) else x for x in (a0, b0, s0))
        if s0 == 0 or (s0 > 0 and a0 > b0) or (s0 < 0 and a0 < b0): return Mat(1, 0, [])
        n = int(math.floor((b0 - a0) / s0 * (1 + 1e-14) + 1e-10)) + 1
        if n > 5_000_000: raise LabError("Range is too large.")
        return Mat(1, n, [a0 + k * s0 for k in range(n)])

    def build_matrix(self, rows, env):
        from .builtins import hcat, vcat
        rvals = []
        for row in rows:
            items = []
            for e in row: items.extend(self.ev_multi_cs(e, env))
            rvals.append(hcat(items))
        return vcat(rvals) if len(rvals) != 1 else rvals[0] if rvals else Mat(0, 0, [])

    def build_cell(self, rows, env):
        rs = []
        for row in rows:
            items = []
            for e in row:
                for v in self.ev_multi_cs(e, env): items.append(v)
            rs.append(items)
        if not rs: return Cell([], 0, 0)
        c = len(rs[0])
        if any(len(r) != c for r in rs): raise LabError("Dimensions of cell rows must agree.")
        return Cell([rs[i][j] for j in range(c) for i in range(len(rs))], len(rs), c)

    def ev_multi_cs(self, e, env):
        """a value, or every value of a comma-separated list like c{:}"""
        if e[0] == "cellidx" or (e[0] == "field" and False): return self.ev_multi(e, env, 1)
        return [self.ev(e, env)]

    def eval_args(self, args, env):
        out = []
        for a in args:
            if a[0] == "colon": out.append(IX.COLON)
            elif a[0] == "cellidx": out.extend(self.ev_multi(a, env, 1))
            else: out.append(self.ev(a, env))
        return out

    def index_args(self, base, args, env):
        vals = []
        for pos, a in enumerate(args):
            self.end_stack.append((base, pos, len(args)))
            try:
                if a[0] == "colon": vals.append(IX.COLON)
                else: vals.append(self.ev(a, env))
            finally: self.end_stack.pop()
        return vals

    def ev_index(self, node, env, nargout):
        base, args = node[1], node[2]
        if base[0] == "id" and base[1] not in env:
            return self.call_named(base[1], self.eval_args(args, env), nargout)
        if base[0] == "field" and base[1][0] == "id" and base[1][1] in ("py", "lab") and base[1][1] not in env:
            return self.call_named(base[1][1] + "." + base[2], self.eval_args(args, env), nargout)
        if base[0] == "id": v = env[base[1]]
        else: v = self.ev(base, env)
        if isinstance(v, Handle): return self.call_handle(v, self.eval_args(args, env), nargout)
        return [self.index_value(v, args, env)]

    def index_value(self, v, args, env):
        if isinstance(v, Handle): return self.call_handle(v, self.eval_args(args, env), 1)[0]
        ixs = self.index_args(v, args, env)
        if isinstance(v, Mat): return IX.get_mat(v, ixs)
        if isinstance(v, str):
            m = IX.get_mat(ops.as_mat(v), ixs); return "".join(chr(int(x)) for x in m.d)
        if isinstance(v, Cell): return IX.get_cell(v, ixs)
        if isinstance(v, Struct) and not ixs: return v
        if isinstance(v, Struct) and all(isinstance(i, Mat) and i.n == 1 and i.d[0] == 1 for i in ixs): return v
        if isinstance(v, Table):
            rows = IX.positions(ixs[0], v.height); cols = v.names if len(ixs) < 2 else [v.names[p] for p in IX.positions(ixs[1], len(v.names))] if not isinstance(ixs[1], str) or ixs[1] == ":" else [ixs[1]]
            return Table(cols, {c: [v.cols[c][r] for r in rows] for c in cols})
        raise LabError("This value cannot be indexed with ().")

    def cell_get(self, base, ixs):
        if not isinstance(base, Cell): raise LabError("Curly-brace indexing is only for cell arrays.")
        sub = IX.get_cell(base, ixs); return list(sub.d)

    # ---- calling
    def call_named(self, name, args, nargout=1):
        if name in self.funcs: return self.call_user(name, args, nargout)
        if name in REG:
            try: return self.pack(REG[name](self, args, nargout))
            except IndexError: raise LabError(f"Not enough input arguments for '{name}'.")
            except MemoryError: raise LabError(f"Out of memory while running '{name}'. Use smaller arrays.")
            except (TypeError, AttributeError, ValueError, KeyError, ZeroDivisionError, OverflowError) as e: raise LabError(f"Invalid input to '{name}': {e}")
        if "." in name and name.split(".")[0] in ("py", "lab"): return self.pack(REG[name](self, args, nargout)) if name in REG else self._undefined(name)
        return self._undefined(name)

    def _undefined(self, name):
        import difflib
        near = difflib.get_close_matches(name, list(REG) + list(self.funcs) + list(self.frames[-1]["env"]), 1, 0.75)
        raise LabError(f"Unrecognized function or variable '{name}'." + (f" Did you mean '{near[0]}'?" if near else ""))

    @staticmethod
    def pack(r):
        if r is None: return []
        if isinstance(r, tuple): return list(r)
        return [r]

    def call(self, f, args, nargout=1):
        """Call a function given as a name (text) or handle; returns a list of outputs."""
        if isinstance(f, Handle): return self.call_handle(f, args, nargout)
        if isinstance(f, str): return self.call_named(f, args, nargout)
        raise LabError("Not a function.")

    def call1(self, f, *args):
        r = self.call(f, list(args), 1)
        if not r: raise LabError("The function returned no value.")
        return r[0]

    def call_handle(self, h, args, nargout):
        if h.name is not None: return self.call_named(h.name, args, nargout)
        env = dict(h.env)
        if len(args) > len(h.params) and not (h.params and h.params[-1] == "varargin"): raise LabError("Too many input arguments.")
        for p, a in zip(h.params, args):
            if p != "~": env[p] = a
        if h.params and h.params[-1] == "varargin": env["varargin"] = Cell(list(args[len(h.params) - 1:]))
        if len(self.frames) > MAX_DEPTH: raise LabError("Maximum recursion limit reached.")
        self.frames.append({"name": "anonymous", "line": self.frames[-1]["line"], "env": env, "src": self.frames[-1]["src"]})
        try: return self.ev_multi(h.body, env, nargout)
        finally: self.frames.pop()

    def call_user(self, name, args, nargout):
        node, src = self.funcs[name]; _, line, _, params, outs, body = node
        if len(self.frames) > MAX_DEPTH: raise LabError(f"Maximum recursion limit of {MAX_DEPTH} reached.")
        has_va = bool(params) and params[-1] == "varargin"
        if len(args) > len(params) and not has_va: raise LabError(f"Too many input arguments for '{name}'.")
        env = {}
        for p, a in zip(params[:-1] if has_va else params, args):
            if p != "~":
                if hasattr(a, "own"): a.own = None
                env[p] = a
        if has_va: env["varargin"] = Cell(list(args[len(params) - 1:]))
        env["__nargin__"] = len(args); env["__nargout__"] = nargout
        self.frames.append({"name": name, "line": line, "env": env, "src": src})
        try:
            try: self.exec_block(body, env, True)
            except ReturnSig: pass
            res = []
            for k, o in enumerate(outs):
                if o == "varargout":
                    va = env.get("varargout")
                    if isinstance(va, Cell): res.extend(va.d)
                    continue
                if k >= max(nargout, 1): break
                if o not in env:
                    if k == 0 and nargout == 0: break
                    raise LabError(f"Output argument '{o}' (and maybe others) not assigned during call to '{name}'.")
                v = env[o]
                if hasattr(v, "own"): v.own = None
                res.append(v)
            return res
        except LabError as e:
            if not e.stack: e.stack = [(f["name"], f["line"]) for f in self.frames]
            raise
        finally: self.frames.pop()

    # ---- variables (for the UI)
    def variables(self, frame=-1): return self.frames[frame]["env"]
