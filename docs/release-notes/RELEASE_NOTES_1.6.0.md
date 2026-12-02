# VibeSimulation 1.6.0

**New: the Mathematics tab (∑ icon, Ctrl+7).** Solve maths problems and see them: every topic draws a graph or picture and writes the working-out under it.

Topics (17, each with examples, a slider and, for many, a Play button that animates it):
- **Functions & calculus**: function plotter (up to three curves, constants a, b, c), derivative and tangent line (with the symbolic derivative), area under a curve (left / right / midpoint / trapezoid pieces against the accurate value), Newton's method, quadratic and its roots.
- **Geometry & algebra**: unit circle with sine and cosine waves, parametric curves, polar curves, a 2x2 matrix as a transformation (grid, unit square, determinant, eigen-directions, inverse), linear equations by elimination with every step (2 to 4 unknowns; two unknowns are drawn as lines).
- **Probability & data**: normal distribution with a shaded range, binomial and Poisson bars with the bell curve laid over, best-fit line through your points, estimating pi with random darts.
- **Series & equations**: Taylor polynomials, Fourier series (square, sawtooth, triangle), differential equations as a slope field with Euler and RK4 paths.

How it works: type a formula such as `2x^2 - 3sin(x)` (implicit multiplication, `^`, pi, e and the usual functions work). The graph redraws a moment after you stop typing; drag to pan, turn the wheel to zoom, double-click to reset. A mistake shows a plain message under the graph and keeps the last good picture. **Save picture** writes an .svg, **Copy results** copies the written answer.

Under the hood: formulas are parsed by hand (nothing is evaluated as code), derivatives are exact, and the maths uses only Python's standard library, so nothing new has to be installed.

Tests: `dev/maths_test.py` (88 topic examples plus the formula, calculus, algebra, statistics and ODE checks against known answers) and `dev/guitest69.py` (the page itself).
