"""The maths behind machine learning, as pictures you can change: vectors and angles, gradient descent, Bayes' theorem, entropy and KL divergence, logistic regression, k-means."""
import math
import random

from vibesimulation.workspaces.maths.core import contour
from vibesimulation.workspaces.maths.core.expr import ExprError
from vibesimulation.workspaces.maths.core.scene import Result, Scene
from vibesimulation.workspaces.maths.topics.base import Field, Slider, Topic
from vibesimulation.workspaces.maths.ui.surface3d import cmap


def _nums(text, what, count=None):
    try: out = [float(t) for t in text.replace(";", ",").split(",") if t.strip()]
    except ValueError: raise ExprError(f"{what}: write numbers separated by commas, e.g.  3, 1")
    if count and len(out) != count: raise ExprError(f"{what}: needs {count} numbers, e.g.  3, 1")
    return out


# ---------------------------------------------------------------- vectors
def vectors(v):
    a = _nums(v.text("a"), "vector a", 2); b = _nums(v.text("b"), "vector b", 2)
    dot = a[0] * b[0] + a[1] * b[1]; na, nb = math.hypot(*a), math.hypot(*b)
    if na == 0 or nb == 0: raise ExprError("a vector of length 0 has no direction: pick non-zero vectors")
    cos = max(-1.0, min(1.0, dot / (na * nb))); ang = math.degrees(math.acos(cos)); k = dot / (nb * nb); proj = (k * b[0], k * b[1]); s = (a[0] + b[0], a[1] + b[1])
    cross = a[0] * b[1] - a[1] * b[0]
    def build(view):
        sc = Scene()
        for i in range(-12, 13): sc.line([(i, -12), (i, 12)], "border", 1); sc.line([(-12, i), (12, i)], "border", 1)
        sc.line([(a[0], a[1]), (s[0], s[1])], "muted", 1); sc.line([(b[0], b[1]), (s[0], s[1])], "muted", 1)
        sc.line([(a[0], a[1]), proj], "c4", 1, (4, 3)); sc.arrow(0, 0, *proj, "c4", 2)
        sc.arrow(0, 0, *a, "c1", 3); sc.arrow(0, 0, *b, "c2", 3); sc.arrow(0, 0, *s, "c3", 2)
        sc.text(a[0], a[1], " a", "c1", "sw"); sc.text(b[0], b[1], " b", "c2", "sw"); sc.text(s[0], s[1], " a+b", "c3", "sw"); return sc
    txt = (f"a = ({a[0]:g}, {a[1]:g}),  b = ({b[0]:g}, {b[1]:g})\n\nLengths (norms):  |a| = {na:.5g},  |b| = {nb:.5g}\nDot product:  a·b = {a[0]:g}·{b[0]:g} + {a[1]:g}·{b[1]:g} = {dot:.5g}\n"
           f"Angle between them:  cos θ = a·b / (|a||b|) = {cos:.5f}  →  θ = {ang:.4f}°\nCosine similarity = {cos:.5f}   (the number machine-learning uses to compare embeddings)\n"
           f"Projection of a onto b = ({proj[0]:.4g}, {proj[1]:.4g})  (green arrow); scalar projection = {dot / nb:.5g}\nSum a + b = ({s[0]:g}, {s[1]:g});  2-D cross product a×b = {cross:.5g} (area of the parallelogram)\n\n"
           + ("The vectors are perpendicular (orthogonal): their dot product is 0.\n" if abs(dot) < 1e-12 else "Dot product > 0: they point roughly the same way.  < 0: roughly opposite.\n"))
    m = max(2.0, abs(a[0]), abs(a[1]), abs(b[0]), abs(b[1]), abs(s[0]), abs(s[1])) * 1.3
    return Result(build, (-m * 1.5, m * 1.5, -m, m), txt, [("a", "c1"), ("b", "c2"), ("a + b", "c3"), ("projection of a on b", "c4")], equal=True, title="Vectors, dot product and angle")


# ---------------------------------------------------------------- gradient descent
def _step_fn(kind, lr, beta=0.9):
    """One update rule: returns step(g, state) -> (delta, state). Plain gradient descent, momentum, or Adam."""
    if kind == "Momentum":
        def step(g, s):
            s = s or [0.0, 0.0]; s = [beta * s[0] + g[0], beta * s[1] + g[1]]; return (-lr * s[0], -lr * s[1]), s
    elif kind == "Adam":
        def step(g, s):
            s = s or [[0.0, 0.0], [0.0, 0.0], 0]; m, w, t = s; t += 1; m = [0.9 * m[i] + 0.1 * g[i] for i in range(2)]; w = [0.999 * w[i] + 0.001 * g[i] ** 2 for i in range(2)]
            d = [-lr * (m[i] / (1 - 0.9 ** t)) / (math.sqrt(w[i] / (1 - 0.999 ** t)) + 1e-8) for i in range(2)]; return (d[0], d[1]), [m, w, t]
    else:
        def step(g, s): return (-lr * g[0], -lr * g[1]), s
    return step


def gradient_descent(v):
    f = v.formula("f", ("x", "y")); x, y = v.num("x0"), v.num("y0"); lr = v.num("lr", 1e-6, 10); n = v.int("steps", 0, 2000); kind = v.choice("method"); R = v.num("R", 0.1, 1000); h = 1e-6
    def grad(px, py): return ((f(px + h, py) - f(px - h, py)) / (2 * h), (f(px, py + h) - f(px, py - h)) / (2 * h))
    step = _step_fn(kind, lr); path = [(x, y)]; st = None; diverged = False
    for _ in range(n):
        g = grad(x, y)
        if not (math.isfinite(g[0]) and math.isfinite(g[1])) or abs(x) > 1e6 or abs(y) > 1e6: diverged = True; break
        d, st = step(g, st); x, y = x + d[0], y + d[1]; path.append((x, y))
    def build(view):
        sc = Scene(); vals, xs, ys = contour.sample(f, view, 70); lv = contour.levels(vals, 14); flat = [a for row in vals for a in row if not math.isnan(a)]; lo, hi = (min(flat), max(flat)) if flat else (0, 1)
        for L in lv: sc.segs(contour.segments(vals, xs, ys, L), "c1", 1); sc.items[-1] = ("segs", sc.items[-1][1], cmap((L - lo) / ((hi - lo) or 1)), 2)
        pts = [p for p in path if math.isfinite(p[0]) and math.isfinite(p[1]) and abs(p[0]) < 1e5 and abs(p[1]) < 1e5]
        if len(pts) > 1: sc.line(pts, "c2", 2)
        sc.dots(pts[1:], "c2", 3); sc.dots([pts[0]], "c3", 6); sc.dots([pts[-1]], "c4", 6); return sc
    last = path[-1]; g = grad(*last) if not diverged else (math.nan, math.nan)
    txt = (f"{kind} on f(x, y) = {f.text}\nStart ({path[0][0]:g}, {path[0][1]:g}), learning rate {lr:g}, {len(path) - 1} steps taken.\n\n"
           + ("The steps blew up: the learning rate is too big for this landscape, so every step overshoots further. Try a smaller one.\n" if diverged else
              f"End point: ({last[0]:.5g}, {last[1]:.5g}),  f = {f(*last):.6g},  |gradient| = {math.hypot(*g):.3g}\n" + ("The gradient is nearly zero: a flat spot (minimum, maximum or saddle) has been reached.\n" if math.hypot(*g) < 1e-3 else "Still moving: more steps, or a bigger learning rate, would go on.\n"))
           + "\nGradient descent repeats  x ← x − η ∇f(x).  Momentum remembers past directions (it rolls through narrow valleys faster); Adam scales each direction by its recent gradient size. The green dot is the start, the amber dot the end; contour colours show height.")
    return Result(build, (-R, R, -R * .65, R * .65), txt, [("path", "c2"), ("start", "c3"), ("end", "c4")], equal=True, title="Gradient descent")


# ---------------------------------------------------------------- Bayes
def bayes(v):
    pH, sens, fp = v.num("prior", 0, 1), v.num("sens", 0, 1), v.num("fp", 0, 1); N = 10000
    pE = sens * pH + fp * (1 - pH)
    if pE == 0: raise ExprError("the evidence can never happen with these numbers")
    post = sens * pH / pE; tp, fn, fpc, tn = N * pH * sens, N * pH * (1 - sens), N * (1 - pH) * fp, N * (1 - pH) * (1 - fp)
    def build(view):
        sc = Scene()
        for i, (val, col, name) in enumerate(((pH, "c1", "prior P(H)"), (pE, "c4", "P(positive)"), (post, "c2", "posterior P(H | positive)"))):
            sc.rect(i * 1.5, 0, i * 1.5 + 1, val, col, None); sc.text(i * 1.5 + .5, val, f"{val * 100:.2f}%", "text", "s")
        return sc
    txt = (f"Prior P(H) = {pH:g},  P(+ | H) = {sens:g} (sensitivity),  P(+ | not H) = {fp:g} (false-positive rate)\n\nBayes' theorem:\n   P(H | +) = P(+ | H)·P(H) / P(+) = {sens:g}·{pH:g} / {pE:.6g} = {post:.6f}  ({post * 100:.3f}%)\n\n"
           f"Out of {N:,} people: {tp:.0f} have it and test positive, {fn:.0f} have it and test negative, {fpc:.0f} do not have it but test positive, {tn:.0f} test negative correctly.\n"
           f"So of the {tp + fpc:.0f} positive tests only {tp:.0f} are real: {post * 100:.2f}%.\n\nWhen the prior is small, even an accurate test gives a surprisingly low posterior. This is the base-rate effect, and the same rule updates beliefs in spam filters, diagnosis and Bayesian machine learning.")
    return Result(build, (-0.5, 4.5, -0.08, 1.12), txt, [("prior", "c1"), ("P(positive)", "c4"), ("posterior", "c2")], title="Bayes' theorem")


# ---------------------------------------------------------------- entropy
def _dist(text, what):
    p = _nums(text, what)
    if not p or any(x < 0 for x in p): raise ExprError(f"{what}: probabilities must be zero or more")
    s = sum(p)
    if s <= 0: raise ExprError(f"{what}: the numbers add up to 0")
    return [x / s for x in p], abs(s - 1) > 1e-9


def entropy(v):
    p, np_ = _dist(v.text("p"), "p"); q, nq = _dist(v.text("q"), "q")
    if len(p) != len(q): raise ExprError("p and q need the same number of values")
    H = -sum(x * math.log2(x) for x in p if x > 0); inf = any(pi > 0 and qi == 0 for pi, qi in zip(p, q))
    CE = math.inf if inf else -sum(pi * math.log2(qi) for pi, qi in zip(p, q) if pi > 0); KL = CE - H if not inf else math.inf; ln2 = math.log(2)
    def build(view):
        sc = Scene(); n = len(p)
        for i in range(n): sc.rect(i - .4, 0, i, p[i], "c1", None); sc.rect(i, 0, i + .4, q[i], "c2", None)
        return sc
    txt = (f"p = {', '.join(f'{x:.4g}' for x in p)}" + ("   (rescaled to add up to 1)" if np_ else "") + f"\nq = {', '.join(f'{x:.4g}' for x in q)}" + ("   (rescaled to add up to 1)" if nq else "") + "\n\n"
           f"Entropy  H(p) = −Σ p log₂ p = {H:.5f} bits  ({H * ln2:.5f} nats): the average surprise of p, the fewest yes/no questions needed to identify an outcome.\n"
           + (f"Cross-entropy  H(p, q) = −Σ p log₂ q = {CE:.5f} bits  ({CE * ln2:.5f} nats): the cost of coding p with a code built for q; the usual classification loss.\n" if not inf else "Cross-entropy is infinite: q gives probability 0 to something that p says can happen.\n")
           + (f"KL divergence  D(p‖q) = H(p, q) − H(p) = {KL:.5f} bits  ({KL * ln2:.5f} nats): the extra cost of using q instead of p. It is never negative and 0 only when p = q; it is not symmetric.\n" if not inf else "KL divergence is infinite for the same reason.\n")
           + f"Maximum possible entropy for {len(p)} outcomes: {math.log2(len(p)):.5f} bits (all equally likely).\nBlue bars: p.  Red bars: q.")
    return Result(build, (-0.8, len(p) + 0.2, -0.05 * max(p + q), max(p + q) * 1.15), txt, [("p", "c1"), ("q", "c2")], title="Entropy, cross-entropy and KL divergence")


# ---------------------------------------------------------------- logistic regression
def logistic(v):
    rows = [r for r in v.text("data").split(";") if r.strip()]
    try: pts = [tuple(float(t) for t in r.split(",")) for r in rows]
    except ValueError: raise ExprError("data: write  x, label  pairs separated by semicolons, e.g.  1, 0; 2, 0; 3, 1")
    if len(pts) < 2 or any(len(p) != 2 or p[1] not in (0.0, 1.0) for p in pts): raise ExprError("data: each pair is  x, 0  or  x, 1  (at least two pairs)")
    lr, n, lam = v.num("lr", 1e-4, 5), v.int("steps", 0, 20000), v.num("lam", 0, 100); xs = [p[0] for p in pts]; ys = [p[1] for p in pts]; mx = sum(xs) / len(xs); sx = (sum((x - mx) ** 2 for x in xs) / len(xs)) ** .5 or 1.0
    z = [(x - mx) / sx for x in xs]; w = b = 0.0; sig = lambda t: 1 / (1 + math.exp(-max(-60.0, min(60.0, t))))
    for _ in range(n):
        gw = sum((sig(w * zi + b) - yi) * zi for zi, yi in zip(z, ys)) / len(z) + lam * w / len(z); gb = sum(sig(w * zi + b) - yi for zi, yi in zip(z, ys)) / len(z); w -= lr * gw; b -= lr * gb
    W = w / sx; B = b - w * mx / sx; p = lambda x: sig(W * x + B)
    loss = -sum(yi * math.log(max(p(x), 1e-12)) + (1 - yi) * math.log(max(1 - p(x), 1e-12)) for x, yi in zip(xs, ys)) / len(xs); acc = sum((p(x) > .5) == (yi == 1) for x, yi in zip(xs, ys)) / len(xs)
    lo, hi = min(xs), max(xs); pad = (hi - lo) * .3 or 1; bound = -B / W if abs(W) > 1e-12 else None
    def build(view):
        sc = Scene(); sc.line([(view[0] + (view[1] - view[0]) * i / 300, p(view[0] + (view[1] - view[0]) * i / 300)) for i in range(301)], "c1", 3); sc.hline(.5, "muted")
        sc.dots([(x, y) for x, y in pts if y == 1], "c2", 5); sc.dots([(x, y) for x, y in pts if y == 0], "c3", 5)
        if bound is not None: sc.vline(bound, "c4")
        return sc
    txt = (f"Logistic regression:  P(y = 1 | x) = 1 / (1 + e^−({W:.5g}·x + {B:.5g}))\nTrained {n} gradient-descent steps, learning rate {lr:g}, L2 penalty λ = {lam:g}.\n\nLog-loss (cross-entropy) = {loss:.5f},   accuracy = {acc * 100:.1f}%\n"
           + (f"Decision boundary (probability 0.5) at x = {bound:.5g}  (amber line)\n" if bound is not None else "") + "\nThe S-shaped curve turns a straight-line score into a probability. Training moves w and b downhill on the log-loss; a bigger λ shrinks w (regularisation). Red dots: class 1, green: class 0.")
    return Result(build, (lo - pad, hi + pad, -.15, 1.15), txt, [("P(y=1)", "c1"), ("class 1", "c2"), ("class 0", "c3")], title="Logistic regression")


# ---------------------------------------------------------------- k-means
def kmeans(v):
    k, n, seed, iters = v.int("k", 1, 8), v.int("n", 10, 1500), v.int("seed", 0, 10 ** 6), v.int("iters", 0, 50); rnd = random.Random(seed); true_k = max(2, min(5, k))
    centres = [(rnd.uniform(-4, 4), rnd.uniform(-3, 3)) for _ in range(true_k)]; pts = []
    for i in range(n): c = centres[i % true_k]; pts.append((rnd.gauss(c[0], .8), rnd.gauss(c[1], .8)))
    cent = rnd.sample(pts, k); lab = [0] * n; hist = [list(cent)]
    for _ in range(iters):
        lab = [min(range(k), key=lambda j: (p[0] - cent[j][0]) ** 2 + (p[1] - cent[j][1]) ** 2) for p in pts]; new = []
        for j in range(k):
            m = [p for p, l in zip(pts, lab) if l == j]; new.append((sum(p[0] for p in m) / len(m), sum(p[1] for p in m) / len(m)) if m else cent[j])
        moved = max(math.hypot(a[0] - b[0], a[1] - b[1]) for a, b in zip(cent, new)); cent = new; hist.append(list(cent))
        if moved < 1e-9: break
    inertia = sum((p[0] - cent[l][0]) ** 2 + (p[1] - cent[l][1]) ** 2 for p, l in zip(pts, lab))
    def build(view):
        sc = Scene(); cols = ("c1", "c2", "c3", "c4", "c5", "c6", "c1", "c2")
        for j in range(k): sc.dots([p for p, l in zip(pts, lab) if l == j] if iters else [], cols[j], 3)
        if not iters: sc.dots(pts, "muted", 3)
        for j in range(k):
            tr = [h[j] for h in hist]
            if len(tr) > 1: sc.line(tr, "text", 1)
            sc.dots([cent[j]], "text", 8)
        return sc
    txt = (f"k-means with k = {k} on {n} points (seed {seed}), {len(hist) - 1} update round(s) done.\n\nSum of squared distances to the nearest centre (inertia) = {inertia:.5g}\nCluster sizes: {', '.join(str(sum(1 for l in lab if l == j)) for j in range(k))}\n\n"
           "Each round has two steps: (1) give every point to its nearest centre, (2) move each centre to the mean of its points. The big black dots are the centres, thin lines show where they moved. Slide the rounds from 0 to watch it converge; try a different k or seed to see how the start changes the result.")
    return Result(build, (-8, 8, -6, 6), txt, [(f"cluster {j + 1}", ("c1", "c2", "c3", "c4", "c5", "c6", "c1", "c2")[j]) for j in range(k)], equal=True, title="k-means clustering")


G = "Machine-learning maths"
TOPICS = [
    Topic("vectors", G, "Vectors, dot product & angle", "Two vectors, their sum, the dot product, the angle between them and the projection: the geometry behind cosine similarity.",
          [Field("a", "a =", "3, 1", width=10), Field("b", "b =", "1, 2", width=10)], vectors, None,
          [("Dot product and angle", dict(a="3, 1", b="1, 2")), ("Orthogonal vectors", dict(a="2, 1", b="-1, 2")), ("Opposite directions", dict(a="2, 1", b="-4, -2")), ("Projection", dict(a="4, 3", b="5, 0"))]),
    Topic("graddesc", G, "Gradient descent (GD, momentum, Adam)", "Roll downhill on a landscape f(x, y) and watch the path. Try a learning rate that is too big.",
          [Field("f", "f(x,y) =", "x^2 + 10*y^2", width=22), Field("x0", "start x", "-3", width=5), Field("y0", "y", "1.5", width=5), Field("lr", "learning rate", "0.05", width=6), Field("steps", "steps", "30", width=5),
           Field("method", "method", "Gradient descent", "choice", ("Gradient descent", "Momentum", "Adam"), width=16), Field("R", "range ±", "4", width=4)], gradient_descent, Slider("steps", 0, 120, "steps", True),
          [("Narrow valley", dict(f="x^2 + 10*y^2", x0="-3", y0="1.5", lr="0.05", steps="30", method="Gradient descent")), ("Same valley with momentum", dict(f="x^2 + 10*y^2", x0="-3", y0="1.5", lr="0.02", steps="40", method="Momentum")),
           ("Adam", dict(f="x^2 + 10*y^2", x0="-3", y0="1.5", lr="0.3", steps="40", method="Adam")), ("Learning rate too big", dict(f="x^2 + 10*y^2", x0="-3", y0="1.5", lr="0.21", steps="25", method="Gradient descent")),
           ("Two valleys", dict(f="(x^2 - 1)^2 + y^2", x0="0.2", y0="1.5", lr="0.05", steps="40", method="Gradient descent", R="2")), ("Saddle point", dict(f="x^2 - y^2", x0="1", y0="0.001", lr="0.1", steps="20", method="Gradient descent", R="3"))], play=True),
    Topic("bayes", G, "Bayes' theorem & base rates", "How strongly a positive test should change your mind, with the people-out-of-10,000 picture.",
          [Field("prior", "prior P(H)", "0.01", width=7), Field("sens", "P(+ | H)", "0.95", width=7), Field("fp", "P(+ | not H)", "0.05", width=7)], bayes, Slider("prior", 0.001, 0.5, "prior"),
          [("Medical test", dict(prior="0.01", sens="0.95", fp="0.05")), ("Spam filter", dict(prior="0.4", sens="0.9", fp="0.02")), ("Rare disease, great test", dict(prior="0.001", sens="0.99", fp="0.01")), ("Coin that might be fair", dict(prior="0.5", sens="0.75", fp="0.5"))]),
    Topic("entropy", G, "Entropy, cross-entropy & KL", "How surprising a distribution is, and the cost of using the wrong one. The loss behind most classifiers.",
          [Field("p", "p =", "0.5, 0.25, 0.125, 0.125", width=26), Field("q", "q =", "0.25, 0.25, 0.25, 0.25", width=26)], entropy, None,
          [("Skewed vs uniform", dict(p="0.5, 0.25, 0.125, 0.125", q="0.25, 0.25, 0.25, 0.25")), ("Fair coin", dict(p="0.5, 0.5", q="0.5, 0.5")), ("Biased coin vs fair", dict(p="0.9, 0.1", q="0.5, 0.5")), ("Confident and wrong", dict(p="1, 0, 0", q="0.1, 0.8, 0.1"))]),
    Topic("logistic", G, "Logistic regression", "Fit an S-shaped probability curve to 0/1 labels with gradient descent; see the decision boundary and the log-loss.",
          [Field("data", "x, label", "1, 0; 2, 0; 3, 0; 4, 1; 5, 0; 6, 1; 7, 1; 8, 1", width=36), Field("lr", "learning rate", "0.5", width=6), Field("steps", "steps", "300", width=6), Field("lam", "L2 λ", "0", width=5)], logistic, Slider("steps", 0, 1500, "training steps", True),
          [("Pass / fail by hours studied", dict(data="1, 0; 2, 0; 3, 0; 4, 1; 5, 0; 6, 1; 7, 1; 8, 1", lr="0.5", steps="300", lam="0")), ("Perfectly separable", dict(data="1, 0; 2, 0; 3, 0; 6, 1; 7, 1; 8, 1", lr="0.5", steps="500", lam="0")), ("Regularised", dict(data="1, 0; 2, 0; 3, 0; 6, 1; 7, 1; 8, 1", lr="0.5", steps="500", lam="20"))], play=True),
    Topic("kmeans", G, "k-means clustering", "Group points by repeating: give each point to its nearest centre, then move each centre to the middle of its points.",
          [Field("k", "clusters k", "3", width=4), Field("n", "points", "150", width=5), Field("seed", "seed", "4", width=5), Field("iters", "rounds", "6", width=4)], kmeans, Slider("iters", 0, 20, "rounds", True),
          [("Three blobs", dict(k="3", n="150", seed="4", iters="6")), ("Too few clusters", dict(k="2", n="150", seed="4", iters="10")), ("Too many clusters", dict(k="6", n="150", seed="4", iters="10")), ("Unlucky start", dict(k="3", n="150", seed="9", iters="10"))], play=True),
]
