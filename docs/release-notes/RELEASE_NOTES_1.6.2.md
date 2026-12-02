# VibeSimulation 1.6.2

**New: a Calculator (inspired by Qalculate!) and five calculator tools in the Mathematics tab** (31 topics now; the Calculator opens first).

- **Calculator**: one box with a live preview, a keypad, a clickable history (kept between sessions), variables (`a := 5`, and `ans`) and a Plot button for formulas in x. It works with **exact fractions** (`1/3 + 1/6`, `0.1 + 0.2 = 0.3`), **units** (`5 km to mi`, `5 km/h to m/s`, `3 h + 20 min to s`, `72 °F to °C`, about 150 units with SI prefixes, GiB/MiB …), **percent** (`200 + 10%`, `15% of 80`), **number bases** (`255 to hex`, `0xFF + 0b101`, `to bin`, `to oct`, `to roman`, `to fraction`, `to sci`), **complex numbers** (`sqrt(-4)`, `e^(i*pi)`), **equations** (`2x + 1 = 7`, `x^2 - 5x + 6 = 0`, `solve(x + y = 3, x - y = 1)`; quadratics come out exactly, e.g. `(-1 ± √5) / 2`), and **calculus and sums** (`diff(x^3, x)`, `integrate(x^2, x, 0, 3)`, `integrate(sin(x), x)`, `sum(k^2, k, 1, 10)`, `limit(sin(x)/x, x, 0)`), plus `factor(360)`, `isprime`, `gcd`, `lcm`, `binomial`, `mean`, `median`, `stdev` and more. Angles can be radians, degrees or gradians; digits 6 to 20.
- **Unit conversion**: value, from, to; a table of the same quantity in every common unit and a log-scale bar chart.
- **Number bases & floating point**: the 64 bits of a double (sign, exponent, mantissa) and of a 32-bit float, the exact stored value, hex, octal and binary. Shows why 0.1 is not exact.
- **Equation solver**: both sides drawn as curves, solutions at the crossings, exact answers for linear and quadratic equations.
- **Integrals**: symbolic antiderivative for common cases (powers, sums, exp, sin, cos, 1/x, 1/(1+x²), sqrt, linear insides) and the definite integral as a shaded area, with the antiderivative drawn.
- **Number theory & primes**: factorisation (also big numbers), divisors, totient, gcd/lcm and the prime sieve as a grid.
- The topic list now scrolls. Written from scratch in Python; Qalculate! (GPL) was used only as a feature and layout reference, and none of its code is included.
- Limits: arithmetic is exact for whole numbers and fractions, and uses 15-digit floating point for irrational results (sqrt(2), sin, ln ...); there is no arbitrary-precision mode and no live currency rates.
- Tests: `dev/maths_test.py` now checks about 70 calculator results against known answers, number theory and every new topic; `dev/guitest69.py` drives the calculator (preview, history, keypad, variables, angle modes, plot).
