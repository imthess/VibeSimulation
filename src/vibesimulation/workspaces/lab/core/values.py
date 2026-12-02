"""Values of the Lab language: matrices (column-major, like MATLAB), text, structs, cells, function handles and tables, and how they are shown."""
import math


class LabError(Exception):
    def __init__(self, msg, line=None, src=None): super().__init__(msg); self.msg, self.line, self.src, self.stack = msg, line, src, []


class Mat:
    """A 2-D array. d is column-major. kind: 'double' or 'logical'. Entries are float or complex."""
    __slots__ = ("r", "c", "d", "kind", "own")
    def __init__(self, r, c, d, kind="double"): self.r, self.c, self.d, self.kind, self.own = r, c, d, kind, None
    @staticmethod
    def scalar(v, kind="double"): return Mat(1, 1, [v], kind)
    @staticmethod
    def row(vals, kind="double"): vals = list(vals); return Mat(1, len(vals), vals, kind)
    @staticmethod
    def col(vals, kind="double"): vals = list(vals); return Mat(len(vals), 1, vals, kind)
    @staticmethod
    def rows(rows, kind="double"):
        rows = [list(r) for r in rows]; r = len(rows); c = len(rows[0]) if r else 0
        return Mat(r, c, [rows[i][j] for j in range(c) for i in range(r)], kind)
    @staticmethod
    def full(r, c, v=0.0): check_size(r * c); return Mat(r, c, [v] * (r * c))
    def get(self, i, j): return self.d[i + j * self.r]
    def put(self, i, j, v): self.d[i + j * self.r] = v
    def to_rows(self): return [[self.d[i + j * self.r] for j in range(self.c)] for i in range(self.r)]
    @property
    def n(self): return self.r * self.c
    @property
    def is_scalar(self): return self.r == 1 and self.c == 1
    @property
    def is_vector(self): return (self.r == 1 or self.c == 1) and self.n >= 1
    @property
    def is_complex(self): return any(isinstance(v, complex) for v in self.d)
    def copy(self): return Mat(self.r, self.c, list(self.d), self.kind)
    def T(self): return Mat(self.c, self.r, [self.d[i + j * self.r] for i in range(self.r) for j in range(self.c)], self.kind)
    def __repr__(self): return f"Mat({self.r}x{self.c}, {self.d[:6]})"


class Struct:
    def __init__(self, fields=None): self.f = dict(fields or {}); self.own = None
    def copy(self): return Struct({k: v for k, v in self.f.items()})


class Cell:
    def __init__(self, items=None, r=None, c=None):
        self.own = None; self.d = list(items or []); self.r = len(self.d) if r is None else r; self.c = (1 if self.r == 0 else len(self.d) // self.r) if c is None else c
        if r is None: self.r, self.c = 1, len(self.d)
    def copy(self): return Cell(list(self.d), self.r, self.c)


class Table:
    """Named columns of equal length (numbers or text), like a DataFrame."""
    def __init__(self, names, cols): self.names, self.cols = list(names), dict(cols)
    @property
    def height(self): return len(next(iter(self.cols.values()))) if self.cols else 0
    def copy(self): return Table(self.names, {k: list(v) for k, v in self.cols.items()})


class Handle:
    def __init__(self, params=None, body=None, env=None, name=None, text=""): self.params, self.body, self.env, self.name, self.text = params, body, env, name, text


def num(v): return Mat.scalar(float(v) if not isinstance(v, (complex, float)) else v)
def boolean(v): return Mat.scalar(1.0 if v else 0.0, "logical")


def clean(v):
    if isinstance(v, complex) and v.imag == 0: return v.real
    return v


def class_of(v):
    if isinstance(v, Mat): return "logical" if v.kind == "logical" else "double"
    return {str: "char", Struct: "struct", Cell: "cell", Table: "table", Handle: "function_handle"}.get(type(v), "double")


def size_of(v):
    if isinstance(v, Mat): return (v.r, v.c)
    if isinstance(v, str): return (1 if v else 0, len(v))
    if isinstance(v, Cell): return (v.r, v.c)
    if isinstance(v, Table): return (v.height, len(v.names))
    return (1, 1)


# ---- showing numbers
def fmt_real(x, digits=5):
    if x != x: return "NaN"
    if x in (math.inf, -math.inf): return "Inf" if x > 0 else "-Inf"
    if x == int(x) and abs(x) < 1e10: return str(int(x))
    ax = abs(x)
    if ax >= 1e5 or ax < 1e-3: s = f"{x:.{digits - 1}e}"; return s
    d = max(0, digits - 1 - max(0, int(math.floor(math.log10(ax))))) if not FORMAT["long"] else max(0, digits - 1 - int(math.floor(math.log10(ax)))); return f"{x:.{d}f}"


def fmt_cplx(z, digits=5):
    re, im = z.real, z.imag; sign = "-" if im < 0 or (im == 0 and math.copysign(1, im) < 0) else "+"
    if re == int(re) and im == int(im) if (re == re and im == im and abs(re) != math.inf and abs(im) != math.inf) else False: return f"{int(re)} {sign} {int(abs(im))}i"
    d = 4 if digits == 5 else digits - 1
    return f"{re:.{d}f} {sign} {abs(im):.{d}f}i"


FORMAT = {"long": False}
LIMITS = {"elements": 20_000_000}          # the most elements one array may have; every creating function checks this BEFORE it allocates, so a typo like zeros(1e5) cannot freeze the computer


def check_size(n, what="array"):
    if n > LIMITS["elements"]: raise LabError(f"Out of memory: this {what} would have {int(n):,} elements; the limit is {LIMITS['elements']:,} (Settings > Mathematics > Lab).")
    return n


def scalar_text(v):
    dg = 15 if FORMAT["long"] else 5
    return fmt_cplx(v, dg) if isinstance(v, complex) else fmt_real(float(v), dg)


def mat_lines(m):
    """MATLAB-like text for a matrix, one string per line (without a title)."""
    if m.n == 0: return []
    dg = 15 if FORMAT["long"] else 5
    vals = m.d
    if m.is_complex:
        cells = [fmt_cplx(complex(v), dg) for v in vals]; w = max(map(len, cells)) + 3
        return ["".join(cells[i + j * m.r].rjust(w) for j in range(m.c)) for i in range(m.r)]
    allint = all(v == v and abs(v) != math.inf and v == int(v) for v in vals)
    if allint and max(abs(v) for v in vals) < 1e10:
        cells = [str(int(v)) for v in vals]; w = max(max(map(len, cells)) + 3, 6 if m.kind != "logical" else 4)
        if m.kind == "logical": w = 4
    else:
        fin = [abs(v) for v in vals if v == v and abs(v) != math.inf and v != 0]
        big, small = (max(fin), min(fin)) if fin else (1, 1)
        if big >= 1e5 or small < 1e-4 and big / small > 1e5 or FORMAT["long"] and False:
            cells = [("NaN" if v != v else "Inf" if v == math.inf else "-Inf" if v == -math.inf else f"{v:.{dg - 1}e}") for v in vals]; w = max(map(len, cells)) + 3
        else:
            dec = 4 if not FORMAT["long"] else 15
            cells = [("NaN" if v != v else "Inf" if v == math.inf else "-Inf" if v == -math.inf else "0" if v == 0 else f"{v:.{dec}f}") for v in vals]; w = max(map(len, cells)) + 3
    return ["".join(cells[i + j * m.r].rjust(w) for j in range(m.c)) for i in range(m.r)]


def show_value(name, v, indent=""):
    """The text MATLAB prints for `name = value` (several lines for matrices, structs)."""
    if isinstance(v, str): return f"{indent}{name} = {v}" if "\n" not in v else f"{indent}{name} =\n{v}"
    if isinstance(v, Mat):
        if v.n == 0: return f"{indent}{name} = [](%dx%d)" % (v.r, v.c)
        if v.is_scalar: return f"{indent}{name} = {scalar_text(v.d[0])}"
        return f"{indent}{name} =\n\n" + "\n".join(indent + l for l in mat_lines(v)) + "\n"
    if isinstance(v, Struct):
        out = [f"{indent}{name} = struct with fields:", ""]
        for k, x in v.f.items(): out.append(show_value(k, x, indent + "    "))
        return "\n".join(out) + "\n"
    if isinstance(v, Cell):
        out = [f"{indent}{name} = {v.r}x{v.c} cell array", ""]
        for i, x in enumerate(v.d): out.append(show_value(f"{{{i + 1}}}", x, indent + "    "))
        return "\n".join(out)
    if isinstance(v, Table):
        w = [max([len(n)] + [len(cell_text(x)) for x in v.cols[n]]) + 2 for n in v.names]
        out = [f"{indent}{name} = {v.height}x{len(v.names)} table", "", indent + "".join(n.rjust(wi) for n, wi in zip(v.names, w))]
        for i in range(min(v.height, 30)): out.append(indent + "".join(cell_text(v.cols[n][i]).rjust(wi) for n, wi in zip(v.names, w)))
        if v.height > 30: out.append(indent + f"  … {v.height - 30} more rows")
        return "\n".join(out) + "\n"
    if isinstance(v, Handle): return f"{indent}{name} = {v.text or '@' + str(v.name)}"
    return f"{indent}{name} = {v}"


def cell_text(x):
    if isinstance(x, str): return x
    if isinstance(x, (int, float, complex)): return scalar_text(x)
    return str(x)


def summary(v):
    """(size text, class, short value) for the variable list."""
    r, c = size_of(v); sz = f"{r}×{c}"; cl = class_of(v)
    if isinstance(v, Mat) and v.is_scalar: return sz, cl, scalar_text(v.d[0])
    if isinstance(v, str): return sz, cl, v[:40]
    if isinstance(v, Mat): return sz, cl, "[" + " ".join(scalar_text(x) for x in v.d[:6]) + (" …]" if v.n > 6 else "]")
    if isinstance(v, Struct): return "1×1", cl, "{" + ", ".join(v.f)[:36] + "}"
    if isinstance(v, Table): return sz, cl, ", ".join(v.names)[:40]
    if isinstance(v, Handle): return "1×1", cl, v.text or "@" + str(v.name)
    return sz, cl, ""
