"""Probability and data: the bell curve, binomial and Poisson bars, a fitted line, and a random experiment that estimates π."""
import math
import random

from vibesimulation.workspaces.maths.core import stats as S
from vibesimulation.workspaces.maths.core.scene import Result, Scene
from vibesimulation.workspaces.maths.topics.base import Field, Slider, Topic


def normal(v):
    mu, sd = v.num("mu"), v.num("sd"); a, b = v.num("a"), v.num("b")
    if sd <= 0: raise ValueError("the spread σ must be positive")
    if b < a: a, b = b, a
    top = S.normal_pdf(mu, mu, sd); pr = S.normal_cdf(b, mu, sd) - S.normal_cdf(a, mu, sd); f = lambda x: S.normal_pdf(x, mu, sd)
    def build(view):
        sc = Scene(); lo, hi = max(a, view[0]), min(b, view[1])
        if hi > lo: sc.fill([(lo, 0)] + [(lo + (hi - lo) * i / 80, f(lo + (hi - lo) * i / 80)) for i in range(81)] + [(hi, 0)], "c1")
        sc.line([(view[0] + (view[1] - view[0]) * i / 400, f(view[0] + (view[1] - view[0]) * i / 400)) for i in range(401)], "c1", 3); sc.vline(mu, "c2")
        sc.text(mu, top, f" μ = {mu:g}", "c2", "w"); return sc
    za, zb = (a - mu) / sd, (b - mu) / sd
    txt = (f"Normal distribution: mean μ = {mu:g}, standard deviation σ = {sd:g}\n\nP({a:g} < X < {b:g}) = {pr:.6f}  = {pr * 100:.3f}% (the shaded area)\nz-scores: {za:.3f} and {zb:.3f}  (how many σ from the mean)\nP(X < {b:g}) = {S.normal_cdf(b, mu, sd):.6f}\n\n"
           f"Rule of thumb: about 68% of values lie within 1σ of the mean, 95% within 2σ, 99.7% within 3σ.\nHere: within 1σ = {S.normal_cdf(mu + sd, mu, sd) - S.normal_cdf(mu - sd, mu, sd):.4f}, 2σ = {S.normal_cdf(mu + 2 * sd, mu, sd) - S.normal_cdf(mu - 2 * sd, mu, sd):.4f}, 3σ = {S.normal_cdf(mu + 3 * sd, mu, sd) - S.normal_cdf(mu - 3 * sd, mu, sd):.4f}")
    return Result(build, (mu - 4.2 * sd, mu + 4.2 * sd, -top * .08, top * 1.25), txt, [("density", "c1")], title="Normal distribution")


def discrete(v):
    kind = v.choice("kind"); k = v.int("k", 0)
    if kind == "Binomial":
        n, p = v.int("n", 1, 400), v.num("p", 0, 1); pm = lambda i: S.binom_pmf(i, n, p); top = n; mean, var = n * p, n * p * (1 - p); name = f"Binomial: {n} tries, chance {p:g} each"
    else:
        lam = v.num("lam", 0.01, 150); top = int(lam + 6 * math.sqrt(lam) + 6); pm = lambda i: S.poisson_pmf(i, lam); mean = var = lam; name = f"Poisson: on average {lam:g} per interval"
    k = min(k, top); xs = list(range(0, top + 1)); ys = [pm(i) for i in xs]; cum = sum(ys[:k + 1])
    lo_i = max(0, int(mean - 4.5 * math.sqrt(var) - 1)); hi_i = min(top, int(mean + 4.5 * math.sqrt(var) + 2))
    def build(view):
        sc = Scene()
        for i in range(lo_i, hi_i + 1): sc.rect(i - .4, 0, i + .4, ys[i], "c2" if i == k else "c1" if i > k else "c3", None)
        if var > 0: sc.line([(x / 4, S.normal_pdf(x / 4, mean, math.sqrt(var))) for x in range(4 * lo_i, 4 * hi_i + 1)], "c4", 2, (5, 3))
        return sc
    txt = (f"{name}\n\nMean = {mean:.5g},  variance = {var:.5g},  standard deviation = {math.sqrt(var):.5g}\nP(X = {k}) = {pm(k) if k <= top else 0:.6f}   (red bar)\nP(X ≤ {k}) = {cum:.6f}   (green bars)    P(X > {k}) = {1 - cum:.6f}\n\n"
           "Dashed amber curve: the bell curve with the same mean and spread. When there are many tries (or a big average) the bars hug it: that is the central limit theorem at work.")
    return Result(build, (lo_i - 1, hi_i + 1, -max(ys) * .06, max(ys) * 1.2), txt, [("probability", "c1"), ("up to k", "c3"), ("bell curve", "c4")], title=name)


def regression(v):
    pts = S.parse_pairs(v.text("data"))
    if len(pts) < 2: raise ValueError("give at least two points, e.g.  1,2; 2,4.1; 3,5.9")
    m, c, r2, r = S.regression(pts); xq = v.num("xq"); xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; sx, sy = S.summary(xs), S.summary(ys)
    padx, pady = (max(xs) - min(xs)) * .2 or 1, (max(ys) - min(ys)) * .2 or 1
    def build(view):
        sc = Scene(); sc.line([(view[0], m * view[0] + c), (view[1], m * view[1] + c)], "c1", 3)
        for x, y in pts: sc.line([(x, y), (x, m * x + c)], "c2", 1, (3, 2))
        sc.dots(pts, "c2", 5); sc.dots([(xq, m * xq + c)], "c4", 7); sc.text(xq, m * xq + c, f"  predict {m * xq + c:.4g}", "text", "w"); return sc
    sse = sum((y - (m * x + c)) ** 2 for x, y in pts)
    txt = (f"{len(pts)} points.  Best straight line (least squares):   y = {m:.5g}·x {c:+.5g}\n\nCorrelation r = {r:.4f},   r² = {r2:.4f}  → the line explains {r2 * 100:.1f}% of the ups and downs of y.\nSum of squared residuals (the red dashes, squared) = {sse:.5g}: no other line makes it smaller.\n"
           f"For x = {xq:g} the line predicts y = {m * xq + c:.5g}   (amber dot).\n\nx: mean {sx['mean']:.4g}, sd {sx['sd']:.4g}      y: mean {sy['mean']:.4g}, sd {sy['sd']:.4g}, median {sy['median']:.4g}")
    return Result(build, (min(xs) - padx, max(xs) + padx, min(ys) - pady, max(ys) + pady), txt, [("data", "c2"), ("best line", "c1")], title="Fitted line")


def pi_game(v):
    n = v.int("n", 1, 20000); rnd = random.Random(v.int("seed")); pts = [(rnd.random(), rnd.random()) for _ in range(n)]
    inside = [p for p in pts if p[0] ** 2 + p[1] ** 2 <= 1]; outside = [p for p in pts if p[0] ** 2 + p[1] ** 2 > 1]; est = 4 * len(inside) / n
    def build(view):
        sc = Scene(); sc.rect(0, 0, 1, 1, None, "text"); sc.line([(math.cos(i * math.pi / 200), math.sin(i * math.pi / 200)) for i in range(101)], "text", 2)
        r = 2.5 if n > 3000 else 3.5; sc.dots(outside, "c2", r); sc.dots(inside, "c1", r); return sc
    txt = (f"Throw {n:,} random darts at the unit square. The quarter circle covers π/4 of the square, so\n   π ≈ 4 × (darts inside) / (all darts) = 4 × {len(inside):,} / {n:,} = {est:.5f}\n\nTrue π = {math.pi:.5f};  error = {est - math.pi:+.5f}\nTypical error shrinks like 1/√n  (about {1.64 / math.sqrt(n):.4f} here): ten times the accuracy needs a hundred times the darts.\nChange ‘random seed’ for a different throw.")
    return Result(build, (-0.05, 1.05, -0.05, 1.05), txt, [("inside", "c1"), ("outside", "c2")], equal=True, title="Estimating π by chance")


TOPICS = [
    Topic("normal", "Probability & data", "Normal distribution", "The bell curve. Shade the range between a and b to see its probability.",
          [Field("mu", "mean μ", "0", width=6), Field("sd", "spread σ", "1", width=6), Field("a", "from a", "-1", width=6), Field("b", "to b", "1", width=6)], normal, Slider("b", -3, 5, "b"),
          [("Within 1σ", dict(mu="0", sd="1", a="-1", b="1")), ("IQ scores", dict(mu="100", sd="15", a="85", b="130")), ("Exam marks", dict(mu="62", sd="9", a="70", b="100"))]),
    Topic("discrete", "Probability & data", "Binomial & Poisson", "Counting successes: coin flips and rare events as bars, with the bell curve laid over them.",
          [Field("kind", "type", "Binomial", "choice", ("Binomial", "Poisson"), width=10), Field("n", "tries n", "20", width=5), Field("p", "chance p", "0.4", width=5), Field("lam", "average λ", "4", width=5), Field("k", "k", "8", width=5)], discrete, Slider("k", 0, 40, "k", True),
          [("20 coin flips", dict(kind="Binomial", n="20", p="0.5", k="10")), ("Biased die (6s in 30 rolls)", dict(kind="Binomial", n="30", p="0.1667", k="5")), ("Calls per hour", dict(kind="Poisson", lam="4", k="6")), ("Many tries", dict(kind="Binomial", n="200", p="0.3", k="60"))]),
    Topic("regress", "Probability & data", "Data & best-fit line", "Type points as x,y pairs. The line that fits them best is drawn with its correlation.",
          [Field("data", "points  x,y; x,y …", "1,2.1; 2,3.9; 3,6.2; 4,7.8; 5,10.1; 6,12.2", width=40), Field("xq", "predict at x =", "7", width=6)], regression, Slider("xq", 0, 12, "predict at x"),
          [("Strong upward trend", dict(data="1,2.1; 2,3.9; 3,6.2; 4,7.8; 5,10.1; 6,12.2")), ("Scattered", dict(data="1,3; 2,1; 3,5; 4,2; 5,6; 6,3; 7,7")), ("Downward", dict(data="0,10; 1,8.1; 2,6.2; 3,3.8; 4,2.1"))]),
    Topic("pi", "Probability & data", "Estimating π with random darts", "Throw random points at a square; the share that lands inside the circle reveals π.",
          [Field("n", "darts", "500", width=7), Field("seed", "random seed", "1", width=6)], pi_game, Slider("n", 10, 5000, "darts", True), [("A few", dict(n="50")), ("A few hundred", dict(n="500")), ("Thousands", dict(n="5000"))], play=True),
]
