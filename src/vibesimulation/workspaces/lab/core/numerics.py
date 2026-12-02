"""Numerical methods for the Lab: polynomials, interpolation, integration, root finding, optimisation, curve fitting, ODE solvers, FFT, filters, distributions."""
import cmath
import math

from . import ops
from .builtins import bi, integer, mat, scal, slices, text, vals
from .interp import REG
from .ops import as_mat, mapm
from .values import Handle, LabError, Mat, Struct, clean

INF, NAN = math.inf, math.nan


def fx(it, f, x):
    """f(x) -> float for a scalar x"""
    r = it.call1(f, Mat.scalar(x)); m = as_mat(r)
    if m.n < 1: raise LabError("The function returned no value.")
    v = m.d[0]; return v.real if isinstance(v, complex) and abs(v.imag) < 1e-14 else v



# ---------- polynomials
@bi("polyval")
def f_polyval(it, a, n):
    p = vals(a[0])
    def ev(x):
        r = 0.0
        for c in p: r = r * x + c
        return r
    return mapm(a[1], ev)
@bi("polyfit")
def f_polyfit(it, a, n):
    x, y, d = vals(a[0]), vals(a[1]), integer(a[2])
    if len(x) != len(y): raise LabError("polyfit: x and y must be the same length.")
    if len(x) <= d: it.warn("Polynomial is not unique; degree >= number of data points.")
    mu = sum(x) / len(x); sd = math.sqrt(sum((v - mu) ** 2 for v in x) / max(len(x) - 1, 1)) or 1.0
    V = Mat(len(x), d + 1, [((xi - mu) / sd) ** (d - j) for j in range(d + 1) for xi in x])
    c = ops.qr_lstsq(V, Mat.col(y)).d
    # convert from the scaled variable back to x (stable for moderate degrees)
    poly = [0.0] * (d + 1)
    for j, cj in enumerate(c):
        pw = d - j; base = [1.0]
        for _ in range(pw): base = [b for b in _polymul(base, [1 / sd, -mu / sd])]
        for k, bk in enumerate(base): poly[d - (len(base) - 1) + k] += cj * bk
    out = Mat.row(poly)
    if n > 1:
        resid = [yi - sum(pc * xi ** (d - k) for k, pc in enumerate(poly)) for xi, yi in zip(x, y)]
        S = Struct({"normr": Mat.scalar(math.sqrt(sum(r * r for r in resid))), "df": Mat.scalar(float(len(x) - d - 1))}); return out, S
    return out


def _polymul(a, b):
    out = [0.0] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b): out[i + j] += x * y
    return out


@bi("conv")
def f_conv(it, a, n):
    r = _polymul(vals(a[0]), vals(a[1])); return Mat.col(r) if mat(a[0]).c == 1 and mat(a[0]).r > 1 else Mat.row(r)
@bi("deconv")
def f_deconv(it, a, n):
    b, d = list(vals(a[0])), vals(a[1]); q = []
    for i in range(len(b) - len(d) + 1):
        c = b[i] / d[0]; q.append(c)
        for j, dj in enumerate(d): b[i + j] -= c * dj
    return Mat.row(q), Mat.row(b)
@bi("poly")
def f_poly(it, a, n):
    m = mat(a[0])
    if m.r == m.c and m.n > 1: r = list(vals(REG["eig"](it, [m], 1)))
    else: r = list(m.d)
    c = [1.0]
    for z in r: c = [x - z * y for x, y in zip(c + [0.0], [0.0] + c)]
    return Mat.row([clean(v) for v in c])
@bi("roots")
def f_roots(it, a, n):
    p = list(vals(a[0]))
    while p and p[0] == 0: p.pop(0)
    z = 0
    while p and p[-1] == 0: p.pop(); z += 1
    d = len(p) - 1
    if d < 1: return Mat.col([0.0] * z) if z else Mat(0, 0, [])
    C = Mat(d, d, [(-p[1 + i] / p[0] if j == 0 else (1.0 if i == j - 1 else 0.0)) for j in range(d) for i in range(d)])
    from .builtins import eig_general
    ev = eig_general(C); ev = [(v.real if abs(v.imag) < 1e-9 * (abs(v) + 1) else v) for v in ev]
    ev.sort(key=lambda v: (-(v.real if isinstance(v, complex) else v), -(v.imag if isinstance(v, complex) else 0)))
    return Mat.col(ev + [0.0] * z)
@bi("polyder")
def f_polyder(it, a, n): p = vals(a[0]); d = len(p) - 1; return Mat.row([c * (d - k) for k, c in enumerate(p[:-1])] or [0.0])
@bi("polyint")
def f_polyint(it, a, n): p = vals(a[0]); d = len(p); return Mat.row([c / (d - k) for k, c in enumerate(p)] + [0.0])


# ---------- interpolation, integration of data
@bi("interp1")
def f_interp1(it, a, n):
    x, y = vals(a[0]), vals(a[1]); method = next((v.lower() for v in a[3:] if isinstance(v, str)), "linear"); extrap = any(isinstance(v, str) and v == "extrap" for v in a[3:])
    order = sorted(range(len(x)), key=lambda k: x[k]); x = [x[k] for k in order]; y = [y[k] for k in order]
    if method in ("spline", "cubic", "pchip"): M = _spline_second(x, y)
    def ev(q):
        if q != q: return NAN
        if (q < x[0] or q > x[-1]) and not extrap: return NAN
        lo, hi = 0, len(x) - 2
        while lo < hi:
            mid = (lo + hi) // 2
            if x[mid + 1] < q: lo = mid + 1
            else: hi = mid
        k = lo; h = x[k + 1] - x[k]; t = (q - x[k]) / h
        if method == "nearest": return y[k] if t < 0.5 else y[k + 1]
        if method == "previous": return y[k] if q < x[k + 1] else y[k + 1]
        if method == "next": return y[k + 1] if q > x[k] else y[k]
        if method in ("spline", "cubic", "pchip"):
            A_, B_ = (x[k + 1] - q) / h, (q - x[k]) / h
            return A_ * y[k] + B_ * y[k + 1] + ((A_ ** 3 - A_) * M[k] + (B_ ** 3 - B_) * M[k + 1]) * h * h / 6
        return y[k] + (y[k + 1] - y[k]) * t
    return mapm(a[2], ev)


def _spline_second(x, y):
    n = len(x); M = [0.0] * n
    if n < 3: return M
    A = Mat(n - 2, n - 2, [0.0] * ((n - 2) ** 2)); r = []
    for i in range(1, n - 1):
        h0, h1 = x[i] - x[i - 1], x[i + 1] - x[i]
        if i > 1: A.put(i - 1, i - 2, h0)
        A.put(i - 1, i - 1, 2 * (h0 + h1))
        if i < n - 2: A.put(i - 1, i, h1)
        r.append(6 * ((y[i + 1] - y[i]) / h1 - (y[i] - y[i - 1]) / h0))
    sol, _ = ops.lu_solve(A, Mat.col(r)); return [0.0] + list(sol.d) + [0.0]


@bi("trapz")
def f_trapz(it, a, n):
    if len(a) == 1: y = vals(a[0]); return Mat.scalar(sum((y[i] + y[i + 1]) / 2 for i in range(len(y) - 1)))
    x, y = vals(a[0]), vals(a[1]); return Mat.scalar(sum((x[i + 1] - x[i]) * (y[i] + y[i + 1]) / 2 for i in range(len(y) - 1)))
@bi("cumtrapz")
def f_cumtrapz(it, a, n):
    if len(a) == 1: y = vals(a[0]); x = [float(i) for i in range(len(y))]
    else: x, y = vals(a[0]), vals(a[1])
    out = [0.0]
    for i in range(len(y) - 1): out.append(out[-1] + (x[i + 1] - x[i]) * (y[i] + y[i + 1]) / 2)
    return Mat.row(out) if mat(a[-1]).r == 1 else Mat.col(out)
@bi("gradient")
def f_gradient(it, a, n):
    y = vals(a[0]); h = scal(a[1]) if len(a) > 1 and mat(a[1]).n == 1 else 1.0; xs = vals(a[1]) if len(a) > 1 and mat(a[1]).n > 1 else [i * h for i in range(len(y))]; k = len(y)
    g = [(y[1] - y[0]) / (xs[1] - xs[0])] + [(y[i + 1] - y[i - 1]) / (xs[i + 1] - xs[i - 1]) for i in range(1, k - 1)] + [(y[-1] - y[-2]) / (xs[-1] - xs[-2])]
    return Mat(mat(a[0]).r, mat(a[0]).c, g)


# ---------- adaptive quadrature (Gauss-Kronrod 7-15)
XGK = (0.991455371120813, 0.949107912342759, 0.864864423359769, 0.741531185599394, 0.586087235467691, 0.405845151377397, 0.207784955007898, 0.0)
WGK = (0.022935322010529, 0.063092092629979, 0.104790010322250, 0.140653259715525, 0.169004726639267, 0.190350578064785, 0.204432940075298, 0.209482141084728)
WG = (0.129484966168870, 0.279705391489277, 0.381830050505119, 0.417959183673469)


def gk15(f, a, b):
    c, h = (a + b) / 2, (b - a) / 2; fc = f(c); rk = fc * WGK[7]; rg = fc * WG[3]
    for j in range(7):
        dx = h * XGK[j]; f1, f2 = f(c - dx), f(c + dx); rk += WGK[j] * (f1 + f2)
        if j % 2 == 1: rg += WG[j // 2] * (f1 + f2)
    return rk * h, abs((rk - rg) * h)


def quad(f, a, b, tol=1e-10, depth=0, limit=60):
    if a == b: return 0.0
    flip = 1
    if b < a: a, b, flip = b, a, -1
    ta, tb = a, b; g = f
    if math.isinf(a) or math.isinf(b):
        if math.isinf(a) and math.isinf(b): g = lambda t: f(t / (1 - t * t)) * (1 + t * t) / (1 - t * t) ** 2; ta, tb = -1 + 1e-12, 1 - 1e-12
        elif math.isinf(b): g = lambda t: f(a + t / (1 - t)) / (1 - t) ** 2; ta, tb = 0.0, 1 - 1e-12
        else: g = lambda t: f(b - (1 - t) / t) / t ** 2; ta, tb = 1e-12, 1.0
    segs = [(ta, tb)]; total = 0.0; err = 0.0; work = [(ta, tb) + gk15(g, ta, tb)]
    for _ in range(2000):
        work.sort(key=lambda s: -s[3]); tot_err = sum(s[3] for s in work); tot = sum(s[2] for s in work)
        if tot_err <= max(tol, 1e-10 * abs(tot)) or len(work) > 700: break
        lo, hi, val, e = work.pop(0); mid = (lo + hi) / 2
        work.append((lo, mid) + gk15(g, lo, mid)); work.append((mid, hi) + gk15(g, mid, hi))
    return flip * sum(s[2] for s in work)


@bi("integral", "quad", "quadgk", "quadl", "quadv")
def f_integral(it, a, n):
    f = a[0]; lo, hi = scal(a[1]), scal(a[2])
    def g(x):
        v = it.call1(f, Mat.scalar(x)); m = as_mat(v)
        if m.n != 1: raise LabError("The integrand must return a scalar for a scalar input.")
        return m.d[0]
    r = quad(g, lo, hi)
    if any(isinstance(v, complex) for v in [r]): return Mat.scalar(clean(r))
    return Mat.scalar(r)
@bi("integral2", "dblquad")
def f_integral2(it, a, n):
    f = a[0]; x0, x1, y0, y1 = (scal(v) for v in a[1:5])
    def inner(x):
        return quad(lambda y: as_mat(it.call1(f, Mat.scalar(x), Mat.scalar(y))).d[0], y0, y1, 1e-8)
    return Mat.scalar(quad(inner, x0, x1, 1e-8))
Interp_call1_patch = None


# ---------- roots and optimisation
@bi("fzero")
def f_fzero(it, a, n):
    f = a[0]; x0 = mat(a[1]); g = lambda x: fx(it, f, x)
    if x0.n >= 2: lo, hi = x0.d[0].real, x0.d[1].real; flo, fhi = g(lo), g(hi)
    else:
        x = x0.d[0].real; fx0 = g(x)
        if fx0 == 0: return (Mat.scalar(x), Mat.scalar(0.0), Mat.scalar(1.0)) if n > 1 else Mat.scalar(x)
        d = max(abs(x) * 0.02, 0.02); lo = hi = None
        for k in range(60):
            for xx in (x - d, x + d):
                fv = g(xx)
                if fv == 0 or (fv > 0) != (fx0 > 0): lo, hi, flo, fhi = (x, xx, fx0, fv) if xx > x else (xx, x, fv, fx0); break
            if lo is not None: break
            d *= 1.6
        if lo is None: raise LabError("fzero could not find an interval where the function changes sign.")
    if flo * fhi > 0: raise LabError("The function values at the interval endpoints must differ in sign.")
    a_, b_, fa, fb = lo, hi, flo, fhi; c, fc = a_, fa; d = e = b_ - a_
    for _ in range(200):
        if (fb > 0) == (fc > 0): c, fc = a_, fa; d = e = b_ - a_
        if abs(fc) < abs(fb): a_, b_, c, fa, fb, fc = b_, c, b_, fb, fc, fb
        tol = 2 * 2.2e-16 * abs(b_) + 1e-16; m = (c - b_) / 2
        if abs(m) <= tol or fb == 0: break
        if abs(e) < tol or abs(fa) <= abs(fb): d = e = m
        else:
            s = fb / fa
            if a_ == c: p, q = 2 * m * s, 1 - s
            else: q_, r_ = fa / fc, fb / fc; p = s * (2 * m * q_ * (q_ - r_) - (b_ - a_) * (r_ - 1)); q = (q_ - 1) * (r_ - 1) * (s - 1)
            if p > 0: q = -q
            p = abs(p)
            if 2 * p < min(3 * m * q - abs(tol * q), abs(e * q)): e, d = d, p / q
            else: d = e = m
        a_, fa = b_, fb
        b_ += d if abs(d) > tol else math.copysign(tol, m); fb = g(b_)
    return (Mat.scalar(b_), Mat.scalar(fb), Mat.scalar(1.0)) if n > 1 else Mat.scalar(b_)
@bi("fminbnd")
def f_fminbnd(it, a, n):
    f = lambda x: fx(it, a[0], x); lo, hi = scal(a[1]), scal(a[2]); g = (math.sqrt(5) - 1) / 2; c, d = hi - g * (hi - lo), lo + g * (hi - lo); fc, fd = f(c), f(d)
    for _ in range(200):
        if abs(hi - lo) < 1e-10: break
        if fc < fd: hi, d, fd = d, c, fc; c = hi - g * (hi - lo); fc = f(c)
        else: lo, c, fc = c, d, fd; d = lo + g * (hi - lo); fd = f(d)
    x = (lo + hi) / 2; return (Mat.scalar(x), Mat.scalar(f(x))) if n > 1 else Mat.scalar(x)
@bi("fminsearch", "fminunc")
def f_fminsearch(it, a, n):
    x0 = mat(a[1]); shape = (x0.r, x0.c); k = x0.n
    def f(v): return as_mat(it.call1(a[0], Mat(shape[0], shape[1], list(v)))).d[0].real
    pts = [list(x0.d)] + [[x0.d[j] + (0.05 * x0.d[j] if x0.d[j] != 0 else 0.00025) if j == i else x0.d[j] for j in range(k)] for i in range(k)]; fv = [f(p) for p in pts]
    for _ in range(200 * k * 3):
        order = sorted(range(k + 1), key=lambda i: fv[i]); pts = [pts[i] for i in order]; fv = [fv[i] for i in order]
        if max(abs(fv[i] - fv[0]) for i in range(1, k + 1)) <= 1e-10 and max(abs(pts[i][j] - pts[0][j]) for i in range(1, k + 1) for j in range(k)) <= 1e-9: break
        cen = [sum(p[j] for p in pts[:-1]) / k for j in range(k)]
        xr = [cen[j] + (cen[j] - pts[-1][j]) for j in range(k)]; fr = f(xr)
        if fr < fv[0]:
            xe = [cen[j] + 2 * (cen[j] - pts[-1][j]) for j in range(k)]; fe = f(xe)
            if fe < fr: pts[-1], fv[-1] = xe, fe
            else: pts[-1], fv[-1] = xr, fr
        elif fr < fv[-2]: pts[-1], fv[-1] = xr, fr
        else:
            xc = [cen[j] + 0.5 * ((xr if fr < fv[-1] else pts[-1])[j] - cen[j]) for j in range(k)]; fc = f(xc)
            if fc < min(fr, fv[-1]): pts[-1], fv[-1] = xc, fc
            else:
                for i in range(1, k + 1): pts[i] = [pts[0][j] + 0.5 * (pts[i][j] - pts[0][j]) for j in range(k)]; fv[i] = f(pts[i])
    i = min(range(k + 1), key=lambda i: fv[i]); x = Mat(shape[0], shape[1], pts[i]); return (x, Mat.scalar(fv[i])) if n > 1 else x
def jac(it, f, x, shape):
    f0 = as_mat(it.call1(f, Mat(shape[0], shape[1], list(x)))); m = f0.n; J = [[0.0] * len(x) for _ in range(m)]
    for j in range(len(x)):
        h = 1e-7 * max(abs(x[j]), 1.0); xp = list(x); xp[j] += h; fp = as_mat(it.call1(f, Mat(shape[0], shape[1], xp)))
        for i in range(m): J[i][j] = (fp.d[i] - f0.d[i]) / h
    return f0, Mat.rows(J)
@bi("fsolve")
def f_fsolve(it, a, n):
    x0 = mat(a[1]); shape = (x0.r, x0.c); x = list(x0.d)
    for _ in range(100):
        f0, J = jac(it, a[0], x, shape); res = max(abs(v) for v in f0.d)
        if res < 1e-12: break
        step = ops.solve(J, Mat.col([-v for v in f0.d]))
        lam = 1.0; base = sum(abs(v) ** 2 for v in f0.d)
        for _ in range(20):
            xn = [xi + lam * s for xi, s in zip(x, step.d)]
            if sum(abs(v) ** 2 for v in as_mat(it.call1(a[0], Mat(shape[0], shape[1], xn))).d) < base: break
            lam /= 2
        x = xn
    xs = Mat(shape[0], shape[1], x); return (xs, as_mat(it.call1(a[0], xs))) if n > 1 else xs
@bi("lsqnonlin", "lsqcurvefit")
def f_lsqnonlin(it, a, n):
    if "lsqcurvefit" in (getattr(a[0], "name", None) or "") : pass
    curve = len(a) >= 4 and isinstance(a[2], Mat) and isinstance(a[3], Mat) and a[0] is not None and not (isinstance(a[1], Mat) and a[1].n == 0 and False)
    if curve and not (isinstance(a[0], Handle) and len(a[0].params or []) == 1 and len(a) == 2):
        fun, p0, xd, yd = a[0], mat(a[1]), mat(a[2]), mat(a[3])
        res = lambda p: [u - v for u, v in zip(as_mat(it.call1(fun, Mat(p0.r, p0.c, list(p)), xd)).d, yd.d)]
    else:
        fun, p0 = a[0], mat(a[1]); res = lambda p: list(as_mat(it.call1(fun, Mat(p0.r, p0.c, list(p)))).d)
    p = list(p0.d); lam = 1e-3; r = res(p); cost = sum(v * v for v in r)
    for _ in range(200):
        J = [[0.0] * len(p) for _ in r]
        for j in range(len(p)):
            h = 1e-7 * max(abs(p[j]), 1.0); pp = list(p); pp[j] += h; rp = res(pp)
            for i in range(len(r)): J[i][j] = (rp[i] - r[i]) / h
        Jm = Mat.rows(J); JtJ = ops.matmul(Jm.T(), Jm); g = ops.matmul(Jm.T(), Mat.col(r)); improved = False
        for _ in range(20):
            Ad = Mat(JtJ.r, JtJ.c, [JtJ.d[i + j * JtJ.r] + (lam * max(JtJ.get(i, i), 1e-12) if i == j else 0) for j in range(JtJ.c) for i in range(JtJ.r)])
            step, _s = ops.lu_solve(Ad, Mat.col([-v for v in g.d])); pn = [pi + s for pi, s in zip(p, step.d)]; rn = res(pn); cn = sum(v * v for v in rn)
            if cn < cost: improved = True; break
            lam *= 10
        if not improved: break
        done = abs(cost - cn) < 1e-14 * (cost + 1e-30); p, r, cost, lam = pn, rn, cn, max(lam / 10, 1e-12)
        if done: break
    x = Mat(p0.r, p0.c, p); return (x, Mat.scalar(cost)) if n > 1 else x


# ---------- ODE solvers
def _ode_args(it, a):
    f, ts, y0 = a[0], vals(a[1]), mat(a[2]); opts = a[3] if len(a) > 3 and isinstance(a[3], Struct) else Struct()
    g = lambda k, d: scal(opts.f[k]) if k in opts.f and isinstance(opts.f[k], Mat) and opts.f[k].n else d
    return f, ts, list(y0.d), g("RelTol", 1e-3), g("AbsTol", 1e-6), g("MaxStep", INF), g("InitialStep", 0.0)


def _fy(it, f, t, y, extra=()):
    r = as_mat(it.call(f, [Mat.scalar(t), Mat.col(y)], 1)[0])
    if r.n != len(y): raise LabError(f"The ODE function must return a vector with {len(y)} elements (it returned {r.n}).")
    return [v.real if isinstance(v, complex) else v for v in r.d]


def _output(ts, T, Y, y0):
    if len(ts) <= 2: return Mat.col(T), Mat.rows(Y)
    out, k = [], 0
    for t in ts:
        while k < len(T) - 2 and T[k + 1] < t: k += 1
        if T[k + 1] == T[k]: out.append(Y[k]); continue
        s = (t - T[k]) / (T[k + 1] - T[k]); out.append([Y[k][j] + s * (Y[k + 1][j] - Y[k][j]) for j in range(len(y0))])
    return Mat.col(list(ts)), Mat.rows(out)


def _rk_solve(it, a, n, tableau):
    f, ts, y0, rtol, atol, hmax, h0 = _ode_args(it, a); t0, tf = ts[0], ts[-1]; direction = 1 if tf >= t0 else -1
    A_, B_, C_, E_, order = tableau[:5]; s = len(C_); t, y = t0, list(y0); T, Y = [t], [list(y)]
    k1 = _fy(it, f, t, y); span = abs(tf - t0); F = [k1]
    h = h0 or min(span / 10, hmax, max(1e-6 * span, 0.1 * (rtol ** (1 / (order + 1))) * span))
    steps = 0
    while (tf - t) * direction > 1e-14 * max(1, abs(tf)):
        if it.stop: raise LabError("stopped")
        h = min(h, hmax, abs(tf - t)); hh = h * direction
        ks = [k1]
        for i in range(1, s):
            yi = [y[j] + hh * sum(A_[i][q] * ks[q][j] for q in range(i)) for j in range(len(y))]; ks.append(_fy(it, f, t + C_[i] * hh, yi))
        ynew = [y[j] + hh * sum(A_[s - 1][q] * ks[q][j] for q in range(s)) for j in range(len(y))] if tableau[5] else None
        ynew = [y[j] + hh * sum(B_[q] * ks[q][j] for q in range(s)) for j in range(len(y))]
        err = 0.0
        for j in range(len(y)):
            e = abs(hh * sum(E_[q] * ks[q][j] for q in range(s))); sc = atol + rtol * max(abs(y[j]), abs(ynew[j])); err = max(err, e / sc)
        if err <= 1.0 or h < 1e-14 * max(1, abs(t)):
            t += hh; y = ynew; T.append(t); Y.append(list(y)); steps += 1; k1 = ks[-1] if tableau[5] else _fy(it, f, t, y); F.append(k1)
            if steps > 200000: raise LabError("ode solver: too many steps (the problem may be stiff: try ode15s).")
        h = h * min(5.0, max(0.2, 0.9 * (1 / max(err, 1e-10)) ** (1 / (order + 1))))
    if len(ts) <= 2 and len(T) > 1:                       # Refine = 4: three extra points per step from a cubic Hermite curve, so the plot looks smooth
        T2, Y2 = [T[0]], [Y[0]]
        for k in range(len(T) - 1):
            h = T[k + 1] - T[k]
            for q in (0.25, 0.5, 0.75):
                h00, h10, h01, h11 = 2 * q ** 3 - 3 * q * q + 1, q ** 3 - 2 * q * q + q, -2 * q ** 3 + 3 * q * q, q ** 3 - q * q
                T2.append(T[k] + q * h); Y2.append([h00 * Y[k][j] + h10 * h * F[k][j] + h01 * Y[k + 1][j] + h11 * h * F[k + 1][j] for j in range(len(y0))])
            T2.append(T[k + 1]); Y2.append(Y[k + 1])
        T, Y = T2, Y2
    t_out, y_out = _output(ts, T, Y, y0)
    return t_out, y_out


DP = ([[], [1 / 5], [3 / 40, 9 / 40], [44 / 45, -56 / 15, 32 / 9], [19372 / 6561, -25360 / 2187, 64448 / 6561, -212 / 729], [9017 / 3168, -355 / 33, 46732 / 5247, 49 / 176, -5103 / 18656], [35 / 384, 0, 500 / 1113, 125 / 192, -2187 / 6784, 11 / 84]],
      [35 / 384, 0, 500 / 1113, 125 / 192, -2187 / 6784, 11 / 84, 0], [0, 1 / 5, 3 / 10, 4 / 5, 8 / 9, 1, 1],
      [35 / 384 - 5179 / 57600, 0, 500 / 1113 - 7571 / 16695, 125 / 192 - 393 / 640, -2187 / 6784 + 92097 / 339200, 11 / 84 - 187 / 2100, -1 / 40], 4, True)
BS = ([[], [1 / 2], [0, 3 / 4], [2 / 9, 1 / 3, 4 / 9]], [2 / 9, 1 / 3, 4 / 9, 0], [0, 1 / 2, 3 / 4, 1], [2 / 9 - 7 / 24, 1 / 3 - 1 / 4, 4 / 9 - 1 / 3, -1 / 8], 2, True)
DP = (DP[0], DP[1], DP[2], DP[3], DP[4], DP[5])


def _ode45(it, a, n):
    A7 = DP[0]; tab = ([row + [0.0] * (7 - len(row)) for row in A7], DP[1], DP[2], DP[3], 4, True)
    T, Y = _rk_solve(it, a, n, tab); return (T, Y) if n >= 2 else Struct({"x": T.T(), "y": Y.T()})


@bi("ode45", "ode113")
def f_ode45(it, a, n): return _ode45(it, a, max(n, 2))
@bi("ode23")
def f_ode23(it, a, n):
    A4 = [row + [0.0] * (4 - len(row)) for row in BS[0]] + []; A4 = [row + [0.0] * (4 - len(row)) for row in BS[0]]
    T, Y = _rk_solve(it, a, n, (A4, BS[1], BS[2], BS[3], 2, True)); return (T, Y) if n >= 2 else Struct({"x": T.T(), "y": Y.T()})


@bi("ode15s", "ode23s")
def f_ode15s(it, a, n):
    f, ts, y0, rtol, atol, hmax, h0 = _ode_args(it, a); t0, tf = ts[0], ts[-1]; t, y = t0, list(y0); T, Y = [t], [list(y)]; N = len(y); d = 1 / (2 + math.sqrt(2)); e32 = 6 + math.sqrt(2); span = tf - t0
    h = h0 or min(abs(span) / 100, hmax); steps = 0
    while t < tf - 1e-14 * max(1, abs(tf)):
        if it.stop: raise LabError("stopped")
        h = min(h, hmax, tf - t)
        F0 = _fy(it, f, t, y); J = [[0.0] * N for _ in range(N)]
        for j in range(N):
            dy = 1e-7 * max(abs(y[j]), 1e-3); yp = list(y); yp[j] += dy; Fp = _fy(it, f, t, yp)
            for i in range(N): J[i][j] = (Fp[i] - F0[i]) / dy
        dt = 1e-7 * max(abs(t), 1e-3); Ft = _fy(it, f, t + dt, y); dFdt = [(Ft[i] - F0[i]) / dt for i in range(N)]
        while True:
            W = Mat(N, N, [(1.0 if i == j else 0.0) - h * d * J[i][j] for j in range(N) for i in range(N)]); T_ = [h * d * v for v in dFdt]
            def sv(rhs): s_, _x = ops.lu_solve(W, Mat.col(rhs)); return list(s_.d)
            k1 = sv([F0[i] + T_[i] for i in range(N)]); yh = [y[i] + 0.5 * h * k1[i] for i in range(N)]; F1 = _fy(it, f, t + 0.5 * h, yh)
            k2 = [v + k for v, k in zip(sv([F1[i] - T_[i] for i in range(N)]), k1)]; ynew = [y[i] + h * k2[i] for i in range(N)]; F2 = _fy(it, f, t + h, ynew)
            k3 = sv([F2[i] - e32 * (k2[i] - F1[i]) - 2 * (k1[i] - F0[i]) + T_[i] for i in range(N)])
            err = max(abs(h / 6 * (k1[i] - 2 * k2[i] + k3[i])) / (atol + rtol * max(abs(y[i]), abs(ynew[i]))) for i in range(N))
            fac = min(5.0, max(0.2, 0.8 * (1 / max(err, 1e-10)) ** (1 / 3)))
            if err <= 1.0 or h < 1e-14: break
            h *= fac
        t += h; y = ynew; T.append(t); Y.append(list(y)); h *= fac; steps += 1
        if steps > 100000: raise LabError("ode15s: too many steps.")
    Tm, Ym = _output(ts, T, Y, y0); return (Tm, Ym) if n >= 2 else Struct({"x": Tm.T(), "y": Ym.T()})
@bi("odeset")
def f_odeset(it, a, n):
    s = Struct()
    for k in range(0, len(a) - 1, 2): s.f[text(a[k])] = a[k + 1]
    return s


# ---------- FFT and filters
def fft_list(x, inverse=False):
    n = len(x)
    if n <= 1: return list(x)
    if n & (n - 1) == 0:
        ev, od = fft_list(x[0::2], inverse), fft_list(x[1::2], inverse); sgn = 1 if inverse else -1
        tw = [cmath.exp(sgn * 2j * math.pi * k / n) * od[k] for k in range(n // 2)]
        return [ev[k] + tw[k] for k in range(n // 2)] + [ev[k] - tw[k] for k in range(n // 2)]
    sgn = 1 if inverse else -1; w = [cmath.exp(sgn * 2j * math.pi * k / n) for k in range(n)]
    return [sum(x[j] * w[(j * k) % n] for j in range(n)) for k in range(n)]


@bi("fft")
def f_fft(it, a, n):
    m = mat(a[0]); L = integer(a[1]) if len(a) > 1 and mat(a[1]).n == 1 else None
    def go(v): 
        v = list(v)
        if L is not None: v = (v + [0.0] * L)[:L]
        return [clean(complex(z)) for z in fft_list([complex(q) for q in v])]
    if m.is_vector or m.n == 1: r = go(m.d); return Mat(len(r), 1, r) if m.c == 1 and m.r > 1 else Mat(1, len(r), r)
    cols = [go(c) for c in slices(m, 0)]; return Mat(len(cols[0]), m.c, [v for c in cols for v in c])
@bi("ifft")
def f_ifft(it, a, n):
    m = mat(a[0]); v = [complex(z) for z in m.d]; r = [z / len(v) for z in fft_list(v, True)]
    real = all(abs(z.imag) < 1e-10 * (abs(z) + 1) for z in r); r = [z.real if real else z for z in r]; return Mat(m.r, m.c, r)
@bi("fftshift")
def f_fftshift(it, a, n): m = mat(a[0]); k = m.n; h = k // 2; return Mat(m.r, m.c, m.d[h:] + m.d[:h] if k % 2 == 0 else m.d[h + 1:] + m.d[:h + 1])
@bi("filter")
def f_filter(it, a, n):
    b, aa, x = vals(a[0]), vals(a[1]), vals(a[2]); y = []
    for k in range(len(x)):
        v = sum(b[j] * x[k - j] for j in range(len(b)) if k - j >= 0) - sum(aa[j] * y[k - j] for j in range(1, len(aa)) if k - j >= 0); y.append(v / aa[0])
    return Mat(mat(a[2]).r, mat(a[2]).c, y)
@bi("movmean")
def f_movmean(it, a, n):
    x = vals(a[0]); w = integer(a[1]); lo, hi = (w // 2, w // 2) if w % 2 else (w // 2, w // 2 - 1); out = []
    for k in range(len(x)): seg = x[max(0, k - lo):k + hi + 1]; out.append(sum(seg) / len(seg))
    return Mat(mat(a[0]).r, mat(a[0]).c, out)
@bi("hamming", "hann")
def f_window(it, a, n): k = integer(a[0]); return Mat.col([0.54 - 0.46 * math.cos(2 * math.pi * i / (k - 1)) for i in range(k)])
@bi("xcorr")
def f_xcorr(it, a, n):
    x = vals(a[0]); y = vals(a[1]) if len(a) > 1 and mat(a[1]).n > 1 else x; L = len(x); out = []
    for lag in range(-(L - 1), L): out.append(sum(x[i + lag] * y[i] for i in range(L) if 0 <= i + lag < len(x)))
    return Mat.row(out)


# ---------- distributions and tests
def ncdf(x): return 0.5 * math.erfc(-x / math.sqrt(2))
def ninv(p):
    if p <= 0: return -INF
    if p >= 1: return INF
    a_ = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02, 1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b_ = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02, 6.680131188771972e+01, -1.328068155288572e+01]
    c_ = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00, -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d_ = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00, 3.754408661907416e+00]
    if p < 0.02425: q = math.sqrt(-2 * math.log(p)); x = (((((c_[0] * q + c_[1]) * q + c_[2]) * q + c_[3]) * q + c_[4]) * q + c_[5]) / ((((d_[0] * q + d_[1]) * q + d_[2]) * q + d_[3]) * q + 1)
    elif p > 1 - 0.02425: q = math.sqrt(-2 * math.log(1 - p)); x = -(((((c_[0] * q + c_[1]) * q + c_[2]) * q + c_[3]) * q + c_[4]) * q + c_[5]) / ((((d_[0] * q + d_[1]) * q + d_[2]) * q + d_[3]) * q + 1)
    else:
        q = p - 0.5; r = q * q; x = (((((a_[0] * r + a_[1]) * r + a_[2]) * r + a_[3]) * r + a_[4]) * r + a_[5]) * q / (((((b_[0] * r + b_[1]) * r + b_[2]) * r + b_[3]) * r + b_[4]) * r + 1)
    e = ncdf(x) - p; u = e * math.sqrt(2 * math.pi) * math.exp(x * x / 2); return x - u / (1 + x * u / 2)


def _par(a, k, d): return scal(a[k]) if len(a) > k else d


REG["normpdf"] = lambda it, a, n: mapm(a[0], lambda x, mu=_par(a, 1, 0.0), sd=_par(a, 2, 1.0): math.exp(-0.5 * ((x - mu) / sd) ** 2) / (sd * math.sqrt(2 * math.pi)))
REG["normcdf"] = lambda it, a, n: mapm(a[0], lambda x, mu=_par(a, 1, 0.0), sd=_par(a, 2, 1.0): ncdf((x - mu) / sd))
REG["norminv"] = lambda it, a, n: mapm(a[0], lambda p, mu=_par(a, 1, 0.0), sd=_par(a, 2, 1.0): mu + sd * ninv(p))
REG["exppdf"] = lambda it, a, n: mapm(a[0], lambda x, mu=_par(a, 1, 1.0): math.exp(-x / mu) / mu if x >= 0 else 0.0)
REG["expcdf"] = lambda it, a, n: mapm(a[0], lambda x, mu=_par(a, 1, 1.0): 1 - math.exp(-x / mu) if x >= 0 else 0.0)
REG["unifpdf"] = lambda it, a, n: mapm(a[0], lambda x, lo=_par(a, 1, 0.0), hi=_par(a, 2, 1.0): 1 / (hi - lo) if lo <= x <= hi else 0.0)
REG["unifcdf"] = lambda it, a, n: mapm(a[0], lambda x, lo=_par(a, 1, 0.0), hi=_par(a, 2, 1.0): min(1.0, max(0.0, (x - lo) / (hi - lo))))
REG["binopdf"] = lambda it, a, n: mapm(a[0], lambda k, N=_par(a, 1, 1), p=_par(a, 2, 0.5): math.comb(int(N), int(k)) * p ** k * (1 - p) ** (N - k) if 0 <= k <= N and k == int(k) else 0.0)
REG["poisspdf"] = lambda it, a, n: mapm(a[0], lambda k, lam=_par(a, 1, 1.0): math.exp(-lam) * lam ** k / math.factorial(int(k)) if k >= 0 and k == int(k) else 0.0)
REG["normrnd"] = lambda it, a, n: Mat(*(lambda r, c: (r, c, [_par(a, 0, 0.0) + _par(a, 1, 1.0) * it.rng.gauss(0, 1) for _ in range(r * c)]))(*_dims(a[2:])))
def _dims(a):
    from .builtins import dims_from
    return dims_from(list(a))


def betainc(x, a, b):
    """regularised incomplete beta by continued fraction"""
    if x <= 0: return 0.0
    if x >= 1: return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b); front = math.exp(lbeta + a * math.log(x) + b * math.log(1 - x))
    def cf(x, a, b):
        tiny = 1e-30; c, d = 1.0, 1 - (a + b) * x / (a + 1)
        d = 1 / (d if abs(d) > tiny else tiny); h = d
        for m in range(1, 300):
            m2 = 2 * m; aa = m * (b - m) * x / ((a + m2 - 1) * (a + m2)); d = 1 + aa * d; d = 1 / (d if abs(d) > tiny else tiny); c = 1 + aa / c; c = c if abs(c) > tiny else tiny; h *= d * c
            aa = -(a + m) * (a + b + m) * x / ((a + m2) * (a + m2 + 1)); d = 1 + aa * d; d = 1 / (d if abs(d) > tiny else tiny); c = 1 + aa / c; c = c if abs(c) > tiny else tiny; de = d * c; h *= de
            if abs(de - 1) < 1e-14: break
        return h
    return front * cf(x, a, b) / a if x < (a + 1) / (a + b + 2) else 1 - front * cf(1 - x, b, a) / b


def tcdf_(t, df): x = df / (df + t * t); p = 0.5 * betainc(x, df / 2, 0.5); return 1 - p if t > 0 else p
REG["tcdf"] = lambda it, a, n: mapm(a[0], lambda t, df=scal(a[1]): tcdf_(t, df))
REG["betainc"] = lambda it, a, n: mapm(a[0], lambda x, p=scal(a[1]), q=scal(a[2]): betainc(x, p, q))
REG["tinv"] = lambda it, a, n: mapm(a[0], lambda p, df=scal(a[1]): _bisect(lambda t: tcdf_(t, df), p))
def _bisect(F, p, lo=-1e3, hi=1e3):
    for _ in range(200):
        mid = (lo + hi) / 2
        if F(mid) < p: lo = mid
        else: hi = mid
    return (lo + hi) / 2


@bi("ttest")
def f_ttest(it, a, n):
    x = vals(a[0]); m0 = scal(a[1]) if len(a) > 1 and isinstance(a[1], Mat) else 0.0; k = len(x); mu = sum(x) / k; sd = math.sqrt(sum((v - mu) ** 2 for v in x) / (k - 1))
    t = (mu - m0) / (sd / math.sqrt(k)); p = 2 * (1 - tcdf_(abs(t), k - 1)); h = 1.0 if p < 0.05 else 0.0
    ci = (mu - _bisect(lambda q: tcdf_(q, k - 1), 0.975) * sd / math.sqrt(k), mu + _bisect(lambda q: tcdf_(q, k - 1), 0.975) * sd / math.sqrt(k))
    return Mat.scalar(h, "logical"), Mat.scalar(p), Mat.col(list(ci)), Struct({"tstat": Mat.scalar(t), "df": Mat.scalar(float(k - 1)), "sd": Mat.scalar(sd)})
@bi("ttest2")
def f_ttest2(it, a, n):
    x, y = vals(a[0]), vals(a[1]); n1, n2 = len(x), len(y); m1, m2 = sum(x) / n1, sum(y) / n2
    v1, v2 = sum((v - m1) ** 2 for v in x) / (n1 - 1), sum((v - m2) ** 2 for v in y) / (n2 - 1); sp = ((n1 - 1) * v1 + (n2 - 1) * v2) / (n1 + n2 - 2)
    t = (m1 - m2) / math.sqrt(sp * (1 / n1 + 1 / n2)); df = n1 + n2 - 2; p = 2 * (1 - tcdf_(abs(t), df))
    return Mat.scalar(1.0 if p < 0.05 else 0.0, "logical"), Mat.scalar(p), Mat.col([0.0, 0.0]), Struct({"tstat": Mat.scalar(t), "df": Mat.scalar(float(df))})
@bi("prctile")
def f_prctile(it, a, n): return _quant(a, 0.01)
@bi("quantile")
def f_quantile(it, a, n): return _quant(a, 1.0)
def _quant(a, scale):
    x = sorted(vals(a[0])); k = len(x); qs = vals(a[1])
    def q(p):
        pos = p * scale * k - 0.5
        if pos <= 0: return x[0]
        if pos >= k - 1: return x[-1]
        i = int(pos); return x[i] + (pos - i) * (x[i + 1] - x[i])
    return Mat.row([q(p) for p in qs])
