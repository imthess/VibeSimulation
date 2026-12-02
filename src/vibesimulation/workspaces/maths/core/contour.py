"""Level curves (contour lines) of f(x, y) by marching squares: the lines where the surface has one fixed height."""
import math


def sample(fn, view, n):
    """Values of fn on an (n+1) x (n+1) grid over view = (xmin, xmax, ymin, ymax): rows of values, plus the x and y coordinates."""
    x0, x1, y0, y1 = view; xs = [x0 + (x1 - x0) * i / n for i in range(n + 1)]; ys = [y0 + (y1 - y0) * j / n for j in range(n + 1)]
    vals = []
    for y in ys:
        row = []
        for x in xs:
            try: v = fn(x, y)
            except Exception: v = math.nan
            row.append(v if isinstance(v, (int, float)) and math.isfinite(v) and abs(v) < 1e12 else math.nan)
        vals.append(row)
    return vals, xs, ys


def segments(vals, xs, ys, level):
    """Line pieces [((x, y), (x, y))] where the grid values cross `level`."""
    out = []
    def cross(p, q, vp, vq): t = (level - vp) / (vq - vp); return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
    for j in range(len(ys) - 1):
        for i in range(len(xs) - 1):
            v = (vals[j][i], vals[j][i + 1], vals[j + 1][i + 1], vals[j + 1][i]); P = ((xs[i], ys[j]), (xs[i + 1], ys[j]), (xs[i + 1], ys[j + 1]), (xs[i], ys[j + 1]))
            if any(math.isnan(a) for a in v): continue
            pts = []
            for k in range(4):
                a, b = v[k], v[(k + 1) % 4]
                if (a < level) != (b < level): pts.append(cross(P[k], P[(k + 1) % 4], a, b))
            if len(pts) == 2: out.append((pts[0], pts[1]))
            elif len(pts) == 4:                                                    # a saddle cell: the centre value decides which way the lines go
                c = sum(v) / 4
                if (c < level) == (v[0] < level): out += [(pts[0], pts[3]), (pts[1], pts[2])]
                else: out += [(pts[0], pts[1]), (pts[2], pts[3])]
    return out


def levels(vals, count):
    flat = [v for row in vals for v in row if not math.isnan(v)]
    if not flat: return []
    lo, hi = min(flat), max(flat)
    if hi - lo < 1e-12: return []
    return [lo + (hi - lo) * (k + 1) / (count + 1) for k in range(count)]
