"""Four-value logic (0, 1, x, z) for the testbench.

A value is two integers (a, b), the way Verilog's VPI stores it: bit k is
    0 = (a 0, b 0)    1 = (a 1, b 0)    z = (a 0, b 1)    x = (a 1, b 1)
`b` is the "unknown" plane: a value with b == 0 is an ordinary number.  The functions here work on those pairs at a given width;
`FourValue` (a mixin of `Runtime`) evaluates whole expressions with them.  A number without unknown bits never takes this path
(the old two-value evaluator still does all the work), so a program without x or z runs exactly as before.
"""
from vibesimulation.workspaces.logisim.core.bits import mask


# ------------------------------------------------------------------ pairs
def ext(a, b, w, nw, signed):
    """The (a, b) pair of width w as a pair of width nw: zero-extended, sign-extended (the top bit's plane values copied), or cut."""
    if nw <= w: return a & mask(nw), b & mask(nw)
    if signed:
        fill = mask(nw) & ~mask(w)
        if a >> (w - 1) & 1: a |= fill
        if b >> (w - 1) & 1: b |= fill
    return a, b


def all_x(w): return mask(w), mask(w)


def truth(a, b):
    """1 if some bit is a known 1, 0 if every bit is a known 0, otherwise 'x'."""
    if a & ~b: return 1
    return 0 if not b else "x"


def from_truth(t):
    return (1, 0) if t == 1 else (0, 0) if t == 0 else (1, 1)


def t_not(t): return "x" if t == "x" else 1 - t


def t_and(p, q):
    if p == 0 or q == 0: return 0
    return 1 if p == 1 and q == 1 else "x"


def t_or(p, q):
    if p == 1 or q == 1: return 1
    return 0 if p == 0 and q == 0 else "x"


def b_not(a, b, w):
    m = mask(w); return (((~a) & ~b) | b) & m, b & m


def b_and(x, y, w):
    (a1, b1), (a2, b2) = x, y; m = mask(w)
    one = (a1 & ~b1) & (a2 & ~b2); zero = (~a1 & ~b1 & m) | (~a2 & ~b2 & m)
    unk = ~(one | zero) & m
    return (one | unk) & m, unk


def b_or(x, y, w):
    (a1, b1), (a2, b2) = x, y; m = mask(w)
    one = (a1 & ~b1) | (a2 & ~b2); zero = (~a1 & ~b1 & m) & (~a2 & ~b2 & m)
    unk = ~(one | zero) & m
    return (one | unk) & m, unk


def b_xor(x, y, w):
    (a1, b1), (a2, b2) = x, y; m = mask(w); unk = (b1 | b2) & m
    return (((a1 ^ a2) & ~unk) | unk) & m, unk


def b_xnor(x, y, w):
    a, b = b_xor(x, y, w); return b_not(a, b, w)


def reduce(op, a, b, w):
    """&  |  ^  ~&  ~|  ~^ of one value -> one bit (a, b)."""
    m = mask(w); neg = op.startswith("~"); base = op[-1]
    if base == "&":
        if ~a & ~b & m: r = 0
        elif b: r = "x"
        else: r = 1
    elif base == "|":
        if a & ~b: r = 1
        elif b: r = "x"
        else: r = 0
    else:
        r = "x" if b else bin(a).count("1") & 1
    if neg: r = t_not(r)
    return from_truth(r)


def merge(x, y, w):
    """The value of `c ? x : y` when c is unknown: bits where both agree stay, the others become x."""
    (a1, b1), (a2, b2) = x, y; m = mask(w)
    diff = ((a1 ^ a2) | (b1 ^ b2) | b1 | b2) & m
    return ((a1 & ~diff) | diff) & m, diff


def resolve(p, q, w):
    """Two drivers of one net: z gives way, equal known bits stay, anything else is x."""
    (a1, b1), (a2, b2) = p, q; m = mask(w)
    zp, zq = ~a1 & b1 & m, ~a2 & b2 & m
    both = ~(zp | zq) & m; same = both & ~(a1 ^ a2) & ~(b1 | b2); xs = both & ~same
    return ((a2 & zp) | (a1 & zq & ~zp) | (a1 & same) | xs) & m, ((b2 & zp) | (b1 & zq & ~zp) | xs) & m


def to_int(a, w, signed):
    return a - (1 << w) if signed and a >> (w - 1) & 1 else a


def eq(x, y, w):
    """== : 1, 0 or 'x' (ambiguous only when no known bit already differs)."""
    (a1, b1), (a2, b2) = x, y; m = mask(w)
    known = ~(b1 | b2) & m
    if (a1 ^ a2) & known: return 0
    return "x" if (b1 | b2) & m else 1


def ceq(x, y, w):
    (a1, b1), (a2, b2) = x, y; m = mask(w)
    return int((a1 & m, b1 & m) == (a2 & m, b2 & m))


def shift(a, b, w, n, kind):
    """kind: 'll' left, 'lr' logical right, 'ar' arithmetic right (the top bit's planes are copied in)."""
    m = mask(w)
    if kind == "ll": return (a << n) & m, (b << n) & m
    ra, rb = a >> n, b >> n
    if kind == "ar":
        fill = m & ~mask(max(0, w - n)) if n < w else m
        if a >> (w - 1) & 1: ra |= fill
        if b >> (w - 1) & 1: rb |= fill
    return ra & m, rb & m


# ------------------------------------------------------------------ text
def digit_groups(a, b, w, bits):
    """[(a, b)] per digit, most significant first, for radix 2**bits."""
    n = (w + bits - 1) // bits; g = mask(bits)
    return [((a >> (bits * i)) & g, (b >> (bits * i)) & g) for i in reversed(range(n))]


def radix_text(a, b, w, bits):
    """%b %o %h of a value that has unknown bits."""
    out = []; g = mask(bits)
    for da, db in digit_groups(a, b, w, bits):
        if not db: out.append("0123456789abcdef"[da])
        else:
            xs, zs = da & db, ~da & db & g               # which bits are x, which are z
            if xs == g: out.append("x")
            elif zs == g: out.append("z")
            elif xs: out.append("X")
            else: out.append("Z")
    return "".join(out)


def bin_text(a, b, w):
    return "".join(("x" if a >> i & 1 else "z") if b >> i & 1 else str(a >> i & 1) for i in reversed(range(w)))


def dec_text(a, b, w):
    """%d of a value with unknown bits: x / z when every bit is, X / Z when only some are."""
    m = mask(w); xs, zs = a & b & m, ~a & b & m
    if xs == m: return "x"
    if zs == m: return "z"
    return "X" if xs else "Z"


# ------------------------------------------------------------------ edges
def bit_state(a, b):
    """The least significant bit as 0, 1 or 'x' (z counts as x for edges)."""
    return "x" if b & 1 else a & 1


def posedge(old, new): return (old == 0 and new != 0) or (old == "x" and new == 1)


def negedge(old, new): return (old == 1 and new != 1) or (old == "x" and new == 0)
