"""Arithmetic on Lab values: elementwise with broadcasting, matrix product, solve, powers, comparisons."""
import math
import operator

from .values import LabError, Mat, clean


def as_mat(v, what="operand"):
    if isinstance(v, Mat): return v
    if isinstance(v, str): return Mat(1 if v else 0, len(v), [float(ord(c)) for c in v])
    raise LabError(f"{what} must be numeric, not {type(v).__name__}")


def broadcast(a, b, f, kind="double"):
    a, b = as_mat(a), as_mat(b)
    if a.r == b.r and a.c == b.c: return Mat(a.r, a.c, [f(x, y) for x, y in zip(a.d, b.d)], kind)
    if b.n == 1: y = b.d[0]; return Mat(a.r, a.c, [f(x, y) for x in a.d], kind)
    if a.n == 1: x = a.d[0]; return Mat(b.r, b.c, [f(x, y) for y in b.d], kind)
    if (a.r == b.r or a.r == 1 or b.r == 1) and (a.c == b.c or a.c == 1 or b.c == 1):
        r, c = max(a.r, b.r) if a.r and b.r else 0, max(a.c, b.c) if a.c and b.c else 0; out = []
        for j in range(c):
            ja, jb = (0 if a.c == 1 else j), (0 if b.c == 1 else j)
            for i in range(r): out.append(f(a.d[(0 if a.r == 1 else i) + ja * a.r], b.d[(0 if b.r == 1 else i) + jb * b.r]))
        return Mat(r, c, out, kind)
    raise LabError(f"Arrays have incompatible sizes for this operation ({a.r}×{a.c} and {b.r}×{b.c}).")


def mapm(a, f, kind="double"):
    a = as_mat(a); return Mat(a.r, a.c, [f(x) for x in a.d], kind)


def _div(x, y):
    if y == 0:
        if isinstance(x, complex) or isinstance(y, complex): return complex(math.nan, math.nan) if x == 0 else complex(math.inf, 0)
        return math.nan if x == 0 or x != x else math.copysign(math.inf, x) * (math.copysign(1, y))
    return x / y


def _pow(x, y):
    try:
        if isinstance(x, complex) or isinstance(y, complex): 
            if x == 0: return 0.0 if y != 0 else 1.0
            return clean(complex(x) ** y)
        if x < 0 and y != int(y): return clean(complex(x) ** y)
        if x == 0 and y < 0: return math.inf
        return float(x) ** y
    except OverflowError: return math.inf
    except ZeroDivisionError: return math.inf


def _re(v): return v.real if isinstance(v, complex) else v


def _mul(x, y):
    r = x * y
    return r if r == r or not (x != x or y != y) else math.nan


ELEM = {"+": operator.add, "-": operator.sub, ".*": _mul, "./": _div, ".^": _pow, ".\\": lambda x, y: _div(y, x)}
CMP = {"==": lambda x, y: x == y, "~=": lambda x, y: x != y, "<": lambda x, y: _re(x) < _re(y), ">": lambda x, y: _re(x) > _re(y), "<=": lambda x, y: _re(x) <= _re(y), ">=": lambda x, y: _re(x) >= _re(y)}


def matmul(a, b):
    if a.c != b.r: raise LabError(f"Incorrect dimensions for matrix multiplication ({a.r}×{a.c} times {b.r}×{b.c}). Use .* for element-wise.")
    rows = [[a.d[i + k * a.r] for k in range(a.c)] for i in range(a.r)]; out = [0.0] * (a.r * b.c)
    for j in range(b.c):
        col = b.d[j * b.r:(j + 1) * b.r]
        for i in range(a.r): out[i + j * a.r] = sum(x * y for x, y in zip(rows[i], col))
    return Mat(a.r, b.c, out)


def eye(n): return Mat(n, n, [1.0 if i == j else 0.0 for j in range(n) for i in range(n)])


def lu_solve(A, B):
    """Solve A X = B for square A by Gaussian elimination with partial pivoting; warns (via second result) if singular."""
    n = A.r; M = [[A.d[i + j * n] for j in range(n)] + [B.d[i + k * n] for k in range(B.c)] for i in range(n)]; singular = False
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(M[r][c]))
        if abs(M[p][c]) < 1e-300: singular = True; continue
        M[c], M[p] = M[p], M[c]
        for r in range(c + 1, n):
            f = M[r][c] / M[c][c]
            if f:
                for k in range(c, n + B.c): M[r][k] -= f * M[c][k]
    scale = max([abs(M[i][i]) for i in range(n)] or [0]); small = min([abs(M[i][i]) for i in range(n)] or [0])
    if small <= scale * 1e-14 * n: singular = True
    X = [[0.0] * B.c for _ in range(n)]
    for k in range(B.c):
        for i in range(n - 1, -1, -1):
            s = M[i][n + k] - sum(M[i][j] * X[j][k] for j in range(i + 1, n))
            X[i][k] = s / M[i][i] if M[i][i] != 0 else (math.nan if s == 0 else math.copysign(math.inf, s.real if isinstance(s, complex) else s))
    return Mat.rows(X), singular


def qr_lstsq(A, B):
    """Least squares by Householder QR (real) for tall A; minimum-effort for wide A through the normal equations of A'."""
    m, n = A.r, A.c
    if m < n:
        At = A.T(); Z, _ = lu_solve(matmul(A, At), B); return matmul(At, Z)
    R = [[A.d[i + j * m] for j in range(n)] for i in range(m)]; Y = [[B.d[i + k * m] for k in range(B.c)] for i in range(m)]
    for j in range(n):
        norm = math.sqrt(sum(abs(R[i][j]) ** 2 for i in range(j, m)))
        if norm == 0: continue
        alpha = -norm if R[j][j].real >= 0 else norm if isinstance(R[j][j], complex) else (-norm if R[j][j] >= 0 else norm)
        v = [R[i][j] for i in range(j, m)]; v[0] -= alpha; vn = sum(abs(x) ** 2 for x in v)
        if vn == 0: continue
        for cols, M_ in ((range(j, n), R), (range(B.c), Y)):
            for k in cols:
                s = sum(v[i - j].conjugate() * M_[i][k] for i in range(j, m)) * 2 / vn
                for i in range(j, m): M_[i][k] -= s * v[i - j]
    X = [[0.0] * B.c for _ in range(n)]
    for k in range(B.c):
        for i in range(n - 1, -1, -1):
            s = Y[i][k] - sum(R[i][j] * X[j][k] for j in range(i + 1, n))
            X[i][k] = s / R[i][i] if abs(R[i][i]) > 1e-12 else 0.0
    return Mat.rows(X)


def solve(a, b, warn=None):
    a, b = as_mat(a), as_mat(b)
    if a.n == 1: return broadcast(b, a, _div)
    if a.r != b.r: raise LabError(f"Dimensions do not match for A\\b ({a.r}×{a.c} and {b.r}×{b.c}).")
    if a.r == a.c:
        X, sing = lu_solve(a, b)
        if sing and warn: warn("Matrix is singular to working precision.")
        return X
    return qr_lstsq(a, b)


def mpower(a, b):
    a, b = as_mat(a), as_mat(b)
    if a.n == 1 and b.n == 1: return Mat.scalar(_pow(a.d[0], b.d[0]))
    if b.n == 1 and a.r == a.c and b.d[0] == int(b.d[0]):
        k = int(b.d[0])
        if k < 0: a = inv(a); k = -k
        out, base = eye(a.r), a
        while k:
            if k & 1: out = matmul(out, base)
            base = matmul(base, base); k >>= 1
        return out
    raise LabError("Matrix power is only defined for a square matrix and an integer exponent.")


def inv(a, warn=None):
    if a.r != a.c: raise LabError("Matrix must be square.")
    X, sing = lu_solve(a, eye(a.r))
    if sing:
        if warn: warn("Matrix is singular to working precision.")
        return Mat(a.r, a.c, [math.inf] * a.n)
    return X


def binary(op, a, b, warn=None):
    if op in ELEM: return broadcast(a, b, ELEM[op])
    if op in CMP: return broadcast(a, b, lambda x, y, f=CMP[op]: 1.0 if f(x, y) else 0.0, "logical")
    if op == "&": return broadcast(a, b, lambda x, y: 1.0 if (x != 0 and y != 0) else 0.0, "logical")
    if op == "|": return broadcast(a, b, lambda x, y: 1.0 if (x != 0 or y != 0) else 0.0, "logical")
    a2, b2 = as_mat(a), as_mat(b)
    if op == "*":
        if a2.n == 1 or b2.n == 1: return broadcast(a2, b2, ELEM[".*"])
        return matmul(a2, b2)
    if op == "/":
        if b2.n == 1: return broadcast(a2, b2, _div)
        return solve(b2.T(), a2.T(), warn).T()
    if op == "\\": return solve(a2, b2, warn)
    if op == "^": return mpower(a2, b2)
    raise LabError(f"unknown operator {op}")


def truthy(v):
    if isinstance(v, str): return len(v) > 0 and all(ord(c) for c in v)
    if not isinstance(v, Mat): raise LabError("a condition must be numeric or logical")
    return v.n > 0 and all(x != 0 for x in v.d)
