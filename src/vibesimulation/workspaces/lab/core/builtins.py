"""The built-in functions of the Lab language: creation, size, reductions, elementwise maths, text, structs, cells, control."""
import cmath
import math
import re
import time

from . import ops
from .interp import REG
from .ops import as_mat, broadcast, mapm
from .values import Cell, Handle, LabError, Mat, Struct, Table, boolean, check_size, class_of, clean, mat_lines, show_value, size_of

INF, NAN = math.inf, math.nan


def bi(*names):
    def deco(f):
        for n in names: REG[n] = f
        return f
    return deco


# ---------- helpers
def scal(v, what="argument"):
    if isinstance(v, str) and len(v) == 1: return float(ord(v))
    if not isinstance(v, Mat) or v.n < 1: raise LabError(f"The {what} must be a numeric scalar.")
    x = v.d[0]; return x.real if isinstance(x, complex) else x


def integer(v, what="argument"):
    x = scal(v, what)
    if x != int(x): raise LabError(f"The {what} must be an integer.")
    return int(x)


def text(v, what="argument"):
    if isinstance(v, str): return v
    raise LabError(f"The {what} must be text.")


def mat(v): return as_mat(v)


def vals(v): return mat(v).d


def hcat(items):
    items = [i for i in items if not (isinstance(i, Mat) and i.r == 0 and i.c == 0 or (isinstance(i, str) and i == "" and any(not isinstance(j, str) for j in items)))] or items[:1]
    if not items: return Mat(0, 0, [])
    if any(isinstance(i, Cell) for i in items):
        out = []
        for i in items: out.extend(i.d if isinstance(i, Cell) else [i])
        return Cell(out, 1, len(out))
    if any(isinstance(i, Table) for i in items): raise LabError("Tables are combined with the table functions, not [ ].")
    if any(isinstance(i, (Struct, Handle)) for i in items):
        if len(items) == 1: return items[0]
        raise LabError("Struct arrays are not supported; use a cell array {} to hold several structs.")
    if any(isinstance(i, str) for i in items): return "".join(i if isinstance(i, str) else "".join(chr(int(x)) for x in i.d) for i in items)
    r = items[0].r
    for i in items:
        if i.r != r: raise LabError(f"Dimensions of arrays being concatenated are not consistent (rows {r} and {i.r}).")
    kind = "logical" if all(i.kind == "logical" for i in items) else "double"
    return Mat(r, sum(i.c for i in items), [x for i in items for x in i.d], kind)


def vcat(items):
    items = [i for i in items if not (isinstance(i, Mat) and i.r == 0 and i.c == 0)] or items[:1]
    if not items: return Mat(0, 0, [])
    if any(isinstance(i, Cell) for i in items):
        rows = [i if isinstance(i, Cell) else Cell([i], 1, 1) for i in items]; c = rows[0].c
        if any(r.c != c for r in rows): raise LabError("Dimensions of cell arrays being concatenated are not consistent.")
        n = sum(r.r for r in rows); out = []
        for j in range(c):
            for r in rows: out.extend(r.d[j * r.r:(j + 1) * r.r])
        return Cell(out, n, c)
    if all(isinstance(i, str) for i in items):
        if len({len(i) for i in items}) > 1: raise LabError("Vertical dimensions mismatch for text (use a cell array {} for different lengths).")
        return Cell(list(items), len(items), 1)
    items = [mat(i) for i in items]; c = items[0].c
    for i in items:
        if i.c != c: raise LabError(f"Vertical dimensions mismatch ({items[0].r}×{c} vs {i.r}×{i.c}).")
    r = sum(i.r for i in items); out = []
    for j in range(c):
        for i in items: out.extend(i.d[j * i.r:(j + 1) * i.r])
    return Mat(r, c, out, "logical" if all(i.kind == "logical" for i in items) else "double")


def _sz(r, c):
    check_size(r * c); return r, c


def dims_from(args, name="zeros"):
    args = [a for a in args if not isinstance(a, str)]
    if not args: return 1, 1
    if len(args) == 1:
        m = mat(args[0])
        if m.n == 1: n = max(0, int(m.d[0])); return _sz(n, n)
        return _sz(max(0, int(m.d[0])), max(0, int(m.d[1])))
    return _sz(max(0, integer(args[0])), max(0, integer(args[1])))


# ---------- constants
for _n, _v in (("pi", math.pi), ("e", math.e), ("Inf", INF), ("inf", INF), ("NaN", NAN), ("nan", NAN), ("eps", 2.220446049250313e-16), ("realmax", 1.7976931348623157e308), ("realmin", 2.2250738585072014e-308)):
    REG[_n] = (lambda v: lambda it, a, n: (Mat.scalar(v) if not a else Mat.full(*dims_from(a), v)))(_v)
REG["i"] = REG["j"] = lambda it, a, n: Mat.scalar(1j)
REG["true"] = lambda it, a, n: Mat(*dims_from(a), [1.0] * (dims_from(a)[0] * dims_from(a)[1]), "logical")
REG["false"] = lambda it, a, n: Mat(*dims_from(a), [0.0] * (dims_from(a)[0] * dims_from(a)[1]), "logical")


# ---------- creation
@bi("zeros")
def f_zeros(it, a, n): r, c = dims_from(a); return Mat.full(r, c, 0.0)
@bi("ones")
def f_ones(it, a, n): r, c = dims_from(a); return Mat.full(r, c, 1.0)
@bi("eye")
def f_eye(it, a, n): r, c = dims_from(a); return Mat(r, c, [1.0 if i == j else 0.0 for j in range(c) for i in range(r)])
@bi("rand")
def f_rand(it, a, n): r, c = dims_from(a); return Mat(r, c, [it.rng.random() for _ in range(r * c)])
@bi("randn")
def f_randn(it, a, n): r, c = dims_from(a); return Mat(r, c, [it.rng.gauss(0, 1) for _ in range(r * c)])
@bi("randi")
def f_randi(it, a, n):
    lim = mat(a[0]); lo, hi = (1, int(lim.d[0])) if lim.n == 1 else (int(lim.d[0]), int(lim.d[1])); r, c = dims_from(a[1:]); return Mat(r, c, [float(it.rng.randint(lo, hi)) for _ in range(r * c)])
@bi("randperm")
def f_randperm(it, a, n): k = check_size(integer(a[0])); p = list(range(1, k + 1)); it.rng.shuffle(p); return Mat.row([float(x) for x in p])
@bi("rng")
def f_rng(it, a, n):
    import random
    seed = 0 if not a or isinstance(a[0], str) else integer(a[0]); it.rng = random.Random(seed)
@bi("linspace")
def f_linspace(it, a, n):
    lo, hi = scal(a[0]), scal(a[1]); k = check_size(integer(a[2]) if len(a) > 2 else 100)
    return Mat.row([hi] if k == 1 else [lo + (hi - lo) * i / (k - 1) for i in range(k)] if k > 1 else [])
@bi("logspace")
def f_logspace(it, a, n):
    lo, hi = scal(a[0]), scal(a[1]); k = check_size(integer(a[2]) if len(a) > 2 else 50); return Mat.row([10 ** (lo + (hi - lo) * i / (k - 1)) for i in range(k)])
@bi("colon")
def f_colon(it, a, n): return it.make_range(("range", ("num", scal(a[0])), None if len(a) < 3 else ("num", scal(a[1])), ("num", scal(a[-1]))), {})
@bi("meshgrid")
def f_meshgrid(it, a, n):
    x = vals(a[0]); y = vals(a[1] if len(a) > 1 else a[0]); check_size(len(x) * len(y), "grid")
    return Mat(len(y), len(x), [x[j] for j in range(len(x)) for i in range(len(y))]), Mat(len(y), len(x), [y[i] for j in range(len(x)) for i in range(len(y))])
@bi("ndgrid")
def f_ndgrid(it, a, n):
    x = vals(a[0]); y = vals(a[1] if len(a) > 1 else a[0]); check_size(len(x) * len(y), "grid")
    return Mat(len(x), len(y), [x[i] for j in range(len(y)) for i in range(len(x))]), Mat(len(x), len(y), [y[j] for j in range(len(y)) for i in range(len(x))])
@bi("magic")
def f_magic(it, a, n):
    k = integer(a[0]); check_size(k * k, "magic square"); M = [[0] * k for _ in range(k)]
    if k % 2:
        i, j = 0, k // 2
        for v in range(1, k * k + 1):
            M[i][j] = v; ni, nj = (i - 1) % k, (j + 1) % k
            if M[ni][nj]: ni, nj = (i + 1) % k, j
            i, j = ni, nj
    elif k % 4 == 0:
        for i in range(k):
            for j in range(k):
                v = i * k + j + 1; M[i][j] = k * k + 1 - v if (i % 4 in (0, 3)) == (j % 4 in (0, 3)) else v
    else:
        h = k // 2; sub = f_magic(it, [Mat.scalar(float(h))], 1).to_rows(); add = [0, 2, 3, 1]
        for i in range(h):
            for j in range(h):
                v = sub[i][j]; M[i][j] = v; M[i + h][j + h] = v + h * h; M[i][j + h] = v + 2 * h * h; M[i + h][j] = v + 3 * h * h
        kk = (k - 2) // 4
        for i in range(h):
            cols = list(range(kk)) + list(range(k - kk + 1, k))
            if i == h // 2: cols = list(range(1, kk + 1)) + list(range(k - kk + 1, k))
            for j in cols: M[i][j], M[i + h][j] = M[i + h][j], M[i][j]
    return Mat.rows([[float(v) for v in r] for r in M])
@bi("repmat")
def f_repmat(it, a, n):
    m = a[0]; r, c = dims_from(a[1:]) if len(a) > 1 else (1, 1)
    if isinstance(m, str): check_size(len(m) * r * c, "text"); return m * c if r == 1 else Cell([m] * (r * c), r, c)
    m = mat(m); check_size(m.r * r * m.c * c); return Mat(m.r * r, m.c * c, [m.d[(i % m.r) + (j % m.c) * m.r] for j in range(m.c * c) for i in range(m.r * r)], m.kind)
@bi("diag")
def f_diag(it, a, n):
    m = mat(a[0]); k = integer(a[1]) if len(a) > 1 else 0
    if m.is_vector or m.n == 1:
        v = m.d; s = len(v) + abs(k); out = Mat.full(s, s, 0.0)
        for t, x in enumerate(v): out.put(t + max(-k, 0), t + max(k, 0), x)
        return out
    return Mat.col([m.get(i, i + k) for i in range(m.r) if 0 <= i + k < m.c])
@bi("triu")
def f_triu(it, a, n): m = mat(a[0]); k = integer(a[1]) if len(a) > 1 else 0; return Mat(m.r, m.c, [v if j - i >= k else 0.0 for j in range(m.c) for i, v in zip(range(m.r), m.d[j * m.r:(j + 1) * m.r])])
@bi("tril")
def f_tril(it, a, n): m = mat(a[0]); k = integer(a[1]) if len(a) > 1 else 0; return Mat(m.r, m.c, [v if j - i <= k else 0.0 for j in range(m.c) for i, v in zip(range(m.r), m.d[j * m.r:(j + 1) * m.r])])
@bi("reshape")
def f_reshape(it, a, n):
    m = a[0]; dims = [mat(x).d[0] if not isinstance(x, Mat) or x.n else None for x in a[1:]] if len(a) > 2 else [float(v) for v in mat(a[1]).d]
    cnt = size_of(m)[0] * size_of(m)[1]; known = 1
    for d in dims:
        if d is not None: known *= d
    dims = [int(cnt // known) if d is None else int(d) for d in dims]
    if len(dims) < 2: raise LabError("reshape needs at least two dimensions")
    r, c = dims[0], dims[1] * (math.prod(dims[2:]) if len(dims) > 2 else 1)
    if r * c != cnt: raise LabError("Number of elements must not change. Use [] as one of the size inputs to automatically calculate the appropriate size for that dimension.")
    if isinstance(m, Cell): return Cell(m.d, r, c)
    m = mat(m); return Mat(r, c, list(m.d), m.kind)
@bi("horzcat")
def f_horzcat(it, a, n): return hcat(list(a))
@bi("vertcat")
def f_vertcat(it, a, n): return vcat(list(a))
@bi("cat")
def f_cat(it, a, n): return vcat(list(a[1:])) if integer(a[0]) == 1 else hcat(list(a[1:]))
@bi("fliplr")
def f_fliplr(it, a, n): m = mat(a[0]); return Mat(m.r, m.c, [m.d[i + (m.c - 1 - j) * m.r] for j in range(m.c) for i in range(m.r)], m.kind)
@bi("flipud")
def f_flipud(it, a, n): m = mat(a[0]); return Mat(m.r, m.c, [m.d[(m.r - 1 - i) + j * m.r] for j in range(m.c) for i in range(m.r)], m.kind)
@bi("flip")
def f_flip(it, a, n): m = mat(a[0]); return f_flipud(it, a, n) if (m.c == 1 or (len(a) > 1 and integer(a[1]) == 1)) and not (len(a) > 1 and integer(a[1]) == 2) else f_fliplr(it, a, n)
@bi("circshift")
def f_circshift(it, a, n):
    m = mat(a[0]); k = integer(a[1])
    if m.is_vector:
        L = m.n; d = [m.d[(i - k) % L] for i in range(L)]; return Mat(m.r, m.c, d, m.kind)
    return Mat(m.r, m.c, [m.d[((i - k) % m.r) + j * m.r] for j in range(m.c) for i in range(m.r)], m.kind)
@bi("kron")
def f_kron(it, a, n):
    A, B = mat(a[0]), mat(a[1]); return Mat(A.r * B.r, A.c * B.c, [A.get(i // B.r, j // B.c) * B.get(i % B.r, j % B.c) for j in range(A.c * B.c) for i in range(A.r * B.r)])


# ---------- size and type
@bi("size")
def f_size(it, a, n):
    r, c = size_of(a[0])
    if len(a) > 1: return Mat.scalar(float((r, c)[integer(a[1]) - 1] if integer(a[1]) <= 2 else 1))
    if n <= 1: return Mat.row([float(r), float(c)])
    return tuple([Mat.scalar(float(r)), Mat.scalar(float(c))] + [Mat.scalar(1.0)] * (n - 2))
@bi("length")
def f_length(it, a, n): r, c = size_of(a[0]); return Mat.scalar(float(max(r, c) if r * c else 0))
@bi("numel")
def f_numel(it, a, n): r, c = size_of(a[0]); return Mat.scalar(float(r * c))
@bi("ndims")
def f_ndims(it, a, n): return Mat.scalar(2.0)
@bi("rows")
def f_rows(it, a, n): return Mat.scalar(float(size_of(a[0])[0]))
@bi("columns")
def f_columns(it, a, n): return Mat.scalar(float(size_of(a[0])[1]))
@bi("height")
def f_height(it, a, n): return Mat.scalar(float(size_of(a[0])[0]))
@bi("width")
def f_width(it, a, n): return Mat.scalar(float(size_of(a[0])[1]))
@bi("isempty")
def f_isempty(it, a, n): r, c = size_of(a[0]); return boolean(r * c == 0)
@bi("isscalar")
def f_isscalar(it, a, n): return boolean(size_of(a[0]) == (1, 1))
@bi("isvector")
def f_isvector(it, a, n): r, c = size_of(a[0]); return boolean((r == 1 or c == 1) and r * c >= 1)
@bi("isrow")
def f_isrow(it, a, n): return boolean(size_of(a[0])[0] == 1)
@bi("iscolumn")
def f_iscolumn(it, a, n): return boolean(size_of(a[0])[1] == 1)
@bi("ismatrix")
def f_ismatrix(it, a, n): return boolean(True)
@bi("issquare")
def f_issquare(it, a, n): r, c = size_of(a[0]); return boolean(r == c)
@bi("isnumeric")
def f_isnumeric(it, a, n): return boolean(isinstance(a[0], Mat) and a[0].kind != "logical")
@bi("isreal")
def f_isreal(it, a, n): return boolean(isinstance(a[0], Mat) and not a[0].is_complex)
@bi("iscomplex")
def f_iscomplex(it, a, n): return boolean(isinstance(a[0], Mat) and a[0].is_complex)
@bi("ischar")
def f_ischar(it, a, n): return boolean(isinstance(a[0], str))
@bi("isstring")
def f_isstring(it, a, n): return boolean(False)
@bi("iscell")
def f_iscell(it, a, n): return boolean(isinstance(a[0], Cell))
@bi("iscellstr")
def f_iscellstr(it, a, n): return boolean(isinstance(a[0], Cell) and all(isinstance(x, str) for x in a[0].d))
@bi("isstruct")
def f_isstruct(it, a, n): return boolean(isinstance(a[0], Struct))
@bi("istable")
def f_istable(it, a, n): return boolean(isinstance(a[0], Table))
@bi("islogical")
def f_islogical(it, a, n): return boolean(isinstance(a[0], Mat) and a[0].kind == "logical")
@bi("is_function_handle")
def f_isfh(it, a, n): return boolean(isinstance(a[0], Handle))
@bi("isfloat")
def f_isfloat(it, a, n): return boolean(isinstance(a[0], Mat))
@bi("class")
def f_class(it, a, n): return class_of(a[0])
@bi("isa")
def f_isa(it, a, n): c = class_of(a[0]); t = text(a[1]); return boolean(t == c or (t in ("numeric", "float") and c == "double"))
@bi("double")
def f_double(it, a, n): m = mat(a[0]); return Mat(m.r, m.c, list(m.d))
@bi("logical")
def f_logical(it, a, n): return mapm(a[0], lambda x: 1.0 if x != 0 else 0.0, "logical")
@bi("int32", "int64", "int16", "int8", "uint8", "uint16", "uint32", "uint64", "single")
def f_int(it, a, n): return mapm(a[0], lambda x: float(round(x.real if isinstance(x, complex) else x)) if x == x and abs(x) != INF else x)
@bi("char")
def f_char(it, a, n):
    v = a[0]
    if isinstance(v, str): return v
    if isinstance(v, Cell): return Cell(list(v.d), v.r, v.c)
    return "".join(chr(int(x)) for x in mat(v).d)
@bi("nargin")
def f_nargin(it, a, n): return Mat.scalar(float(it.frames[-1]["env"].get("__nargin__", 0)))
@bi("nargout")
def f_nargout(it, a, n): return Mat.scalar(float(it.frames[-1]["env"].get("__nargout__", 0)))
@bi("exist")
def f_exist(it, a, n):
    nm = text(a[0]); env = it.frames[-1]["env"]
    return Mat.scalar(1.0 if nm in env else 103.0 if nm in it.funcs else 5.0 if nm in REG else 0.0)
@bi("isvarname")
def f_isvarname(it, a, n): return boolean(bool(re.fullmatch(r"[A-Za-z_]\w*", a[0])) if isinstance(a[0], str) else False)


# ---------- elementwise maths
def _wrap(fr, fc):
    def go(x):
        try:
            if isinstance(x, complex): return clean(fc(x))
            return fr(x)
        except ValueError: return clean(fc(complex(x)))
        except OverflowError: return INF
        except ZeroDivisionError: return INF
    return go


def _log(x):
    if x == 0: return -INF
    return math.log(x)


def _gamma(x):
    if x == int(x) and x <= 0: return INF
    try: return math.gamma(x)
    except OverflowError: return INF


ELEMENTWISE = {
    "sin": (math.sin, cmath.sin), "cos": (math.cos, cmath.cos), "tan": (math.tan, cmath.tan), "asin": (math.asin, cmath.asin), "acos": (math.acos, cmath.acos), "atan": (math.atan, cmath.atan),
    "sinh": (math.sinh, cmath.sinh), "cosh": (math.cosh, cmath.cosh), "tanh": (math.tanh, cmath.tanh), "asinh": (math.asinh, cmath.asinh), "acosh": (math.acosh, cmath.acosh), "atanh": (math.atanh, cmath.atanh),
    "exp": (math.exp, cmath.exp), "log": (_log, cmath.log), "log2": (lambda x: -INF if x == 0 else math.log2(x), lambda z: cmath.log(z) / math.log(2)), "log10": (lambda x: -INF if x == 0 else math.log10(x), cmath.log10),
    "sqrt": (math.sqrt, cmath.sqrt), "gamma": (_gamma, lambda z: z), "erf": (math.erf, lambda z: z), "erfc": (math.erfc, lambda z: z), "expm1": (math.expm1, lambda z: cmath.exp(z) - 1), "log1p": (math.log1p, lambda z: cmath.log(1 + z)),
    "sec": (lambda x: 1 / math.cos(x), lambda z: 1 / cmath.cos(z)), "csc": (lambda x: 1 / math.sin(x), lambda z: 1 / cmath.sin(z)), "cot": (lambda x: 1 / math.tan(x), lambda z: 1 / cmath.tan(z)),
    "sind": (lambda x: math.sin(math.radians(x)) if x % 180 else 0.0, None), "cosd": (lambda x: math.cos(math.radians(x)) if (x - 90) % 180 else 0.0, None), "tand": (lambda x: math.tan(math.radians(x)), None),
    "deg2rad": (math.radians, None), "rad2deg": (math.degrees, None), "cbrt": (lambda x: math.copysign(abs(x) ** (1 / 3), x), None),
}
for _n, (_fr, _fc) in ELEMENTWISE.items():
    REG[_n] = (lambda g: lambda it, a, n: mapm(a[0], g))(_wrap(_fr, _fc or (lambda z: z)))


def _round(x):
    if x != x or abs(x) == INF: return x
    return float(math.floor(abs(x) + 0.5)) * (1 if x >= 0 else -1)


def _cx(f):
    return lambda x: complex(f(x.real), f(x.imag)) if isinstance(x, complex) else f(x)


for _n, _f in (("floor", lambda x: x if x != x or abs(x) == INF else float(math.floor(x))), ("ceil", lambda x: x if x != x or abs(x) == INF else float(math.ceil(x))), ("round", _round), ("fix", lambda x: x if x != x or abs(x) == INF else float(math.trunc(x)))):
    REG[_n] = (lambda g: lambda it, a, n: mapm(a[0], g))(_cx(_f))
REG["abs"] = lambda it, a, n: mapm(a[0], lambda x: abs(x))
REG["sign"] = lambda it, a, n: mapm(a[0], lambda x: (x / abs(x) if x != 0 else 0.0) if isinstance(x, complex) else (1.0 if x > 0 else -1.0 if x < 0 else 0.0))
REG["real"] = lambda it, a, n: mapm(a[0], lambda x: x.real if isinstance(x, complex) else x)
REG["imag"] = lambda it, a, n: mapm(a[0], lambda x: x.imag if isinstance(x, complex) else 0.0)
REG["conj"] = lambda it, a, n: mapm(a[0], lambda x: x.conjugate() if isinstance(x, complex) else x)
REG["angle"] = REG["arg"] = lambda it, a, n: mapm(a[0], lambda x: cmath.phase(x))
REG["isnan"] = lambda it, a, n: mapm(a[0], lambda x: 1.0 if x != x else 0.0, "logical")
REG["isinf"] = lambda it, a, n: mapm(a[0], lambda x: 1.0 if (x.real if isinstance(x, complex) else x) in (INF, -INF) else 0.0, "logical")
REG["isfinite"] = lambda it, a, n: mapm(a[0], lambda x: 1.0 if (x == x and abs(x) != INF) else 0.0, "logical")


def _fact(x):
    if x < 0 or x != int(x): return NAN
    return float(math.factorial(int(x))) if x < 171 else INF


REG["factorial"] = lambda it, a, n: mapm(a[0], _fact)
REG["isprime"] = lambda it, a, n: mapm(a[0], lambda x: 1.0 if x >= 2 and x == int(x) and all(x % k for k in range(2, int(math.isqrt(int(x))) + 1)) else 0.0, "logical")


def _two(f, fname):
    def go(it, a, n):
        if len(a) < 2: raise LabError(f"Not enough input arguments for {fname}.")
        return broadcast(a[0], a[1], f)
    return go


def _mod(x, y): return x if y == 0 else (math.nan if x != x or y != y or abs(x) == INF else x - math.floor(x / y) * y)
def _rem(x, y): return x if y == 0 else (math.nan if abs(x) == INF else x - math.trunc(x / y) * y)


REG["mod"] = _two(_mod, "mod"); REG["rem"] = _two(_rem, "rem")
REG["atan2"] = _two(lambda y, x: math.atan2(y, x), "atan2"); REG["hypot"] = _two(math.hypot, "hypot")
REG["power"] = _two(ops.ELEM[".^"], "power"); REG["times"] = _two(ops.ELEM[".*"], "times"); REG["plus"] = _two(ops.ELEM["+"], "plus"); REG["minus"] = _two(ops.ELEM["-"], "minus")
REG["rdivide"] = _two(ops.ELEM["./"], "rdivide")
REG["mtimes"] = lambda it, a, n: ops.binary("*", a[0], a[1]); REG["mrdivide"] = lambda it, a, n: ops.binary("/", a[0], a[1]); REG["mldivide"] = lambda it, a, n: ops.binary("\\", a[0], a[1])
REG["mpower"] = lambda it, a, n: ops.binary("^", a[0], a[1])
for _n, _o in (("eq", "=="), ("ne", "~="), ("lt", "<"), ("gt", ">"), ("le", "<="), ("ge", ">="), ("and", "&"), ("or", "|")): REG[_n] = (lambda o: lambda it, a, n: ops.binary(o, a[0], a[1]))(_o)
REG["not"] = lambda it, a, n: mapm(a[0], lambda x: 1.0 if x == 0 else 0.0, "logical")
REG["xor"] = lambda it, a, n: broadcast(a[0], a[1], lambda x, y: 1.0 if (x != 0) != (y != 0) else 0.0, "logical")
REG["uminus"] = lambda it, a, n: mapm(a[0], lambda x: -x)
REG["transpose"] = REG["ctranspose"] = lambda it, a, n: mat(a[0]).T()


@bi("gcd")
def f_gcd(it, a, n): return broadcast(a[0], a[1], lambda x, y: float(math.gcd(int(x), int(y))))
@bi("lcm")
def f_lcm(it, a, n): return broadcast(a[0], a[1], lambda x, y: float(math.lcm(int(x), int(y))))
@bi("nchoosek")
def f_nchoosek(it, a, n): return Mat.scalar(float(math.comb(integer(a[0]), integer(a[1]))))
@bi("primes")
def f_primes(it, a, n):
    k = check_size(integer(a[0]), "sieve"); s = [True] * (k + 1)
    for i in range(2, int(k ** 0.5) + 1):
        if s[i]:
            for j in range(i * i, k + 1, i): s[j] = False
    return Mat.row([float(i) for i in range(2, k + 1) if s[i]])
@bi("factor")
def f_factor(it, a, n):
    k = integer(a[0]); out = []; d = 2
    while d * d <= k:
        while k % d == 0: out.append(float(d)); k //= d
        d += 1
    if k > 1 or not out: out.append(float(k))
    return Mat.row(out)


# ---------- reductions
def dim_of(m, a, pos=1):
    if len(a) > pos and isinstance(a[pos], Mat) and a[pos].n == 1: return integer(a[pos]) - 1
    return 0 if m.r != 1 else 1


def slices(m, dim):
    """list of vectors (lists) along dim, in result order"""
    if dim == 0: return [m.d[j * m.r:(j + 1) * m.r] for j in range(m.c)]
    if dim == 1: return [[m.d[i + j * m.r] for j in range(m.c)] for i in range(m.r)]
    return [[v] for v in m.d]


def collect(m, dim, outs):
    if dim == 0: return Mat(1, m.c, outs)
    if dim == 1: return Mat(m.r, 1, outs)
    return Mat(m.r, m.c, outs)


def reduction(name, f, empty=0.0):
    def go(it, a, n):
        m = mat(a[0])
        if m.n == 0 and len(a) < 2: return Mat.scalar(empty)
        dim = dim_of(m, a); sl = slices(m, dim)
        return collect(m, dim, [f(s) for s in sl])
    REG[name] = go


def _fsum(s):
    return math.fsum(s) if not any(isinstance(x, complex) for x in s) and all(abs(x) != INF and x == x for x in s) else sum(s)


reduction("sum", _fsum, 0.0)
reduction("prod", lambda s: math.prod(s), 1.0)
reduction("mean", lambda s: _fsum(s) / len(s) if s else NAN, NAN)
reduction("any", lambda s: 1.0 if any(x != 0 for x in s) else 0.0, 0.0)
reduction("all", lambda s: 1.0 if all(x != 0 for x in s) else 0.0, 1.0)
REG["any"] = (lambda g: lambda it, a, n: Mat(*(lambda r: (r.r, r.c, r.d, "logical"))(g(it, a, n))))(REG["any"]); REG["all"] = (lambda g: lambda it, a, n: Mat(*(lambda r: (r.r, r.c, r.d, "logical"))(g(it, a, n))))(REG["all"])


def _median(s):
    s = sorted(s); k = len(s)
    if not k: return NAN
    return s[k // 2] if k % 2 else (s[k // 2 - 1] + s[k // 2]) / 2


def _var(s, ddof=1):
    k = len(s)
    if k == 1: return 0.0
    mu = sum(s) / k; return sum(abs(x - mu) ** 2 for x in s) / (k - ddof)


reduction("median", _median, NAN)
REG["var"] = lambda it, a, n: (lambda m, opt: collect(m, dim_of(m, a, 2), [_var(s, 0 if opt == 1 else 1) for s in slices(m, dim_of(m, a, 2))]))(mat(a[0]), integer(a[1]) if len(a) > 1 and mat(a[1]).n == 1 else 0)
REG["std"] = lambda it, a, n: mapm(REG["var"](it, a, n), math.sqrt)


@bi("mode")
def f_mode(it, a, n):
    m = mat(a[0]); dim = dim_of(m, a)
    def md(s):
        cnt = {}
        for x in s: cnt[x] = cnt.get(x, 0) + 1
        best = max(cnt.values()); return min(k for k, v in cnt.items() if v == best)
    return collect(m, dim, [md(s) for s in slices(m, dim)])
def cum(name, f):
    def go(it, a, n):
        m = mat(a[0]); dim = dim_of(m, a); out = Mat(m.r, m.c, [0.0] * m.n)
        for s_idx, s in enumerate(slices(m, dim)):
            acc = None
            for k, x in enumerate(s):
                acc = x if acc is None else f(acc, x)
                if dim == 0: out.put(k, s_idx, acc)
                elif dim == 1: out.put(s_idx, k, acc)
        return out
    REG[name] = go
cum("cumsum", lambda x, y: x + y); cum("cumprod", lambda x, y: x * y); cum("cummax", max); cum("cummin", min)


def _minmax(name, better):
    def go(it, a, n):
        if len(a) >= 2 and not (isinstance(a[1], Mat) and a[1].n == 0 and a[1].r == 0 and len(a) >= 3) and not (len(a) == 2 and isinstance(a[1], str)):
            return broadcast(a[0], a[1], lambda x, y: y if x != x else x if y != y else (x if better(abs(x) if isinstance(x, complex) else x, abs(y) if isinstance(y, complex) else y) or x == y else y))
        m = mat(a[0])
        if m.n == 0: return (Mat(0, 0, []), Mat(0, 0, [])) if n > 1 else Mat(0, 0, [])
        dim = dim_of(m, a, 2) if len(a) >= 3 else (0 if m.r != 1 else 1)
        vs, ix = [], []
        for s in slices(m, dim):
            best, bi_ = NAN, 0
            for k, x in enumerate(s):
                if x != x: continue
                if best != best or better(abs(x) if isinstance(x, complex) else x, abs(best) if isinstance(best, complex) else best): best, bi_ = x, k
            vs.append(best); ix.append(float(bi_ + 1))
        v = collect(m, dim, vs)
        return (v, collect(m, dim, ix)) if n > 1 else v
    REG[name] = go
_minmax("max", lambda x, y: x > y); _minmax("min", lambda x, y: x < y)


@bi("range")
def f_range(it, a, n): m = mat(a[0]); return collect(m, dim_of(m, a), [max(s) - min(s) for s in slices(m, dim_of(m, a))])
@bi("cov")
def f_cov(it, a, n):
    x = vals(a[0])
    if len(a) > 1 and isinstance(a[1], Mat) and a[1].n == len(x) and a[1].n > 1:
        y = vals(a[1]); mx, my = sum(x) / len(x), sum(y) / len(y); return Mat.scalar(sum((p - mx) * (q - my) for p, q in zip(x, y)) / (len(x) - 1))
    m = mat(a[0])
    if m.is_vector: return Mat.scalar(_var(x))
    cols = slices(m, 0); mu = [sum(c) / len(c) for c in cols]
    return Mat.rows([[sum((p - mu[i]) * (q - mu[j]) for p, q in zip(cols[i], cols[j])) / (m.r - 1) for j in range(m.c)] for i in range(m.c)])
@bi("corrcoef", "corr")
def f_corr(it, a, n):
    if len(a) > 1:
        x, y = vals(a[0]), vals(a[1]); mx, my = sum(x) / len(x), sum(y) / len(y)
        r = sum((p - mx) * (q - my) for p, q in zip(x, y)) / math.sqrt(sum((p - mx) ** 2 for p in x) * sum((q - my) ** 2 for q in y))
        return Mat.rows([[1.0, r], [r, 1.0]]) if n <= 1 and a is not None and REG.get("_corr_matrix") else Mat.rows([[1.0, r], [r, 1.0]])
    C = f_cov(it, a, n); k = C.r
    return Mat.rows([[C.get(i, j) / math.sqrt(C.get(i, i) * C.get(j, j)) for j in range(k)] for i in range(k)])


@bi("dot")
def f_dot(it, a, n):
    x, y = mat(a[0]), mat(a[1])
    if x.n != y.n: raise LabError("Vectors must be the same length.")
    return Mat.scalar(sum((p.conjugate() if isinstance(p, complex) else p) * q for p, q in zip(x.d, y.d)))
@bi("cross")
def f_cross(it, a, n):
    x, y = vals(a[0]), vals(a[1])
    if len(x) != 3 or len(y) != 3: raise LabError("cross needs two 3-element vectors.")
    r = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0]]
    return Mat.row(r) if mat(a[0]).r == 1 else Mat.col(r)
@bi("diff")
def f_diff(it, a, n):
    m = mat(a[0]); k = integer(a[1]) if len(a) > 1 else 1
    for _ in range(k):
        if m.is_vector or m.n <= 1:
            d = [m.d[i + 1] - m.d[i] for i in range(m.n - 1)]; m = Mat(1, len(d), d) if m.r == 1 else Mat(len(d), 1, d)
        else: m = Mat(m.r - 1, m.c, [m.d[i + 1 + j * m.r] - m.d[i + j * m.r] for j in range(m.c) for i in range(m.r - 1)])
    return m


# ---------- search and sort
@bi("find")
def f_find(it, a, n):
    m = mat(a[0]); idx = [k for k, v in enumerate(m.d) if v != 0]
    if len(a) > 1: idx = idx[:integer(a[1])]
    if n >= 2: 
        r = [float(k % m.r + 1) for k in idx]; c = [float(k // m.r + 1) for k in idx]; mk = (lambda v: Mat.row(v)) if m.r == 1 else (lambda v: Mat.col(v))
        return mk(r), mk(c)
    out = [float(k + 1) for k in idx]; return Mat.row(out) if (m.r == 1 and m.c != 1) else Mat.col(out) if m.n != 1 or out else Mat(0, 0, []) if not out else Mat.row(out)
@bi("sort")
def f_sort(it, a, n):
    desc = any(isinstance(x, str) and x.lower() == "descend" for x in a[1:])
    if isinstance(a[0], Cell):
        order = sorted(range(len(a[0].d)), key=lambda k: a[0].d[k], reverse=desc); out = Cell([a[0].d[k] for k in order], a[0].r, a[0].c)
        return (out, Mat(a[0].r, a[0].c, [float(k + 1) for k in order])) if n > 1 else out
    m = mat(a[0]); dim = dim_of(m, [a[0]] + [x for x in a[1:] if isinstance(x, Mat)]); sls = slices(m, dim); outs, idxs = [], []
    key = (lambda x: (x != x, -x if desc else x))
    for s in sls:
        nanless = sorted(range(len(s)), key=lambda k: ((s[k] != s[k]), (-abs(s[k]) if isinstance(s[k], complex) else -s[k]) if desc and s[k] == s[k] else (abs(s[k]) if isinstance(s[k], complex) else s[k]) if s[k] == s[k] else 0))
        if desc: nanless = [k for k in nanless if s[k] == s[k]] and sorted([k for k in range(len(s)) if s[k] != s[k]]) + [k for k in nanless if s[k] == s[k]]
        outs.append([s[k] for k in nanless]); idxs.append([float(k + 1) for k in nanless])
    def rebuild(parts):
        r = Mat(m.r, m.c, [0.0] * m.n, m.kind)
        for si, p in enumerate(parts):
            for k, v in enumerate(p):
                if dim == 0: r.put(k, si, v)
                else: r.put(si, k, v)
        return r
    return (rebuild(outs), rebuild(idxs)) if n > 1 else rebuild(outs)
@bi("unique")
def f_unique(it, a, n):
    if isinstance(a[0], Cell):
        u = sorted(set(a[0].d)); return Cell(u, len(u), 1)
    m = mat(a[0]); u = sorted(set(m.d)); out = Mat.row(u) if m.r == 1 else Mat.col(u)
    if n > 1:
        last = {v: k for k, v in enumerate(m.d)}; jj = {v: k for k, v in enumerate(u)}
        mk = Mat.row if m.r == 1 else Mat.col
        return out, mk([float(last[v] + 1) for v in u]), mk([float(jj[v] + 1) for v in m.d])
    return out
@bi("ismember")
def f_ismember(it, a, n):
    if isinstance(a[1], Cell): s = set(a[1].d); return boolean(a[0] in s) if isinstance(a[0], str) else mapm(a[0], lambda x: 0.0, "logical")
    s = set(vals(a[1])); return mapm(a[0], lambda x: 1.0 if x in s else 0.0, "logical")
for _n, _f in (("union", lambda x, y: x | y), ("intersect", lambda x, y: x & y), ("setdiff", lambda x, y: x - y)):
    REG[_n] = (lambda g: lambda it, a, n: Mat.row(sorted(g(set(vals(a[0])), set(vals(a[1]))))))(_f)
@bi("histc")
def f_histc(it, a, n):
    edges = vals(a[1]); out = [0.0] * len(edges)
    for x in vals(a[0]):
        for k in range(len(edges) - 1, -1, -1):
            if x >= edges[k] and (k < len(edges) - 1 or x == edges[k]): out[k] += 1; break
    return Mat.row(out)


# ---------- linear algebra
def square(m, name):
    if m.r != m.c: raise LabError(f"{name} needs a square matrix, but the matrix is {m.r}×{m.c}.")
    return m


def det_of(m):
    n = m.r; M = m.to_rows(); d = 1.0
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if M[p][c] == 0: return 0.0
        if p != c: M[c], M[p] = M[p], M[c]; d = -d
        d *= M[c][c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            for k in range(c, n): M[r][k] -= f * M[c][k]
    return d


@bi("det")
def f_det(it, a, n): m = square(mat(a[0]), "det"); return Mat.scalar(clean(det_of(m)) if m.n else 1.0)
@bi("inv")
def f_inv(it, a, n): return ops.inv(square(mat(a[0]), "inv"), it.warn)
@bi("pinv")
def f_pinv(it, a, n):
    A = mat(a[0]); At = A.T()
    return ops.matmul(ops.inv(ops.matmul(At, A)), At) if A.r >= A.c else ops.matmul(At, ops.inv(ops.matmul(A, At)))
@bi("trace")
def f_trace(it, a, n): m = square(mat(a[0]), "trace"); return Mat.scalar(sum(m.get(i, i) for i in range(m.r)))
@bi("rank")
def f_rank(it, a, n):
    M = mat(a[0]).to_rows(); r = 0; rows = len(M); cols = len(M[0]) if M else 0
    tol = 1e-10 * max([abs(x) for row in M for x in row] + [1.0]) * max(rows, cols)
    for c in range(cols):
        p = max(range(r, rows), key=lambda i: abs(M[i][c]), default=None)
        if p is None or abs(M[p][c]) <= tol: continue
        M[r], M[p] = M[p], M[r]
        for i in range(r + 1, rows):
            f = M[i][c] / M[r][c]
            for k in range(c, cols): M[i][k] -= f * M[r][k]
        r += 1
        if r == rows: break
    return Mat.scalar(float(r))
@bi("norm")
def f_norm(it, a, n):
    m = mat(a[0]); p = a[1] if len(a) > 1 else 2.0
    if isinstance(p, Mat): p = scal(p)
    if m.is_vector or m.n == 1:
        v = [abs(x) for x in m.d]
        if p == INF or p == "inf" or p == "Inf": return Mat.scalar(max(v))
        if p == "fro": p = 2
        if p == 1: return Mat.scalar(sum(v))
        if p == 2: return Mat.scalar(math.sqrt(sum(x * x for x in v)))
        return Mat.scalar(sum(x ** p for x in v) ** (1 / p))
    if p == "fro": return Mat.scalar(math.sqrt(sum(abs(x) ** 2 for x in m.d)))
    if p == 1: return Mat.scalar(max(sum(abs(x) for x in s) for s in slices(m, 0)))
    if p in (INF, "inf", "Inf"): return Mat.scalar(max(sum(abs(x) for x in s) for s in slices(m, 1)))
    ev = eig_sym(ops.matmul(m.T(), m))[0]; return Mat.scalar(math.sqrt(max(max(ev), 0)))
@bi("cond")
def f_cond(it, a, n):
    m = mat(a[0]); ev = eig_sym(ops.matmul(m.T(), m))[0]; lo = min(ev)
    return Mat.scalar(INF if lo <= 1e-300 else math.sqrt(max(ev) / lo))
@bi("linsolve")
def f_linsolve(it, a, n): return ops.solve(a[0], a[1], it.warn)
@bi("lu")
def f_lu(it, a, n):
    A = square(mat(a[0]), "lu"); k = A.r; M = A.to_rows(); perm = list(range(k)); L = [[0.0] * k for _ in range(k)]
    for c in range(k):
        p = max(range(c, k), key=lambda r: abs(M[r][c]))
        M[c], M[p] = M[p], M[c]; perm[c], perm[p] = perm[p], perm[c]; L[c], L[p] = L[p], L[c]
        for r in range(c + 1, k):
            f = M[r][c] / M[c][c] if M[c][c] else 0.0; L[r][c] = f
            for q in range(c, k): M[r][q] -= f * M[c][q]
    for i in range(k): L[i][i] = 1.0
    P = [[1.0 if perm[i] == j else 0.0 for j in range(k)] for i in range(k)]
    return (Mat.rows(L), Mat.rows(M), Mat.rows(P)) if n >= 3 else (Mat.rows(L), Mat.rows(M))
@bi("chol")
def f_chol(it, a, n):
    A = square(mat(a[0]), "chol"); k = A.r; R = [[0.0] * k for _ in range(k)]
    for i in range(k):
        for j in range(i, k):
            s = A.get(i, j) - sum(R[t][i] * R[t][j] for t in range(i))
            if i == j:
                if s <= 0: raise LabError("Matrix must be positive definite.")
                R[i][i] = math.sqrt(s)
            else: R[i][j] = s / R[i][i]
    return Mat.rows(R)
@bi("qr")
def f_qr(it, a, n):
    A = mat(a[0]); m, k = A.r, A.c; R = A.to_rows(); Q = [[1.0 if i == j else 0.0 for j in range(m)] for i in range(m)]
    for j in range(min(m - 1, k)):
        x = [R[i][j] for i in range(j, m)]; norm = math.sqrt(sum(v * v for v in x))
        if norm == 0: continue
        alpha = -math.copysign(norm, x[0]); v = x[:]; v[0] -= alpha; vn = sum(t * t for t in v)
        if vn == 0: continue
        for c in range(k):
            s = sum(v[i - j] * R[i][c] for i in range(j, m)) * 2 / vn
            for i in range(j, m): R[i][c] -= s * v[i - j]
        for r in range(m):
            s = sum(Q[r][i] * v[i - j] for i in range(j, m)) * 2 / vn
            for i in range(j, m): Q[r][i] -= s * v[i - j]
    for i in range(m):
        for j in range(min(i, k)): R[i][j] = 0.0
    return (Mat.rows(Q), Mat.rows(R)) if n > 1 else Mat.rows(R)


def eig_sym(A):
    """Jacobi rotations for a real symmetric matrix: (sorted eigenvalues, eigenvector columns as list of lists)."""
    n = A.r; M = [row[:] for row in A.to_rows()]; V = [[1.0 if i == j else 0.0 for j in range(n)] for i in range(n)]
    for sweep in range(100):
        off = sum(M[i][j] ** 2 for i in range(n) for j in range(n) if i != j)
        if off < 1e-30: break
        for p in range(n - 1):
            for q in range(p + 1, n):
                if abs(M[p][q]) < 1e-300: continue
                th = (M[q][q] - M[p][p]) / (2 * M[p][q]); t = math.copysign(1, th) / (abs(th) + math.sqrt(th * th + 1)); c = 1 / math.sqrt(t * t + 1); s = t * c
                for k in range(n):
                    kp, kq = M[k][p], M[k][q]; M[k][p], M[k][q] = c * kp - s * kq, s * kp + c * kq
                for k in range(n):
                    pk, qk = M[p][k], M[q][k]; M[p][k], M[q][k] = c * pk - s * qk, s * pk + c * qk
                for k in range(n):
                    vp, vq = V[k][p], V[k][q]; V[k][p], V[k][q] = c * vp - s * vq, s * vp + c * vq
    order = sorted(range(n), key=lambda i: M[i][i]); vals_ = [M[i][i] for i in order]
    vecs = [[V[r][i] for i in order] for r in range(n)]
    return vals_, vecs


def eig_general(A):
    n = A.r; H = [[complex(x) for x in row] for row in A.to_rows()]; out = []; m = n; it_count = 0
    while m > 0:
        if m == 1: out.append(H[0][0]); break
        found = False
        for it_ in range(1000):
            tol = 1e-14 * (abs(H[m - 1][m - 1]) + abs(H[m - 2][m - 2]) + 1e-300)
            if sum(abs(H[m - 1][c]) for c in range(m - 1)) < tol * 10 + 1e-300:
                out.append(H[m - 1][m - 1]); H = [row[:m - 1] for row in H[:m - 1]]; m -= 1; found = True; break
            a_, b_, c_, d_ = H[m - 2][m - 2], H[m - 2][m - 1], H[m - 1][m - 2], H[m - 1][m - 1]
            tr, dt = a_ + d_, a_ * d_ - b_ * c_; disc = cmath.sqrt(tr * tr / 4 - dt); m1, m2 = tr / 2 + disc, tr / 2 - disc
            mu = m1 if abs(m1 - d_) < abs(m2 - d_) else m2
            if it_ % 40 == 39: mu += abs(H[m - 1][m - 2]) * (1 + 0.5j)
            for i in range(m): H[i][i] -= mu
            Q, R = qr_complex(H, m)
            H = [[sum(R[i][k] * Q[k][j] for k in range(m)) for j in range(m)] for i in range(m)]
            for i in range(m): H[i][i] += mu
        if not found: raise LabError("eig did not converge.")
    return out


def qr_complex(H, m):
    """Gram-Schmidt (modified) QR of an m x m complex matrix as lists."""
    cols = [[H[i][j] for i in range(m)] for j in range(m)]; Q = []; R = [[0j] * m for _ in range(m)]
    for j in range(m):
        v = cols[j][:]
        for k, q in enumerate(Q):
            r = sum(x.conjugate() * y for x, y in zip(q, v)); R[k][j] = r; v = [y - r * x for x, y in zip(q, v)]
        nr = math.sqrt(sum(abs(y) ** 2 for y in v)); R[j][j] = nr
        if nr < 1e-300:
            v = [0j] * m; v[j] = 1.0
            for q in Q:
                r = sum(x.conjugate() * y for x, y in zip(q, v)); v = [y - r * x for x, y in zip(q, v)]
            nr2 = math.sqrt(sum(abs(y) ** 2 for y in v)) or 1.0; Q.append([y / nr2 for y in v])
        else: Q.append([y / nr for y in v])
    return [[Q[j][i] for j in range(m)] for i in range(m)], R


def eigvec_for(A, lam, prev):
    n = A.r; shift = lam + 1e-9 * (abs(lam) + 1)
    M = Mat(n, n, [complex(A.get(i, j)) - (shift if i == j else 0) for j in range(n) for i in range(n)])
    x = Mat.col([complex(1 + 0.37 * k * (len(prev) + 1)) for k in range(n)])
    for _ in range(4):
        x, _s = ops.lu_solve(M, x); nr = math.sqrt(sum(abs(v) ** 2 for v in x.d)) or 1.0; x = Mat(n, 1, [v / nr for v in x.d])
        for p in prev:
            r = sum(q.conjugate() * v for q, v in zip(p, x.d)); x = Mat(n, 1, [v - r * q for v, q in zip(x.d, p)])
    nr = math.sqrt(sum(abs(v) ** 2 for v in x.d)) or 1.0; v = [t / nr for t in x.d]
    k = max(range(n), key=lambda i: abs(v[i])); ph = v[k] / abs(v[k]); v = [t / ph for t in v]
    if abs(lam.imag) < 1e-9 * (abs(lam) + 1): v = [t.real for t in v]
    return v


@bi("eig")
def f_eig(it, a, n):
    A = square(mat(a[0]), "eig"); k = A.r
    if k == 0: return Mat(0, 0, [])
    symmetric = not A.is_complex and all(abs(A.get(i, j) - A.get(j, i)) <= 1e-12 * (abs(A.get(i, j)) + 1) for i in range(k) for j in range(i))
    if symmetric:
        ev, V = eig_sym(A)
        if n <= 1: return Mat.col(ev)
        return Mat.rows(V), Mat(k, k, [ev[i] if i == j else 0.0 for j in range(k) for i in range(k)])
    ev = eig_general(A); ev = [(v.real if abs(v.imag) < 1e-10 * (abs(v) + 1) else v) for v in ev]
    ev.sort(key=lambda v: (round((v.real if isinstance(v, complex) else v), 9), (v.imag if isinstance(v, complex) else 0)))
    if n <= 1: return Mat.col(ev)
    cols = []; used = []
    for lam in ev:
        same = [c for l2, c in zip(ev, cols) if abs(complex(l2) - complex(lam)) < 1e-8 * (abs(lam) + 1)]
        cols.append(eigvec_for(A, complex(lam), [[complex(x) for x in c] for c in same]))
    V = Mat(k, k, [x for c in cols for x in c]); D = Mat(k, k, [ev[i] if i == j else 0.0 for j in range(k) for i in range(k)])
    return V, D
@bi("svd")
def f_svd(it, a, n):
    A = mat(a[0]); ev = eig_sym(ops.matmul(A.T(), A) if A.r >= A.c else ops.matmul(A, A.T()))[0]
    s = sorted((math.sqrt(max(v, 0)) for v in ev), reverse=True)[:min(A.r, A.c)]; return Mat.col(s)
@bi("null")
def f_null(it, a, n):
    A = mat(a[0]); ev, V = eig_sym(ops.matmul(A.T(), A)); idx = [k for k, v in enumerate(ev) if abs(v) < 1e-9 * (max(ev) + 1)]
    return Mat.rows([[V[r][k] for k in idx] for r in range(A.c)]) if idx else Mat(A.c, 0, [])
@bi("expm")
def f_expm(it, a, n):
    A = square(mat(a[0]), "expm"); k = A.r; s = max(0, int(math.log2(max(1e-300, max(abs(x) for x in A.d))) + 2)) if A.n else 0
    B = Mat(k, k, [x / (2 ** s) for x in A.d]); out = ops.eye(k); term = ops.eye(k)
    for q in range(1, 20): term = Mat(k, k, [x / q for x in ops.matmul(term, B).d]); out = Mat(k, k, [x + y for x, y in zip(out.d, term.d)])
    for _ in range(s): out = ops.matmul(out, out)
    return out


# ---------- text
def to_text(v):
    if isinstance(v, str): return v
    if isinstance(v, Mat): return str(v.d[0]) if v.n == 1 else ""
    return str(v)


def fmt_g(x, prec=5):
    if isinstance(x, complex): return fmt_g(x.real, prec) + ("+" if x.imag >= 0 else "-") + fmt_g(abs(x.imag), prec) + "i"
    if x != x: return "NaN"
    if abs(x) == INF: return "Inf" if x > 0 else "-Inf"
    if x == int(x) and abs(x) < 1e15: return str(int(x))
    s = f"{x:.{prec}g}"; return s


@bi("num2str")
def f_num2str(it, a, n):
    v = a[0]
    if isinstance(v, str): return v
    m = mat(v); prec = integer(a[1]) if len(a) > 1 and isinstance(a[1], Mat) else 4
    if len(a) > 1 and isinstance(a[1], str): return sprintf(a[1], [v])
    if m.n == 1: return fmt_g(m.d[0], max(prec, 5) if len(a) < 2 else prec)
    if m.r == 1: return "  ".join(fmt_g(x, max(prec, 5) if len(a) < 2 else prec) for x in m.d)
    return Cell(["  ".join(fmt_g(x, 5) for x in row) for row in m.to_rows()], m.r, 1)
@bi("int2str")
def f_int2str(it, a, n): m = mat(a[0]); return "  ".join(str(int(_round(x))) for x in m.d)
@bi("mat2str")
def f_mat2str(it, a, n):
    m = mat(a[0]); p = integer(a[1]) if len(a) > 1 else 15; f = lambda x: ("true" if x else "false") if m.kind == "logical" else fmt_g(x, p)
    if m.n == 1: return f(m.d[0])
    return "[" + ";".join(" ".join(f(x) for x in row) for row in m.to_rows()) + "]"
@bi("str2num", "str2double")
def f_str2num(it, a, n):
    if isinstance(a[0], Cell): return Mat(a[0].r, a[0].c, [_s2d(x) for x in a[0].d])
    if not isinstance(a[0], str): return Mat.scalar(NAN)
    t = a[0].strip()
    try:
        if t.startswith("["): return it.ev(__import__("vibesimulation.workspaces.lab.core.parser", fromlist=["parse"]).parse("__v = " + t)[0][3], {})
        return Mat.scalar(float(t))
    except Exception:
        try: return Mat.scalar(complex(t.replace("i", "j")))
        except Exception: return Mat.scalar(NAN)
def _s2d(s):
    try: return float(s)
    except Exception: return NAN


def sprintf(fmt, args):
    flat = []
    for a in args:
        if isinstance(a, str): flat.append(a)
        elif isinstance(a, Mat): flat.extend(x.real if isinstance(x, complex) and x.imag == 0 else x for x in a.d)
        elif isinstance(a, Cell): flat.extend(a.d)
        else: flat.append(str(a))
    fmt = re.sub(r"\\([ntr\\\"'abf])", lambda m: {"n": "\n", "t": "\t", "r": "\r", "\\": "\\", '"': '"', "'": "'", "a": "\a", "b": "\b", "f": "\f"}[m.group(1)], fmt)
    spec = re.compile(r"%(%|[-+ 0#]*(?:\*|\d+)?(?:\.(?:\*|\d+))?[diouxXfFeEgGcs])")
    pieces = list(spec.finditer(fmt)); out = []; pos = 0
    if not pieces: return fmt.replace("%%", "%")
    first = True
    while first or pos < len(flat):
        first = False; last = 0
        for m in pieces:
            out.append(fmt[last:m.start()]); last = m.end(); s = m.group(1)
            if s == "%": out.append("%"); continue
            if pos >= len(flat):
                if flat: return "".join(out)
                out.append(""); continue
            v = flat[pos]; pos += 1; conv = s[-1]; flags = s[:-1]
            try:
                if conv in "di" or conv in "ouxX":
                    if isinstance(v, str): v = ord(v[0]) if len(v) == 1 else v
                    if isinstance(v, str): out.append(("%" + flags.replace("*", "") + "s") % v)
                    elif v == int(v) if v == v and abs(v) != INF else False: out.append(("%" + flags + ("d" if conv in "di" else conv)) % int(v))
                    else: out.append(("%" + flags.split(".")[0] + ("g" if "." not in flags else "f")) % v if v == v and abs(v) != INF else ("%" + flags.split(".")[0] + "s") % fmt_g(v))
                elif conv in "fFeEgG":
                    if isinstance(v, str): v = float(ord(v[0])) if v else 0.0
                    if v != v or abs(v) == INF: out.append(("%" + re.sub(r"\.\d+", "", flags) + "s") % ("NaN" if v != v else "Inf" if v > 0 else "-Inf"))
                    else: out.append(("%" + flags + conv) % v)
                elif conv == "c": out.append(v if isinstance(v, str) else chr(int(v)))
                elif conv == "s":
                    t = v if isinstance(v, str) else fmt_g(v, 15) if not isinstance(v, str) else v
                    out.append(("%" + flags + "s") % t)
            except (ValueError, TypeError): out.append(str(v))
        out.append(fmt[last:])
        if pos >= len(flat): break
    return "".join(out)


@bi("sprintf")
def f_sprintf(it, a, n): return sprintf(text(a[0], "format"), a[1:])
@bi("fprintf", "printf")
def f_fprintf(it, a, n):
    if a and isinstance(a[0], Mat) and a[0].n == 1 and a[0].d[0] in (1.0, 2.0) and len(a) > 1 and isinstance(a[1], str): a = a[1:]
    if not a: return None
    if not isinstance(a[0], str): it.out(" ".join(fmt_g(x) for x in vals(a[0])) + "\n"); return None
    it.out(sprintf(a[0], a[1:])); return None
@bi("disp")
def f_disp(it, a, n):
    v = a[0]
    if isinstance(v, str): it.out(v + "\n")
    elif isinstance(v, Mat):
        if v.n == 0: it.out("")
        elif v.is_scalar: it.out(show_value("", v)[3:] + "\n")
        else: it.out("\n".join(mat_lines(v)) + "\n")
    else: it.out(show_value("", v).replace(" = ", "", 1).lstrip("\n") + "\n")
@bi("display")
def f_display(it, a, n): it.out(show_value("ans", a[0]) + "\n")
@bi("fflush", "fclose", "more", "drawnow", "beep", "pause", "echo")
def f_noop(it, a, n):
    if a and isinstance(a[0], Mat) and a[0].n == 1 and it.state.get("pause_ok"): time.sleep(min(a[0].d[0], 0.2))
@bi("stdout")
def f_stdout(it, a, n): return Mat.scalar(1.0)
@bi("strcat")
def f_strcat(it, a, n):
    if any(isinstance(x, Cell) for x in a):
        c = next(x for x in a if isinstance(x, Cell)); return Cell(["".join((x if isinstance(x, str) else x.d[k]) for x in a) for k in range(len(c.d))], c.r, c.c)
    return "".join(x if isinstance(x, str) else "".join(chr(int(v)) for v in x.d) for x in a)
@bi("strsplit")
def f_strsplit(it, a, n): d = text(a[1]) if len(a) > 1 else " "; parts = text(a[0]).split(d); return Cell(parts, 1, len(parts))
@bi("strjoin")
def f_strjoin(it, a, n): d = text(a[1]) if len(a) > 1 else " "; return d.join(to_text(x) if not isinstance(x, str) else x for x in a[0].d)
@bi("upper", "toupper")
def f_upper(it, a, n): return a[0].upper() if isinstance(a[0], str) else Cell([x.upper() for x in a[0].d], a[0].r, a[0].c)
@bi("lower", "tolower")
def f_lower(it, a, n): return a[0].lower() if isinstance(a[0], str) else Cell([x.lower() for x in a[0].d], a[0].r, a[0].c)
@bi("strtrim")
def f_strtrim(it, a, n): return a[0].strip() if isinstance(a[0], str) else Cell([x.strip() for x in a[0].d], a[0].r, a[0].c)
@bi("strrep")
def f_strrep(it, a, n): return text(a[0]).replace(text(a[1]), text(a[2]))
@bi("strcmp")
def f_strcmp(it, a, n):
    x, y = a[0], a[1]
    if isinstance(x, Cell): return Mat(x.r, x.c, [1.0 if (isinstance(v, str) and v == y) else 0.0 for v in x.d], "logical")
    return boolean(isinstance(x, str) and isinstance(y, str) and x == y)
@bi("strcmpi")
def f_strcmpi(it, a, n): return boolean(isinstance(a[0], str) and isinstance(a[1], str) and a[0].lower() == a[1].lower())
@bi("strncmp")
def f_strncmp(it, a, n): k = integer(a[2]); return boolean(isinstance(a[0], str) and isinstance(a[1], str) and a[0][:k] == a[1][:k] and len(a[0]) >= k)
@bi("strfind")
def f_strfind(it, a, n):
    s, p = text(a[0]), text(a[1]); out = [float(m.start() + 1) for m in re.finditer("(?=" + re.escape(p) + ")", s)] if p else []
    return Mat.row(out) if out else Mat(1, 0, [])
@bi("contains")
def f_contains(it, a, n): return boolean(text(a[1]) in text(a[0]))
@bi("startsWith")
def f_startswith(it, a, n): return boolean(text(a[0]).startswith(text(a[1])))
@bi("endsWith")
def f_endswith(it, a, n): return boolean(text(a[0]).endswith(text(a[1])))
@bi("regexprep")
def f_regexprep(it, a, n): return re.sub(text(a[1]), re.sub(r"\$(\d)", r"\\\1", text(a[2])), text(a[0]))
@bi("regexp")
def f_regexp(it, a, n):
    s, p = text(a[0]), text(a[1]); opts = [x for x in a[2:] if isinstance(x, str)]
    if "match" in opts: ms = [m.group(0) for m in re.finditer(p, s)]; return Cell(ms, 1, len(ms))
    if "tokens" in opts: ts = [Cell(list(m.groups()), 1, len(m.groups())) for m in re.finditer(p, s)]; return Cell(ts, 1, len(ts))
    st = [float(m.start() + 1) for m in re.finditer(p, s)]; return Mat.row(st) if st else Mat(1, 0, [])
@bi("blanks")
def f_blanks(it, a, n): return " " * check_size(integer(a[0]), "text")
@bi("isspace")
def f_isspace(it, a, n): s = text(a[0]); return Mat.row([1.0 if c.isspace() else 0.0 for c in s], "logical")
@bi("isletter", "isalpha")
def f_isletter(it, a, n): s = text(a[0]); return Mat.row([1.0 if c.isalpha() else 0.0 for c in s], "logical")
@bi("isdigit")
def f_isdigit(it, a, n): s = text(a[0]); return Mat.row([1.0 if c.isdigit() else 0.0 for c in s], "logical")
@bi("dec2bin")
def f_dec2bin(it, a, n): s = bin(integer(a[0]))[2:]; return s.zfill(integer(a[1])) if len(a) > 1 else s
@bi("bin2dec")
def f_bin2dec(it, a, n): return Mat.scalar(float(int(text(a[0]), 2)))
@bi("dec2hex")
def f_dec2hex(it, a, n): s = format(integer(a[0]), "X"); return s.zfill(integer(a[1])) if len(a) > 1 else s
@bi("hex2dec")
def f_hex2dec(it, a, n): return Mat.scalar(float(int(text(a[0]), 16)))
@bi("func2str")
def f_func2str(it, a, n): h = a[0]; return h.text if h.name is None else h.name
@bi("str2func")
def f_str2func(it, a, n):
    s = text(a[0])
    if s.startswith("@"):
        from .parser import parse
        return it.ev(parse("__h = " + s)[0][3], it.frames[-1]["env"])
    return Handle(None, None, None, s, "@" + s)
@bi("feval")
def f_feval(it, a, n): return tuple(it.call(a[0], list(a[1:]), n))
@bi("eval")
def f_eval(it, a, n):
    try: it.run_text(text(a[0]), it.frames[-1]["src"])
    except LabError as e:
        if len(a) > 1: it.run_text(text(a[1]), it.frames[-1]["src"])
        else: raise LabError(e.msg)
@bi("evalc")
def f_evalc(it, a, n):
    buf = []; old = it.out_cb; it.out_cb = buf.append
    try: it.run_text(text(a[0]), it.frames[-1]["src"])
    finally: it.out_cb = old
    return "".join(buf)
@bi("input", "keyboard")
def f_input(it, a, n): raise LabError("input is not available in scripts here; set the value in a variable instead.")
@bi("tic")
def f_tic(it, a, n):
    it.state["tic"] = time.time()
    if n > 0: return Mat.scalar(it.state["tic"])
@bi("toc")
def f_toc(it, a, n):
    t = time.time() - it.state.get("tic", time.time())
    if n > 0: return Mat.scalar(t)
    it.out(f"Elapsed time is {t:.6f} seconds.\n")
@bi("clock")
def f_clock(it, a, n): t = time.localtime(); return Mat.row([float(t.tm_year), float(t.tm_mon), float(t.tm_mday), float(t.tm_hour), float(t.tm_min), float(t.tm_sec)])
@bi("now", "time", "cputime")
def f_now(it, a, n): return Mat.scalar(time.time())
@bi("datestr")
def f_datestr(it, a, n): return time.strftime("%d-%b-%Y %H:%M:%S")
@bi("version")
def f_version(it, a, n): return "VibeSimulation Lab"
@bi("computer")
def f_computer(it, a, n): return "PCWIN64" if __import__("sys").platform == "win32" else "GLNXA64"


# ---------- structs, cells, functions on them
@bi("struct")
def f_struct(it, a, n):
    s = Struct()
    for k in range(0, len(a) - 1, 2):
        v = a[k + 1]
        if isinstance(v, Cell) and len(v.d) == 1: v = v.d[0]
        s.f[text(a[k], "field name")] = v
    return s
@bi("fieldnames")
def f_fieldnames(it, a, n):
    if isinstance(a[0], Table): ks = list(a[0].names)
    elif isinstance(a[0], Struct): ks = list(a[0].f)
    else: raise LabError("fieldnames needs a struct.")
    return Cell(ks, len(ks), 1)
@bi("isfield")
def f_isfield(it, a, n):
    if not isinstance(a[0], Struct): return boolean(False)
    if isinstance(a[1], Cell): return Mat(a[1].r, a[1].c, [1.0 if k in a[0].f else 0.0 for k in a[1].d], "logical")
    return boolean(a[1] in a[0].f)
@bi("rmfield")
def f_rmfield(it, a, n): s = a[0].copy(); s.f.pop(text(a[1]), None); return s
@bi("setfield")
def f_setfield(it, a, n): s = a[0].copy(); s.f[text(a[1])] = a[2]; return s
@bi("getfield")
def f_getfield(it, a, n):
    if text(a[1]) not in a[0].f: raise LabError(f"Reference to non-existent field '{a[1]}'.")
    return a[0].f[a[1]]
@bi("struct2cell")
def f_struct2cell(it, a, n): v = list(a[0].f.values()); return Cell(v, len(v), 1)
@bi("cell")
def f_cell(it, a, n): r, c = dims_from(a); return Cell([Mat(0, 0, [])] * (r * c), r, c)
@bi("cellstr")
def f_cellstr(it, a, n): return a[0] if isinstance(a[0], Cell) else Cell([a[0]], 1, 1)
@bi("num2cell")
def f_num2cell(it, a, n): m = mat(a[0]); return Cell([Mat.scalar(x) for x in m.d], m.r, m.c)
@bi("cell2mat")
def f_cell2mat(it, a, n):
    c = a[0]
    if not isinstance(c, Cell): raise LabError("cell2mat needs a cell array.")
    return vcat([hcat([c.d[i + j * c.r] for j in range(c.c)]) for i in range(c.r)])
@bi("cellfun")
def f_cellfun(it, a, n): return _map_over(it, a, n, True)
@bi("arrayfun")
def f_arrayfun(it, a, n): return _map_over(it, a, n, False)


def _map_over(it, a, n, cells):
    f = a[0]; rest = list(a[1:]); uniform = True; err = None
    while len(rest) >= 2 and isinstance(rest[-2], str) and rest[-2] in ("UniformOutput", "ErrorHandler"):
        if rest[-2] == "UniformOutput": uniform = ops.truthy(rest[-1])
        rest = rest[:-2]
    if isinstance(f, str):
        f = {"isempty": "isempty", "length": "length", "numel": "numel", "isclass": "class"}.get(f, f)
    seqs = []
    for c in rest:
        if cells:
            if not isinstance(c, Cell): raise LabError("cellfun needs cell array inputs.")
            seqs.append(c.d)
        else:
            if isinstance(c, Cell): seqs.append([Cell([x], 1, 1) for x in c.d])
            elif isinstance(c, Struct): seqs.append([c])
            else: m = mat(c); seqs.append([Mat.scalar(x, m.kind) for x in m.d])
    cnt = len(seqs[0]); shape = (rest[0].r, rest[0].c) if isinstance(rest[0], (Cell, Mat)) else (1, cnt)
    nout = max(n, 1); outs = [[] for _ in range(nout)]
    for k in range(cnt):
        r = it.call(f, [s[k] for s in seqs], nout)
        if len(r) < nout and (nout > 1 or uniform):
            if n == 0 and not r: continue
            raise LabError("The function returned too few outputs.")
        for q in range(nout): outs[q].append(r[q] if q < len(r) else None)
    if n == 0 and not outs[0]: return None
    res = []
    for o in outs:
        if uniform:
            if any(not isinstance(v, Mat) or v.n != 1 for v in o): raise LabError("Non-scalar outputs: set 'UniformOutput' to false to collect them in a cell array.")
            res.append(Mat(shape[0], shape[1], [v.d[0] for v in o], "logical" if o and all(v.kind == "logical" for v in o) else "double"))
        else: res.append(Cell(o, shape[0], shape[1]))
    return tuple(res) if nout > 1 else res[0]


@bi("isequal")
def f_isequal(it, a, n):
    def eq(x, y):
        if isinstance(x, Mat) and isinstance(y, Mat): return (x.r, x.c) == (y.r, y.c) and all(p == q for p, q in zip(x.d, y.d))
        if isinstance(x, str) and isinstance(y, str): return x == y
        if isinstance(x, Struct) and isinstance(y, Struct): return x.f.keys() == y.f.keys() and all(eq(x.f[k], y.f[k]) for k in x.f)
        if isinstance(x, Cell) and isinstance(y, Cell): return (x.r, x.c) == (y.r, y.c) and all(eq(p, q) for p, q in zip(x.d, y.d))
        return False
    return boolean(all(eq(a[0], b) for b in a[1:]))
@bi("error")
def f_error(it, a, n):
    if a and isinstance(a[0], Struct): raise LabError(to_text(a[0].f.get("message", "error")))
    msg = text(a[0]) if a else "error"
    if len(a) > 1 or ("%" in msg and len(a) > 1): msg = sprintf(msg, a[1:])
    elif re.match(r"^[\w.]+:[\w:.]+$", msg) and len(a) == 1: pass
    raise LabError(msg)
@bi("warning")
def f_warning(it, a, n):
    if a and isinstance(a[0], str) and a[0] in ("off", "on"): return None
    msg = sprintf(text(a[0]), a[1:]) if a else ""; it.warn(msg)
@bi("assert")
def f_assert(it, a, n):
    if not ops.truthy(a[0]): raise LabError(sprintf(text(a[1]), a[2:]) if len(a) > 1 else "Assertion failed.")
@bi("lasterr")
def f_lasterr(it, a, n): return it.state.get("lasterr", "")
@bi("rethrow")
def f_rethrow(it, a, n): raise LabError(to_text(a[0].f.get("message", "error")))
@bi("MException")
def f_mexc(it, a, n): return Struct({"identifier": a[0], "message": sprintf(text(a[1]), a[2:]) if len(a) > 1 else ""})
@bi("throw")
def f_throw(it, a, n): raise LabError(to_text(a[0].f.get("message", "error")))
@bi("ifelse", "iif")
def f_ifelse(it, a, n): return a[1] if ops.truthy(a[0]) else a[2]
@bi("deal")
def f_deal(it, a, n): return tuple(a if len(a) == max(n, 1) else [a[0]] * max(n, 1))
@bi("clc")
def f_clc(it, a, n): it.out("\f")
@bi("close")
def f_close(it, a, n):
    if it.figs: it.figs.close(a[0] if a else None)
@bi("clear", "clearvars")
def f_clear(it, a, n):
    env = it.frames[-1]["env"]
    if not a or a[0] in ("all", "variables", "-all"): env.clear(); it.funcs.clear() if a and a[0] in ("all", "-all") else None
    else:
        for k in a: env.pop(text(k), None)
@bi("format")
def f_format(it, a, n):
    from .values import FORMAT
    FORMAT["long"] = bool(a) and a[0] == "long"
@bi("who", "whos")
def f_who(it, a, n):
    from .values import summary
    env = {k: v for k, v in it.frames[-1]["env"].items() if not k.startswith("__")}
    it.out("  Name        Size      Class\n" + "".join(f"  {k:<10}  {summary(v)[0]:<8}  {summary(v)[1]}\n" for k, v in env.items()))
@bi("help", "doc")
def f_help(it, a, n):
    it.out("Type a command like  x = [1 2 3; 4 5 6]  or  plot(0:0.1:10, sin(0:0.1:10)).  See the Help button for the list of functions.\n")
@bi("functions_list")
def f_fl(it, a, n): return Cell(sorted(REG), 1, len(REG))
@bi("run", "source")
def f_run(it, a, n):
    import os
    p = text(a[0])
    if not os.path.exists(p) and os.path.exists(p + ".m"): p += ".m"
    try: src = open(p, encoding="utf-8").read()
    except OSError as e: raise LabError(f"Cannot open {p}: {e.strerror}")
    it.run_text(src, os.path.basename(p))
@bi("addpath", "rmpath", "pkg", "shg", "diary")
def f_noop4(it, a, n): return None
@bi("idivide")
def f_idivide(it, a, n): return broadcast(a[0], a[1], lambda x, y: float(math.trunc(x / y)) if y else INF)
@bi("sum_sq", "sumsq")
def f_sumsq(it, a, n): m = mat(a[0]); return collect(m, dim_of(m, a), [sum(abs(x) ** 2 for x in s) for s in slices(m, dim_of(m, a))])
@bi("cummean")
def f_cummean(it, a, n): m = vals(a[0]); return Mat.row([sum(m[:k + 1]) / (k + 1) for k in range(len(m))])
@bi("nnz")
def f_nnz(it, a, n): return Mat.scalar(float(sum(1 for x in vals(a[0]) if x != 0)))
@bi("sub2ind")
def f_sub2ind(it, a, n): r = vals(a[0])[0]; return broadcast(a[1], a[2], lambda i, j: (j - 1) * r + i)
@bi("ind2sub")
def f_ind2sub(it, a, n): r = vals(a[0])[0]; k = mat(a[1]); return mapm(k, lambda v: float((int(v) - 1) % int(r) + 1)), mapm(k, lambda v: float((int(v) - 1) // int(r) + 1))
@bi("accumarray")
def f_accumarray(it, a, n):
    sub = vals(a[0]); v = vals(a[1]); k = int(max(sub)); out = [0.0] * k
    for s, x in zip(sub, v if len(v) == len(sub) else v * len(sub)): out[int(s) - 1] += x
    return Mat.col(out)
@bi("validateattributes", "inputname", "narginchk", "nargoutchk")
def f_noop5(it, a, n): return None
@bi("typecast", "cast")
def f_cast(it, a, n): return a[0]
@bi("numfields")
def f_numfields(it, a, n): return Mat.scalar(float(len(a[0].f)))
@bi("bitand")
def f_bitand(it, a, n): return broadcast(a[0], a[1], lambda x, y: float(int(x) & int(y)))
@bi("bitor")
def f_bitor(it, a, n): return broadcast(a[0], a[1], lambda x, y: float(int(x) | int(y)))
@bi("bitxor")
def f_bitxor(it, a, n): return broadcast(a[0], a[1], lambda x, y: float(int(x) ^ int(y)))
@bi("bitshift")
def f_bitshift(it, a, n): return broadcast(a[0], a[1], lambda x, y: float(int(x) << int(y) if y >= 0 else int(x) >> int(-y)))
