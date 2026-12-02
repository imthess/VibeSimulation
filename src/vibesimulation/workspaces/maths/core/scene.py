"""What a topic draws, in maths coordinates (not pixels). A Result is the whole answer to one question: a picture builder, the starting view, and the words."""
import math

SERIES = ("#2f6fed", "#e5484d", "#12a594", "#f5a524", "#8e4ec6", "#8b94a3")      # one palette that reads on both light and dark cards


class Scene:
    def __init__(self): self.items = []
    def line(self, pts, color="c1", width=2, dash=None): self.items.append(("line", list(pts), color, width, dash)); return self
    def fill(self, pts, color="c1"): self.items.append(("fill", list(pts), color)); return self
    def dots(self, pts, color="c2", r=4): self.items.append(("dots", list(pts), color, r)); return self
    def rect(self, x0, y0, x1, y1, fill="c1", outline=None): self.items.append(("rect", x0, y0, x1, y1, fill, outline)); return self
    def text(self, x, y, s, color="text", anchor="sw"): self.items.append(("text", x, y, s, color, anchor)); return self
    def arrow(self, x0, y0, x1, y1, color="c2", width=2): self.items.append(("arrow", x0, y0, x1, y1, color, width)); return self
    def segs(self, segs, color="muted", width=1): self.items.append(("segs", segs, color, width)); return self
    def vline(self, x, color="muted", dash=(4, 3)): self.items.append(("vline", x, color, dash)); return self
    def hline(self, y, color="muted", dash=(4, 3)): self.items.append(("hline", y, color, dash)); return self
    def image(self, cell, rows): self.items.append(("image", 0, cell, rows)); return self        # rows of "#rrggbb" from the top-left of the plot box, each cell `cell` pixels


SAMPLES = 700           # points per curve; Settings > Mathematics > Points per curve


def curve(f, lo, hi, n=None):
    """Sample f on [lo, hi]: [(x, y)] with nan where f is undefined (the plot lifts the pen there)."""
    n = n or SAMPLES; out = []
    for i in range(n + 1):
        x = lo + (hi - lo) * i / n
        try: y = f(x)
        except Exception: y = math.nan
        out.append((x, y if isinstance(y, (int, float)) else math.nan))
    return out


class Result:
    """build(view) -> Scene is called again after every pan or zoom, so curves stay sharp. view = (xmin, xmax, ymin, ymax)."""
    def __init__(self, build, view, text="", legend=(), equal=False, title="", table=None, pixels=False, surface=None):
        self.build, self.view, self.text, self.legend, self.equal, self.title, self.table = build, tuple(view), text, list(legend), equal, title, table
        self.pixels, self.surface = pixels, surface          # pixels: build(view, (width, height)) paints a colour map;  surface: a 3-D picture shown instead of the flat graph


def fit_view(values, pad=0.12, lo=None, hi=None, q=0.02):
    """A y range that holds most finite values (extreme spikes near poles are ignored)."""
    v = sorted(y for y in values if isinstance(y, (int, float)) and math.isfinite(y))
    if not v: return (-1.0, 1.0)
    a, b = v[int(len(v) * q)], v[min(len(v) - 1, int(len(v) * (1 - q)))]
    if a == b: a, b = a - 1, b + 1
    p = (b - a) * pad; a, b = a - p, b + p
    if lo is not None: a = max(a, lo)
    if hi is not None: b = min(b, hi)
    return (a, b)


class Surface:
    """A 3-D picture: a grid of (x, y, z) points (rows x columns, nan where undefined). equal=True keeps true proportions (spheres stay round);
    otherwise x and y share a scale and z is stretched to fit (a graph z = f(x, y))."""
    def __init__(self, grid, equal=False, names=("x", "y", "z"), az=-50.0, el=28.0, marks=()):
        self.grid, self.equal, self.names, self.az, self.el, self.marks = grid, equal, names, az, el, list(marks)       # marks: extra (x, y, z, colour) dots, e.g. the point a gradient is taken at


def surface_grid(fn, x0, x1, y0, y1, n):
    """z = f(x, y) on an n x n grid."""
    out = []
    for j in range(n + 1):
        y = y0 + (y1 - y0) * j / n; row = []
        for i in range(n + 1):
            x = x0 + (x1 - x0) * i / n
            try: z = fn(x, y)
            except Exception: z = math.nan
            row.append((x, y, z if isinstance(z, (int, float)) and math.isfinite(z) and abs(z) < 1e9 else math.nan))
        out.append(row)
    return out
