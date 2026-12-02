"""Probability and data helpers: distributions, summary numbers, least-squares line."""
import math
import re


def normal_pdf(x, mu, sd): return math.exp(-0.5 * ((x - mu) / sd) ** 2) / (sd * math.sqrt(math.tau))
def normal_cdf(x, mu, sd): return 0.5 * (1 + math.erf((x - mu) / (sd * math.sqrt(2))))
def binom_pmf(k, n, p): return math.comb(n, k) * p ** k * (1 - p) ** (n - k)
def poisson_pmf(k, lam): return math.exp(-lam + k * math.log(lam) - math.lgamma(k + 1)) if lam > 0 else float(k == 0)


def parse_pairs(text):
    """Lines like '1 2.5' or '1, 2.5' (or 'x;y' pairs) -> [(x, y)]."""
    out = []
    for line in re.split(r"[;\n]", text):
        t = [v for v in re.split(r"[,\s]+", line.strip()) if v]
        if not t: continue
        if len(t) != 2: raise ValueError(f"“{line.strip()}” should be two numbers: x and y")
        try: out.append((float(t[0]), float(t[1])))
        except ValueError: raise ValueError(f"“{line.strip()}” has something that is not a number")
    return out


def parse_numbers(text):
    try: return [float(t) for t in re.split(r"[,;\s]+", text.strip()) if t]
    except ValueError: raise ValueError("the list has something that is not a number")


def summary(v):
    n = len(v); s = sorted(v); mean = sum(v) / n
    var = sum((x - mean) ** 2 for x in v) / (n - 1) if n > 1 else 0.0
    med = s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2
    return dict(n=n, mean=mean, sd=math.sqrt(var), median=med, min=s[0], max=s[-1])


def regression(pts):
    """Least-squares line y = m x + c: (m, c, r2, r). Raises ValueError when x never changes."""
    n = len(pts); mx = sum(p[0] for p in pts) / n; my = sum(p[1] for p in pts) / n
    sxx = sum((p[0] - mx) ** 2 for p in pts); syy = sum((p[1] - my) ** 2 for p in pts); sxy = sum((p[0] - mx) * (p[1] - my) for p in pts)
    if sxx == 0: raise ValueError("all the x values are the same, so there is no line")
    m = sxy / sxx; r = sxy / math.sqrt(sxx * syy) if syy else 1.0
    return m, my - m * mx, r * r, r
