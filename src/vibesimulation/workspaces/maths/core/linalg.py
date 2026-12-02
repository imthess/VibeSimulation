"""Exact (fraction) linear algebra for the small systems and matrices the pictures use: elimination with steps, determinant, eigenvalues of 2x2."""
import math
import re
from fractions import Fraction


def parse_matrix(text):
    """'1 2; 3 4' or lines of numbers (commas or spaces) -> list of rows of Fractions."""
    rows = [r for r in re.split(r"[;\n]", text) if r.strip()]
    if not rows: raise ValueError("the matrix is empty")
    out = []
    for r in rows:
        try: out.append([Fraction(t).limit_denominator(10 ** 6) for t in re.split(r"[,\s]+", r.strip()) if t])
        except (ValueError, ZeroDivisionError): raise ValueError(f"“{r.strip()}” has something that is not a number")
    if len({len(r) for r in out}) != 1: raise ValueError("every row needs the same number of entries")
    return out


def fmt(q):
    q = Fraction(q)
    return str(q.numerator) if q.denominator == 1 else f"{q.numerator}/{q.denominator}"


def show(M): return "\n".join("   [ " + "  ".join(f"{fmt(v):>6}" for v in r) + " ]" for r in M)


def eliminate(aug):
    """Gauss-Jordan on an augmented matrix. Returns (reduced matrix, pivot columns, steps text lines)."""
    M = [r[:] for r in aug]; rows, cols = len(M), len(M[0]); steps, r = [], 0; piv = []
    for c in range(cols - 1):
        p = next((i for i in range(r, rows) if M[i][c] != 0), None)
        if p is None: continue
        if p != r: M[r], M[p] = M[p], M[r]; steps.append(f"swap row {r + 1} and row {p + 1}")
        if M[r][c] != 1: k = M[r][c]; M[r] = [v / k for v in M[r]]; steps.append(f"divide row {r + 1} by {fmt(k)}")
        for i in range(rows):
            if i != r and M[i][c] != 0:
                k = M[i][c]; M[i] = [a - k * b for a, b in zip(M[i], M[r])]; steps.append(f"row {i + 1} = row {i + 1} − ({fmt(k)}) × row {r + 1}")
        piv.append(c); r += 1
        if r == rows: break
    return M, piv, steps


def solve(aug):
    """-> ('unique', [values]) | ('none', None) | ('infinite', free_count), plus the reduced matrix and the steps."""
    M, piv, steps = eliminate(aug); n = len(aug[0]) - 1
    for row in M:
        if all(v == 0 for v in row[:-1]) and row[-1] != 0: return ("none", None), M, steps
    if len(piv) == n: return ("unique", [M[i][-1] for i in range(n)]), M, steps
    return ("infinite", n - len(piv)), M, steps


def det(A):
    A = [r[:] for r in A]; n = len(A); d = Fraction(1)
    for c in range(n):
        p = next((i for i in range(c, n) if A[i][c] != 0), None)
        if p is None: return Fraction(0)
        if p != c: A[c], A[p] = A[p], A[c]; d = -d
        d *= A[c][c]
        for i in range(c + 1, n):
            k = A[i][c] / A[c][c]; A[i] = [a - k * b for a, b in zip(A[i], A[c])]
    return d


def eigen2(a, b, c, d):
    """Eigenvalues and unit eigenvectors of [[a, b], [c, d]] (complex pairs give no vectors)."""
    tr, dt = a + d, a * d - b * c; disc = tr * tr / 4 - dt
    if disc < -1e-12: s = math.sqrt(-disc); return [complex(tr / 2, s), complex(tr / 2, -s)], []
    s = math.sqrt(max(disc, 0)); lam = [tr / 2 + s, tr / 2 - s]; vecs = []
    for l in lam:
        v = (b, l - a) if abs(b) > 1e-12 else ((l - d, c) if abs(c) > 1e-12 else ((1, 0) if abs(l - a) < 1e-12 else (0, 1)))
        n = math.hypot(*v) or 1; vecs.append((v[0] / n, v[1] / n))
    if abs(lam[0] - lam[1]) < 1e-12 and abs(b) < 1e-12 and abs(c) < 1e-12: vecs = [(1, 0), (0, 1)]
    return lam, vecs
