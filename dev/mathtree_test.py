"""1.6.5: the Mathematics topic outline covers every topic, every Lab starter script runs, and the kind-of-maths detector names the right topic and fills its fields (no window)."""
import os, signal, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from vibesimulation.workspaces.lab.core.interp import Interp
from vibesimulation.workspaces.lab.recipes import RECIPES
from vibesimulation.workspaces.maths.core.detect import detect
from vibesimulation.workspaces.maths.topics import TOPICS
from vibesimulation.workspaces.maths.topics.outline import OUTLINE, leaves, parse

fails = []; n = 0
def check(ok, what):
    global n; n += 1
    if not ok: fails.append(what); print("FAIL", what)

keys = {t.key for t in TOPICS}; used = {parse(tg)[1] for _, tg in leaves() if tg.startswith("topic:")}; labs = {parse(tg)[1] for _, tg in leaves() if tg.startswith("lab:")}
check(keys == used, f"every topic is in the outline (missing {keys - used}, unknown {used - keys})")
check(labs == set(RECIPES), "every Lab starter script is in the outline and vice versa")
titles = [a for a, _ in OUTLINE][:6]
check(titles == ["1. Linear Algebra", "2. Multivariable Calculus and Optimization", "3. Probability and Information Theory", "4. Classical Machine Learning", "5. Deep Learning Architectures", "6. Generative AI, Multimodal Models, and Post-Training"], "the six areas")
check([len(s) for _, s in OUTLINE][:6] == [5, 5, 4, 4, 4, 4], "subtopic counts match the curriculum")
signal.signal(signal.SIGALRM, lambda *a: (_ for _ in ()).throw(TimeoutError("took over 20 s")))
for k, (title, src) in RECIPES.items():
    buf = []; it = Interp(buf.append); signal.alarm(20)
    try: it.run_text(src); ok = True
    except Exception as e: ok = False; print(k, e)
    signal.alarm(0); check(ok and "".join(buf).strip() != "", f"Lab script {k} runs and prints")
check("0.99" in (lambda b: (Interp(b.append).run_text(RECIPES["mlp"][1]), "".join(b))[1])([]), "the XOR network learns XOR")

CASES = (("2 1; 1 2", "topic:matrix", {"m": "2 1; 1 2"}), ("2 1 5; 1 -1 1", "topic:linear", {"m": "2 1 5; 1 -1 1"}), ("derivative of x^3 - 3x", "topic:deriv", {"f": "x^3 - 3x"}), ("integral of x^2 from 0 to 3", "topic:integral", {"f": "x^2", "a": "0", "b": "3"}),
         ("x^2 - 5x + 6 = 0", "topic:solve", {"eq": "x^2 - 5x + 6 = 0"}), ("solve cos(x) = x", "topic:solve", {"eq": "cos(x) = x"}), ("sin(x)/x", "topic:plot", {"f": "sin(x)/x"}), ("5 km to mi", "topic:units", {"value": "5", "to": "mi"}),
         ("3+2i", "topic:cplx", {"z1": "3+2i"}), ("gradient descent on x^2+10*y^2", "topic:graddesc", {"f": "x^2+10*y^2"}), ("posterior probability with a prior of 1%", "topic:bayes", {}), ("entropy of a coin", "topic:entropy", {}),
         ("1,2; 2,4.1; 3,6; 4,8.2", "topic:regress", {}), ("k-means clustering", "topic:kmeans", {}), ("self-attention in a transformer", "lab:attention", {}), ("dot product of (3,1) and (1,2)", "topic:vectors#0", {"a": "3, 1", "b": "1, 2"}),
         ("12 * (3+4)", "topic:calc", {}), ("limit of sin(x)/x as x->0", "topic:limit", {}), ("sin(x)*cos(y)", "topic:surface", {}), ("def f(x):\n    return x**2", "python:code", {}), ("A = zeros(3);\nplot(A)", "topic:lab", {}),
         ("prime factors of 360", "topic:numtheory", {}), ("normal distribution with mean 0", "topic:normal", {}), ("logistic regression", "topic:logistic", {}), ("Jacobian and Hessian", "lab:jacobian", {}), ("backpropagation", "lab:backprop", {}),
         ("LSTM", "lab:rnn", {}), ("diffusion model", "lab:diffusion", {}), ("Q-learning", "lab:rl", {}), ("principal component analysis", "lab:pca", {}))
for text, target, fields in CASES:
    d = detect(text); ok = bool(d) and d[0].target == target
    check(ok, f"detect {text!r}: expected {target}, got {[x.target for x in d]}")
    if ok:
        for k, v in fields.items(): check(d[0].fields.get(k) == v, f"detect {text!r}: field {k} = {d[0].fields.get(k)!r}, expected {v!r}")
        check(d[0].area != "" and d[0].reason != "", f"detect {text!r}: names the area")
check(detect("") == [] and detect("hello world") == [], "nothing detected for empty or unrelated text")
check(detect("derivative of x^3")[0].label().startswith("Foundations"), "calculus lands in Foundations")
check(detect("k-means clustering")[0].label() == "4. Classical Machine Learning › k-means clustering", "label shows area and subtopic")
print("mathtree_test:", "ALL OK" if not fails else f"{len(fails)} failed", f"({n} checks)"); sys.exit(1 if fails else 0)
