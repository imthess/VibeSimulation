"""Whole-number helpers: primes, factoring, divisors, totient, Fibonacci."""
import math


def is_prime(n):
    if n < 2: return False
    for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):
        if n % p == 0: return n == p
    d, s = n - 1, 0
    while d % 2 == 0: d //= 2; s += 1
    for a in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37):                 # deterministic for every n below 3.3e24
        x = pow(a, d, n)
        if x in (1, n - 1): continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1: break
        else: return False
    return True


def next_prime(n):
    n += 1
    while not is_prime(n): n += 1
    return n


def nth_prime(k):
    if k < 1 or k > 200000: raise ValueError("prime(n): n from 1 to 200000")
    p = 1
    for _ in range(k): p = next_prime(p)
    return p


def factorize(n):
    """{prime: exponent}. Trial division, then Pollard's rho for big cofactors."""
    n = abs(int(n))
    if n < 2: return {}
    out = {}
    for p in (2, 3, 5):
        while n % p == 0: out[p] = out.get(p, 0) + 1; n //= p
    f = 7
    while f * f <= n and f < 20000:
        while n % f == 0: out[f] = out.get(f, 0) + 1; n //= f
        f += 2
    def rho(m):
        if m % 2 == 0: return 2
        c = 1
        while True:
            x = y = 2; d = 1
            while d == 1: x = (x * x + c) % m; y = (y * y + c) % m; y = (y * y + c) % m; d = math.gcd(abs(x - y), m)
            if d != m: return d
            c += 1
    def go(m):
        if m == 1: return
        if is_prime(m): out[m] = out.get(m, 0) + 1; return
        d = rho(m); go(d); go(m // d)
    go(n); return dict(sorted(out.items()))


def factor_text(n):
    if abs(n) < 2: return str(n)
    f = factorize(n); return f"{n} = " + " × ".join(str(p) if e == 1 else f"{p}^{e}" for p, e in f.items()) + ("  (prime)" if len(f) == 1 and list(f.values())[0] == 1 else "")


def divisors(n):
    n = abs(int(n)); ds = [1]
    for p, e in factorize(n).items(): ds = [d * p ** k for d in ds for k in range(e + 1)]
    return sorted(ds)


def totient(n):
    r = n
    for p in factorize(n): r -= r // p
    return r


def fib(n):
    if n < 0 or n > 100000: raise ValueError("fib(n): n from 0 to 100000")
    a, b = 0, 1
    for _ in range(n): a, b = b, a + b
    return a
