"""1.6.4: Mathematics <-> Python conversion (no window): formulas both ways, finding maths in code, generated code for every topic compiles and runs."""
import os, subprocess, sys, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.pybridge import mathcode as M
from vibesimulation.workspaces.maths.topics import TOPICS
from vibesimulation.workspaces.maths.core import calc

fails = []; n = 0
def check(ok, what):
    global n; n += 1
    if not ok: fails.append(what); print("FAIL", what)

for f, py in (("x^2-3x+1", "x ** 2 - 3 * x + 1"), ("sin(x)/x", "math.sin(x) / x"), ("2pi*r", "2 * math.pi * r"), ("a-(b-c)", "a - (b - c)"), ("(x+1)^3", "(x + 1) ** 3"), ("5!", "math.factorial(5)"), ("ln(x)", "math.log(x)")):
    check(M.formula_to_python(f) == py, f"{f} -> {M.formula_to_python(f)}")
# values agree: evaluate the Python text and the calculator
for f in ("x^2-3x+1", "sin(x)/x + 2^-x", "sqrt(x)*(x-1)^2", "a-(b-c)*2"):
    env = {"x": 2.5, "a": 3.0, "b": 4.0, "c": 5.0}; import math
    py = eval(M.formula_to_python(f), {"math": math}, env)
    back = M.python_to_formula(M.formula_to_python(f).replace("math.", ""))
    a = calc.calculate(back, "rad", 12, {k: calc.F(v).limit_denominator(1000) for k, v in env.items()})
    check(not a.error and abs(float(a.value) - py) < 1e-9, f"round trip {f} -> {back} = {a.value} vs {py}")
for s, f in (("math.sin(x)**2 + 3*x", "sin(x)^2 + 3 * x"), ("np.exp(-x**2)/math.sqrt(2*math.pi)", "exp(-x^2) / sqrt(2 * pi)"), ("-(x+1)", "-(x + 1)"), ("math.log(x)", "ln(x)")):
    check(M.python_to_formula(s) == f, f"{s} -> {M.python_to_formula(s)}")
try: M.python_to_formula("sp.diff(x**2, x)"); check(False, "unknown calls refused")
except ValueError: check(True, "sympy/other calls are not mistaken for formulas")
try: M.python_to_formula("x if y else z"); check(False, "ifexp refused")
except ValueError: check(True, "non-maths refused")

code = '''import math
def f(x):
    """doc"""
    return x**3 - 3*x
def g(t):
    a = t*2
    return math.sin(a) + 1
h = lambda x: x**2 + 1
y = 3*x + 2
k = 2*math.pi
A = np.array([[4.0, -2], [1, 1]])
assert x**2 - 2 == 0
'''
items = {(d["kind"], d["name"]): d for d in M.extract_math(code)}
check(items[("function", "f")]["formula"] == "x^3 - 3 * x" and items[("function", "f")]["args"] == ["x"], "function found")
check(items[("function", "g")]["formula"] == "sin(t * 2) + 1", "helper variable substituted")
check(("function", "h") in items and ("expression", "y") in items and ("value", "k") in items and ("expression", "a") not in items, "lambda, expression, value; no inner variables")
check(items[("matrix", "A")]["rows"] == [[4.0, -2], [1, 1]], "matrix found")
check(any(d["kind"] == "equation" and d["formula"] == "x^2 - 2 = 0" for d in M.extract_math(code)), "equation found")
check(M.extract_math("def (:\n  y = 2*x+1\n")[0]["formula"] == "2 * x + 1", "broken file: good lines are still read")
check(M.to_lab(items[("function", "f")]) == "f = @(x) x.^3 - 3 .* x" and M.to_lab(items[("matrix", "A")]) == "A = [4.0 -2; 1 1]", "to Lab")
# the Lab runs what to_lab gives
from vibesimulation.workspaces.lab.core.interp import Interp
buf = []; it = Interp(buf.append)
for d in items.values():
    if d["kind"] != "equation": it.run_text(M.to_lab(d) + ";")
it.run_text("r = f(2)"); check("r = 2" in "".join(buf), "Lab evaluates f from Python code")

# generated Python: every topic's defaults compile and run (no numpy / matplotlib / sympy needed)
def run(src, what):
    try: compile(src, what, "exec")
    except SyntaxError as e: check(False, f"{what}: syntax {e}\n{src}"); return
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as fh: fh.write("import sys\nfor _m in ('sympy', 'numpy', 'matplotlib'): sys.modules[_m] = None      # behave as if they are not installed, whatever this machine has\n" + src)
    p = subprocess.run([sys.executable, "-I", fh.name], capture_output=True, text=True, timeout=60); os.unlink(fh.name)
    check(p.returncode == 0, f"{what}: runs ({p.stderr.strip()[-200:]})")
    return p.stdout
for t in TOPICS:
    if t.view: continue
    c = M.code_for_topic(t.key, t.title, t.defaults())
    check(c.startswith("# ---- from Mathematics: " + t.title), f"{t.key}: banner")
    run(c, t.key)
out = run(M.code_for_topic("quad", "Quadratic", {"a": "1", "b": "-2", "c": "-3"}), "quad")
check("3" in out and "-1" in out, "quadratic roots 3 and -1")
out = run(M.code_for_topic("newton", "Newton", {"f": "x^2 - 2", "x0": "3", "steps": "6"}), "newton"); check("1.41421356" in out, "Newton finds sqrt 2")
out = run(M.code_for_topic("linear", "Linear", {"m": "2 1 5; 1 -1 1"}), "linear"); check("2.0, 1.0" in out or "[2.0, 1.0]" in out, "linear system solved")
for text, want in (("2+3*sin(pi/4)", "4.12"), ("sum(k^2,k,1,10)", "385"), ("integrate(3x^2+2x, x, 0, 2)", "12"), ("solve(x^2-2=x)", "x = 2.0"), ("diff(x^3-3x, x, 2)", "9."), ("limit(sin(x)/x,x,0)", "0.99")):
    o = run(M.code_for_calc(text, "answer"), text)
    check(want in (o or ""), f"{text}: output {o!r} has {want}")
lab = M.lab_to_python("f = @(x) x.^2+1;\nA = [1 2; 3 4];\nfor i=1:3\n  disp(i^2)\nend\nB = A\\[1;2]")
check("f = lambda x: x**2+1" in lab and "A = [[1, 2], [3, 4]]" in lab and "for i in range(1, 3 + 1):" in lab and "lab.eval(" in lab, "Lab -> Python")
compile(lab, "lab", "exec")
print("mathcode_test:", "ALL OK" if not fails else f"{len(fails)} failed", f"({n} checks)")
sys.exit(1 if fails else 0)
