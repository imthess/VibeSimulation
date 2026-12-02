"""dy/dx = f(x, y): Euler and Runge-Kutta (RK4) paths, used to draw slope fields and solution curves."""
import math


def euler(f, x0, y0, x1, n):
    h = (x1 - x0) / n; pts = [(x0, y0)]; x, y = x0, y0
    for _ in range(n):
        s = f(x, y)
        if not math.isfinite(s): break
        y += h * s; x += h; pts.append((x, y))
    return pts


def rk4(f, x0, y0, x1, n):
    h = (x1 - x0) / n; pts = [(x0, y0)]; x, y = x0, y0
    for _ in range(n):
        k1 = f(x, y); k2 = f(x + h / 2, y + h * k1 / 2); k3 = f(x + h / 2, y + h * k2 / 2); k4 = f(x + h, y + h * k3)
        d = (k1 + 2 * k2 + 2 * k3 + k4) / 6
        if not math.isfinite(d) or abs(y) > 1e9: break
        y += h * d; x += h; pts.append((x, y))
    return pts
