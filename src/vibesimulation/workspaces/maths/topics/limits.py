"""Limits and convergence: what f(x) approaches (with the epsilon-delta picture) and whether a sequence or a series settles down."""
import math

from vibesimulation.workspaces.maths.core.scene import Result, Scene, curve, fit_view
from vibesimulation.workspaces.maths.topics.base import Field, Slider, Topic

BIG = 1e5


def num(v, digits=7):
    if not math.isfinite(v): return "undefined" if math.isnan(v) else ("+∞" if v > 0 else "−∞")
    return f"{v:.{digits}g}"


def classify(left, right):
    """-> (kind, value): 'finite', '+inf', '-inf', 'jump', 'bothinf', 'undefined'."""
    if not (math.isfinite(left) or abs(left) > BIG) or not (math.isfinite(right) or abs(right) > BIG) or math.isnan(left) or math.isnan(right): return "undefined", math.nan
    if abs(left) > BIG and abs(right) > BIG: return ("+inf", math.inf) if left > 0 and right > 0 else ("-inf", -math.inf) if left < 0 and right < 0 else ("bothinf", math.nan)
    if abs(left) > BIG or abs(right) > BIG: return "jump", math.nan
    if abs(left - right) <= 1e-4 * max(1.0, abs(left)): return "finite", (left + right) / 2
    return "jump", math.nan


def limit(v):
    f = v.formula("f"); a = v.limit("a"); eps = v.num("eps", 1e-4)
    if math.isinf(a): return at_infinity(f, a, eps)
    L6l, L6r, L7l, L7r = f(a - 1e-6), f(a + 1e-6), f(a - 1e-8), f(a + 1e-8); kind, L = classify(L7l, L7r)
    if kind == "finite" and not (abs(L6l - L7l) < 1e-3 * max(1.0, abs(L)) and abs(L6r - L7r) < 1e-3 * max(1.0, abs(L))): kind = "undefined"      # not settling down (it oscillates)
    fa = f(a); defined = math.isfinite(fa)
    delta = None
    if kind == "finite":
        d = 4.0
        while d > 1e-9:
            xs = [a + d * (k / 300 - 1) for k in range(601) if k != 300]
            if all(abs(f(x) - L) < eps for x in xs if math.isfinite(f(x))): delta = d; break
            d *= 0.93
    span = 2.0; ys = [y for _, y in curve(f, a - span, a + span, 300)]
    def build(view):
        s = Scene()
        if kind == "finite":
            s.rect(view[0], L - eps, view[1], L + eps, "c3", None)
            if delta: s.rect(a - delta, view[2], a + delta, view[3], "c4", None)
            s.hline(L, "c3")
        s.vline(a, "muted"); s.line(curve(f, view[0], view[1], 900), "c1", 3)
        pts = [(a - 2.0 ** -k, f(a - 2.0 ** -k)) for k in range(0, 9)] + [(a + 2.0 ** -k, f(a + 2.0 ** -k)) for k in range(0, 9)]; s.dots([p for p in pts if math.isfinite(p[1])], "c2", 4)
        if kind == "finite":
            s.dots([(a, L)], "c1", 6)
            if not (defined and abs(fa - L) < 1e-9): s.dots([(a, L)], "field", 3.5)                  # an open circle: the limit is not the value
            if defined and abs(fa - L) >= 1e-9: s.dots([(a, fa)], "c1", 5)
        return s
    rows = "\n".join(f"   x = a ∓ {h:<8g} f = {num(f(a - h), 8):>14}      x = a ± {h:<8g} f = {num(f(a + h), 8):>14}" for h in (1, .1, .01, .001, 1e-4, 1e-5, 1e-6))
    verdict = {"finite": f"lim x→{a:g} f(x) = {num(L)}", "+inf": f"lim x→{a:g} f(x) = +∞  (it grows without bound)", "-inf": f"lim x→{a:g} f(x) = −∞", "bothinf": "The limit does not exist: one side goes to +∞ and the other to −∞ (like 1/x at 0).",
               "jump": f"The limit does not exist: from the left f → {num(L7l)}, from the right f → {num(L7r)} (a jump).", "undefined": "The limit does not exist (f is undefined nearby, or keeps oscillating)."}[kind]
    ed = (f"\n\nε–δ picture: pick how close you want f to be to {num(L, 5)}: within ε = {eps:g} (green band). The largest δ that guarantees it for every x within δ of {a:g} (not counting x = {a:g} itself) is about δ = {delta:.4g} (amber band)." if kind == "finite" and delta else "")
    gap = ("\nNote: f is " + ("not defined at x = " + f"{a:g}" if not defined else f"{num(fa)} at x = {a:g}, different from the limit") + " — the open circle marks the hole. A limit only cares about NEARBY values, not the value at the point itself." if kind == "finite" and not (defined and abs(fa - L) < 1e-9) else "")
    txt = f"f(x) = {f.text}\n\n{verdict}\n\nApproaching a = {a:g} from both sides:\n{rows}{gap}{ed}\n\nSlide ε smaller: the amber δ shrinks with it, which is exactly what ‘limit’ means."
    return Result(build, (a - span, a + span, *fit_view(ys + ([L] if kind == "finite" else []), pad=.3, q=.04, lo=-1e4, hi=1e4)), txt, [("f(x)", "c1"), ("ε band", "c3"), ("δ band", "c4")], title="Limit")


def at_infinity(f, a, eps):
    s = 1 if a > 0 else -1; L1, L2 = f(s * 1e5), f(s * 1e7)
    if math.isfinite(L1) and math.isfinite(L2) and abs(L1 - L2) < 1e-3 * max(1.0, abs(L2)): kind, L = "finite", L2
    elif math.isfinite(L2) and abs(L2) > 1e4 and abs(L2) > abs(L1): kind, L = ("+inf" if L2 > 0 else "-inf"), math.copysign(math.inf, L2)
    else: kind, L = "undefined", math.nan
    N = None
    if kind == "finite":
        xs = [10 ** (k / 60) for k in range(0, 60 * 7)]; bad = [x for x in xs if not abs(f(s * x) - L) < eps]; N = (max(bad) * 1.03 if bad else 1.0)
    span = max(12.0, (N or 0) * 1.3 if N and N < 400 else 12.0); lo, hi = (0.0, span) if s > 0 else (-span, 0.0)
    ys = [y for _, y in curve(f, lo, hi, 300)]
    def build(view):
        sc = Scene()
        if kind == "finite":
            sc.rect(view[0], L - eps, view[1], L + eps, "c3", None); sc.hline(L, "c3")
            if N and N < max(abs(view[0]), abs(view[1])) * 2: sc.rect(s * N if s > 0 else -N, view[2], view[1] if s > 0 else view[1], view[3], "c4", None) if s > 0 else sc.rect(view[0], view[2], -N, view[3], "c4", None)
        sc.line(curve(f, view[0], view[1], 900), "c1", 3); return sc
    rows = "\n".join(f"   x = {s * 10 ** k:>10g}    f(x) = {num(f(s * 10 ** k), 9):>16}" for k in range(1, 8))
    verdict = {"finite": f"lim x→{'+' if s > 0 else '−'}∞ f(x) = {num(L)}   (the graph flattens onto the horizontal line y = {num(L, 5)})", "+inf": "f(x) → +∞: it grows without bound.", "-inf": "f(x) → −∞.", "undefined": "No limit: f keeps wandering or oscillating as x grows."}[kind]
    ed = f"\n\nWithin ε = {eps:g} of the limit (green band): that holds for every x {'>' if s > 0 else '<'} {'' if s > 0 else '−'}{N:.4g} (amber region)." if kind == "finite" and N else ""
    txt = f"f(x) = {f.text}\n\n{verdict}\n\n{rows}{ed}"
    return Result(build, (lo, hi, *fit_view(ys + ([L] if kind == "finite" else []), pad=.3, q=.04, lo=-1e4, hi=1e4)), txt, [("f(x)", "c1"), ("ε band", "c3")], title="Limit at infinity")


def sequence(v):
    f = v.formula("a", ("n",)); N = v.int("N", 2, 200); mode = v.choice("mode")
    big = 5000; terms = [f(k) for k in range(1, big + 1)]; vals = terms[:]
    if mode.startswith("Series"):
        t = 0.0; vals = []
        for x in terms: t += x; vals.append(t)
    if any(not math.isfinite(x) for x in vals[:N]): raise ValueError("a(n) is not defined for every n from 1 up: avoid dividing by zero or taking logs of non-positive numbers")
    tail = vals[-1], vals[-2], vals[big // 2 - 1]; calm = all(math.isfinite(x) for x in tail) and abs(tail[0] - tail[1]) < 1e-3 * max(1.0, abs(tail[0])) and abs(tail[0] - tail[2]) < 2e-3 * max(1.0, abs(tail[0]))
    L = tail[0] if calm else None
    def build(view):
        s = Scene()
        if L is not None: s.hline(L, "c3")
        pts = [(k, vals[k - 1]) for k in range(1, N + 1)]
        if mode.startswith("Series"): s.line(pts, "muted", 1)
        s.dots(pts, "c1", 4 if N <= 60 else 3)
        if not mode.startswith("Series"): s.dots([(k, terms[k - 1]) for k in (N,)], "c2", 5)
        return s
    ys = vals[:N] + ([L] if L is not None else [])
    word = "partial sum Sₙ = a₁ + … + aₙ" if mode.startswith("Series") else "term aₙ"
    verdict = (f"It settles down: the {word} approaches {L:.8g}." + (" (π²/6 ≈ 1.6449…)" if abs(L - math.pi ** 2 / 6) < 2e-3 else " (ln 2 ≈ 0.6931…)" if abs(L - math.log(2)) < 2e-3 else " (e ≈ 2.7183…)" if abs(L - math.e) < 2e-3 else "")) if L is not None else (
               "It does NOT settle down: the " + word + (" grows without bound (diverges)." if abs(tail[0]) > abs(tail[2]) * 1.0001 and abs(tail[0]) > 1 else " keeps bouncing around (diverges)."))
    shown = "\n".join(f"   n = {k:<5} aₙ = {terms[k - 1]:<14.8g}" + (f" Sₙ = {vals[k - 1]:.8g}" if mode.startswith("Series") else "") for k in sorted({1, 2, 3, 4, 5, 10, 20, 50, 100, 1000, 5000} & set(range(1, big + 1))))
    txt = (f"aₙ = {f.text}      showing {'the series Σ aₙ (partial sums)' if mode.startswith('Series') else 'the sequence aₙ'}, first {N} terms\n\n{verdict}\n(judged from the first {big:,} terms; for slowly converging or tricky cases treat this as strong evidence, not proof)\n\n{shown}\n\n"
           + ("For a series to converge its terms must shrink to 0 — but that is not enough (the harmonic series 1/n has terms → 0 yet still diverges)." if mode.startswith("Series") else "Green line = the value it approaches."))
    return Result(build, (-N * .04, N * 1.04 + 1, *fit_view(ys, pad=.25, q=.0, lo=-1e6, hi=1e6)), txt, [("terms" if not mode.startswith("Series") else "partial sums", "c1")] + ([("limit", "c3")] if L is not None else []), title="Sequence and series")


TOPICS = [
    Topic("limit", "Limits & convergence", "Limit of a function (ε–δ)", "What does f(x) approach as x gets close to a point, or to infinity? Shrink ε and watch δ follow.",
          [Field("f", "f(x) =", "sin(x)/x", width=22), Field("a", "x →", "0", width=7), Field("eps", "ε", "0.2", width=6)], limit, Slider("eps", 0.02, 1, "ε"),
          [("sin x / x at 0", dict(f="sin(x)/x", a="0", eps="0.2")), ("A hole at 1", dict(f="(x^2-1)/(x-1)", a="1", eps="0.3")), ("Jump (no limit)", dict(f="abs(x)/x", a="0", eps="0.3")), ("1/x at 0 (no limit)", dict(f="1/x", a="0", eps="0.3")),
           ("1/x² at 0 (→ ∞)", dict(f="1/x^2", a="0", eps="0.3")), ("Oscillates", dict(f="sin(1/x)", a="0", eps="0.3")), ("(1 − cos x)/x² at 0", dict(f="(1-cos(x))/x^2", a="0", eps="0.1")), ("At infinity: 1/x", dict(f="1/x", a="inf", eps="0.1")),
           ("At infinity: (2x+1)/(x−3)", dict(f="(2x+1)/(x-3)", a="inf", eps="0.2")), ("(1 + 1/x)^x → e", dict(f="(1+1/x)^x", a="inf", eps="0.1"))]),
    Topic("seq", "Limits & convergence", "Sequences & series", "Do the terms settle on a number? Do the sums? Plot them one by one.",
          [Field("a", "aₙ =", "1/n^2", width=22), Field("N", "terms shown", "20", width=5), Field("mode", "show", "Series (partial sums)", "choice", ("Sequence", "Series (partial sums)"), width=20)], sequence, Slider("N", 2, 200, "terms", True),
          [("Σ 1/n² → π²/6", dict(a="1/n^2", mode="Series (partial sums)")), ("Σ 1/n (diverges)", dict(a="1/n", N="100", mode="Series (partial sums)")), ("Alternating → ln 2", dict(a="(-1)^(n+1)/n", N="40", mode="Series (partial sums)")), ("Geometric ½ⁿ → 1", dict(a="0.5^n", N="15", mode="Series (partial sums)")),
           ("(1 + 1/n)ⁿ → e", dict(a="(1+1/n)^n", N="40", mode="Sequence")), ("n sin(1/n) → 1", dict(a="n*sin(1/n)", N="40", mode="Sequence")), ("(−1)ⁿ (bounces)", dict(a="(-1)^n", N="20", mode="Sequence")), ("n² (grows)", dict(a="n^2", N="15", mode="Sequence"))], play=True),
]
