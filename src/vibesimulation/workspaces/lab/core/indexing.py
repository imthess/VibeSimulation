"""Indexing and indexed assignment for matrices and cells (1-based, colon, logical masks, growth, deletion)."""
from .values import Cell, LabError, Mat

COLON = ":"


def positions(ix, length, grow=False, what="Index"):
    """0-based positions chosen by one index (a Mat, COLON, or text ':')."""
    if ix is COLON or ix == ":": return list(range(length))
    if isinstance(ix, str): ix = Mat.row([float(ord(c)) for c in ix])
    if not isinstance(ix, Mat): raise LabError("Subscript indices must be numeric or logical.")
    if ix.kind == "logical":
        if ix.n > length and any(ix.d[length:]) and not grow: raise LabError(f"Index exceeds the number of elements ({length}).")
        return [k for k, v in enumerate(ix.d) if v]
    out = []
    for v in ix.d:
        if isinstance(v, complex) or v != int(v): raise LabError(f"Subscript indices must be real positive integers (got {v}).")
        k = int(v)
        if k < 1: raise LabError("Index must be a positive integer (indices start at 1)." if k == 0 else f"Index must be a positive integer (got {k}).")
        if k > length and not grow: raise LabError(f"Index exceeds the number of elements ({length}): tried to use {k}.")
        out.append(k - 1)
    return out


def get_mat(m, ixs):
    if len(ixs) == 1:
        ix = ixs[0]; ps = positions(ix, m.n)
        if ix is COLON or ix == ":": return Mat(len(ps), 1, [m.d[p] for p in ps], m.kind)
        out = [m.d[p] for p in ps]
        if isinstance(ix, Mat) and ix.kind != "logical" and not ix.is_vector: return Mat(ix.r, ix.c, out, m.kind)
        if m.is_vector and m.r == 1 or (m.r == 1 and m.c != 1): return Mat(1, len(out), out, m.kind)
        if m.c == 1 and m.r != 1: return Mat(len(out), 1, out, m.kind)
        if isinstance(ix, Mat) and ix.kind == "logical": return Mat(len(out), 1, out, m.kind) if ix.c == 1 or m.r > 1 else Mat(1, len(out), out, m.kind)
        return Mat(ix.r, ix.c, out, m.kind) if isinstance(ix, Mat) else Mat(len(out), 1, out, m.kind)
    if len(ixs) >= 2:
        for extra in ixs[2:]:
            if positions(extra, 1) != [0]: raise LabError("Index exceeds array bounds.")
        rs = positions(ixs[0], m.r); cs = positions(ixs[1], m.c)
        for p in rs:
            if p >= m.r: raise LabError(f"Index exceeds the number of rows ({m.r}).")
        for p in cs:
            if p >= m.c: raise LabError(f"Index exceeds the number of columns ({m.c}).")
        return Mat(len(rs), len(cs), [m.d[i + j * m.r] for j in cs for i in rs], m.kind)
    return m


def get_cell(c, ixs):
    m = Mat(c.r, c.c, list(range(len(c.d)))); sub = get_mat(m, ixs)
    return Cell([c.d[int(k)] for k in sub.d], sub.r, sub.c)


def resize(m, r, c, fill=0.0):
    if r == m.r and c == m.c: return
    d = [fill] * (r * c)
    for j in range(min(c, m.c)):
        for i in range(min(r, m.r)): d[i + j * r] = m.d[i + j * m.r]
    m.d, m.r, m.c = d, r, c


def set_mat(m, ixs, rhs, own):
    """m[ixs] = rhs; returns the (possibly new) matrix. Mutates in place when `own` says it is private to this variable."""
    if rhs.__class__ is str: rhs = Mat(1, len(rhs), [float(ord(ch)) for ch in rhs])
    if not isinstance(rhs, Mat): raise LabError("Only numbers can be stored in a numeric array (use a cell array {} for mixed data).")
    if m.own is not own: m = m.copy(); m.own = own
    if rhs.kind != "logical" or m.kind != "logical": m.kind = "double" if not (m.n == 0 and rhs.kind == "logical") else "logical" if m.kind == "logical" else m.kind
    if len(ixs) == 1:
        ix = ixs[0]; ps = positions(ix, m.n, grow=True)
        if rhs.n == 0 and rhs.r == 0 and rhs.c == 0:           # deletion  A(k) = []
            keep = [v for k, v in enumerate(m.d) if k not in set(ps)]
            if m.c == 1 and m.r != 1: m.r, m.d = len(keep), keep
            else: m.r, m.c, m.d = (1 if m.n else 1), len(keep), keep
            return m
        if rhs.n != 1 and rhs.n != len(ps): raise LabError(f"Unable to perform assignment because the number of elements on the left ({len(ps)}) and the right ({rhs.n}) differ.")
        need = (max(ps) + 1) if ps else 0
        if need > m.n:
            if m.n == 0 or m.r == 1: resize(m, 1, need)
            elif m.c == 1: resize(m, need, 1)
            else: raise LabError("Attempt to grow an array: a matrix needs both a row and a column index to be enlarged.")
        for k, p in enumerate(ps): m.d[p] = rhs.d[0 if rhs.n == 1 else k]
        return m
    rs = positions(ixs[0], m.r if ixs[0] is not COLON else m.r, grow=True); cs = positions(ixs[1], m.c, grow=True)
    if (ixs[0] is COLON or ixs[0] == ":") and m.r == 0 and m.c == 0: rs = list(range(rhs.r if rhs.n != 1 else 1))
    if (ixs[1] is COLON or ixs[1] == ":") and m.c == 0: cs = list(range(rhs.c if rhs.n != 1 else 1))
    if rhs.r == 0 and rhs.c == 0:                                   # delete rows or columns
        if ixs[0] is COLON or ixs[0] == ":" or len(rs) == m.r and set(rs) == set(range(m.r)):
            keepc = [j for j in range(m.c) if j not in set(cs)]; m.d = [m.d[i + j * m.r] for j in keepc for i in range(m.r)]; m.c = len(keepc); return m
        if ixs[1] is COLON or ixs[1] == ":" or len(cs) == m.c and set(cs) == set(range(m.c)):
            keepr = [i for i in range(m.r) if i not in set(rs)]; m.d = [m.d[i + j * m.r] for j in range(m.c) for i in keepr]; m.r = len(keepr); return m
        raise LabError("A null assignment can have only one non-colon index.")
    if rhs.n != 1 and not ((rhs.r, rhs.c) == (len(rs), len(cs)) or (rhs.is_vector and rhs.n == len(rs) * len(cs) and (len(rs) == 1 or len(cs) == 1))):
        raise LabError(f"Unable to perform assignment because the size of the left side ({len(rs)}×{len(cs)}) is different from the size of the right side ({rhs.r}×{rhs.c}).")
    nr, nc = max([m.r] + [p + 1 for p in rs]), max([m.c] + [p + 1 for p in cs])
    resize(m, nr, nc); k = 0
    for jj, j in enumerate(cs):
        for ii, i in enumerate(rs):
            m.d[i + j * m.r] = rhs.d[0] if rhs.n == 1 else (rhs.d[ii + jj * rhs.r] if (rhs.r, rhs.c) == (len(rs), len(cs)) else rhs.d[k]); k += 1
    return m


def set_cell(c, ixs, rhs, own, paren):
    """c{k} = x  (paren=False) or c(k) = {x}/[]"""
    if c.own is not own:
        c = c.copy(); c.own = own
        for v in c.d: 
            if hasattr(v, "own"): v.own = None
    if paren and isinstance(rhs, Mat) and rhs.n == 0:
        m = Mat(c.r, c.c, list(range(len(c.d)))); idx = set(int(p) for p in positions(ixs[0], len(c.d)))
        keep = [v for k, v in enumerate(c.d) if k not in idx]; c.d = keep; c.r, c.c = (1, len(keep)) if c.r == 1 or c.c != 1 else (len(keep), 1); return c
    if paren:
        if not isinstance(rhs, Cell): raise LabError("Conversion to cell from a non-cell value is not possible.")
        ps = positions(ixs[0], len(c.d), grow=True)
        for k, p in enumerate(ps):
            while p >= len(c.d): c.d.append(Mat(0, 0, []))
            c.d[p] = rhs.d[0 if len(rhs.d) == 1 else k]
        c.r, c.c = (1, len(c.d)) if c.r <= 1 else (c.r, len(c.d) // max(c.r, 1)); return c
    if len(ixs) == 1:
        ps = positions(ixs[0], len(c.d), grow=True)
        if len(ps) != 1: raise LabError("Cell assignment with {} needs a single position.")
        p = ps[0]
        while p >= len(c.d): c.d.append(Mat(0, 0, []))
        c.d[p] = rhs
        if c.r <= 1: c.r, c.c = 1, len(c.d)
        return c
    r = positions(ixs[0], c.r, grow=True)[0]; q = positions(ixs[1], c.c, grow=True)[0]
    nr, nc = max(c.r, r + 1), max(c.c, q + 1)
    if (nr, nc) != (c.r, c.c):
        grid = [[c.d[i + j * c.r] if i < c.r and j < c.c else Mat(0, 0, []) for j in range(nc)] for i in range(nr)]; c.r, c.c = nr, nc; c.d = [grid[i][j] for j in range(nc) for i in range(nr)]
    c.d[r + q * c.r] = rhs; return c
