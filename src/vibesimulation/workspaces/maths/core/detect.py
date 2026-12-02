"""Recognises what KIND of maths a piece of text is (a problem in words, a formula, a matrix, data, code) and names the area, the subtopic and the topic that fits.
Pure text rules, no running of anything; returns the best guesses with a one-line reason and the fields to fill in, so the Mathematics tab can open the right topic ready to go."""
import re
from dataclasses import dataclass, field

from vibesimulation.workspaces.maths.topics.outline import OUTLINE, parse

NUM = r"[-+]?\d*\.?\d+(?:[eE][-+]?\d+)?"


@dataclass
class Detection:
    target: str; score: float; reason: str; fields: dict = field(default_factory=dict); area: str = ""; sub: str = ""

    @property
    def kind(self): return parse(self.target)[0]

    @property
    def key(self): return parse(self.target)[1]

    def label(self): return f"{self.area} › {self.sub}" if self.sub and self.sub != self.area else self.area


def where(target):
    """(area, subtopic) of the first place a target appears in the outline."""
    key = parse(target)[:2]
    for area, subs in OUTLINE:
        for title, rest in subs:
            for t2, tg in ([(title, rest)] if isinstance(rest, str) else rest):
                if parse(tg)[:2] == key: return area, (t2 if not isinstance(rest, str) else title)
    return "", ""



def _formula(text, drop=()):
    """The formula in a sentence: removes words like 'plot', 'derivative of', 'f(x) =', 'y ='."""
    s = text.strip()
    for w in drop: s = re.sub(r"(?i)\b" + w + r"\b", " ", s)
    s = re.sub(r"(?i)\b(of|the|for|with|at|from|to|is|a|an|on|find|compute|calculate|show|draw|solve)\b", " ", s)
    s = re.sub(r"^\s*[a-zA-Z]\w*\s*\([^)]*\)\s*=", "", s); s = re.sub(r"^\s*y\s*=", "", s)
    return re.sub(r"\s+", " ", s).strip(" .,:;")


def _eq(text):
    return re.sub(r"\s+", " ", re.sub(r"(?i)\b(solve|find|compute|calculate|the|equation|for x|roots? of)\b", " ", text)).strip(" .,:;")


def _vars(s):
    names = {m for m in re.findall(r"\b[a-zA-Z]\b", re.sub(r"\b(sin|cos|tan|exp|ln|log|sqrt|abs|pi|e)\b", " ", s))}
    return names


def detect(text, limit=3):
    t0 = (text or "").strip()
    if not t0: return []
    t = t0.lower(); out = []
    def add(target, score, reason, **fields): out.append(Detection(target, score, reason, fields))
    # ---- code
    if re.search(r"^\s*(def |import |from \w+ import|for .+:\s*$|print\()", t0, re.M) or re.search(r"\bnp\.|\bmath\.", t0):
        add("python:code", 0.95, "looks like Python code (use ◂ Math from code on the Python side)")
    if re.search(r"(^|\n)\s*%|\.\*|\.\^|\bend\b\s*;?\s*$|\bzeros\(|\bones\(|\bplot\(", t0) and not re.search(r"\bdef\b", t0):
        add("topic:lab", 0.8, "looks like MATLAB-style code (the Lab runs it)")
    # ---- matrices and vectors
    rows = [r for r in re.split(r"\s*;\s*|\n", t0) if r.strip()]
    grid = [re.findall(NUM, r) for r in rows] if len(rows) >= 2 and all(re.fullmatch(r"[\s,\-+.\deE\[\]]+", r) for r in rows) else None
    if grid and len({len(r) for r in grid}) == 1 and len(grid[0]) >= 2:
        m = "; ".join(" ".join(r) for r in grid)
        if len(grid) == 2 and len(grid[0]) == 2: add("topic:matrix", 0.9, "a 2 × 2 grid of numbers: a matrix (shown as a transformation)", m=m)
        if len(grid[0]) == len(grid) + 1 and 2 <= len(grid) <= 4: add("topic:linear", 0.92, f"{len(grid)} rows with one more column: a system of linear equations", m=m)
        elif len(grid) >= 2: add("topic:lab", 0.6, "a matrix: the Lab can do eigenvalues, inverse, rank and more")
    if re.search(r"\b(eigen|svd|singular value|rank|determinant|inverse matrix|matrix)\b", t): add("topic:matrix", 0.8, "mentions a matrix, eigenvalues or the determinant")
    if re.search(r"\b(dot product|inner product|cosine similarity|angle between|norm of|projection|orthogonal|perpendicular)\b", t) or re.search(r"\(\s*" + NUM + r"\s*,\s*" + NUM + r"\s*\)\s*[·.*•x]\s*\(\s*" + NUM, t0):
        v = re.findall(r"[\[(]\s*(" + NUM + r")\s*,\s*(" + NUM + r")\s*[\])]", t0); f = {}
        if len(v) >= 2: f = {"a": f"{v[0][0]}, {v[0][1]}", "b": f"{v[1][0]}, {v[1][1]}"}
        add("topic:vectors#0", 0.88, "vectors, dot product or angle", **f)
    # ---- optimisation and calculus on several variables
    if re.search(r"\b(gradient descent|learning rate|momentum|adam|sgd|optimi[sz]er|minimi[sz]e)\b", t):
        f = _formula(t0, ("gradient descent", "minimize", "minimise", "adam", "momentum", "learning rate", "using", "optimize", "optimise")); add("topic:graddesc", 0.9, "gradient-descent style optimisation", **({"f": f} if f and _vars(f) <= {"x", "y"} and f != t0.lower() else {}))
    if re.search(r"\b(hessian|jacobian)\b", t): add("lab:jacobian", 0.9, "Jacobian or Hessian")
    if re.search(r"\b(backprop\w*|back-propagation|chain rule)\b", t): add("lab:backprop", 0.9, "chain rule / backpropagation")
    if re.search(r"(∂|\bpartial\b|\bgradient\b|\blevel curve|\bcontour)", t): add("topic:levels", 0.8, "partial derivatives / gradient of f(x, y)", **({"f": _formula(t0, ("partial", "gradient", "derivative", "level curves?", "contour"))} if _vars(t0) >= {"x", "y"} else {}))
    if re.search(r"\b(ridge|lasso|regulari[sz]|convex|constraint)", t): add("lab:regularize", 0.8, "regularisation, convexity or constraints")
    # ---- probability and information
    if re.search(r"\b(bayes|posterior|prior|base rate|false positive|sensitivity)\b|p\(\s*\w+\s*\|", t): add("topic:bayes", 0.88, "Bayes' theorem / conditional probability")
    if re.search(r"\b(maximum likelihood|mle|likelihood)\b", t): add("topic:bayes", 0.6, "likelihood and priors")
    if re.search(r"\b(entropy|cross-entropy|kl|kullback|divergence|information gain|surprise)\b", t): add("topic:entropy", 0.9, "entropy / KL divergence")
    if re.search(r"\b(normal distribution|gaussian|z-score|standard deviation|bell curve|std)\b", t): add("topic:normal", 0.85, "normal distribution")
    if re.search(r"\b(binomial|poisson|coin flips?|bernoulli|expected value|expectation)\b", t): add("topic:discrete", 0.8, "binomial / Poisson probabilities")
    if re.search(r"\b(em algorithm|mixture|latent|graphical model|hidden markov)\b", t): add("lab:em", 0.85, "latent variables / mixture models")
    # ---- data and machine learning
    pairs = re.findall(r"(" + NUM + r")\s*,\s*(" + NUM + r")", t0)
    if len(pairs) >= 3 and re.fullmatch(r"[\s\d.,;\-+eE\n()]+", t0): add("topic:regress", 0.85, "pairs of numbers: data for a best-fit line", data="; ".join(f"{a},{b}" for a, b in pairs))
    if re.search(r"\b(logistic|sigmoid|classif|decision boundary)", t): add("topic:logistic", 0.85, "classification with a sigmoid")
    if re.search(r"\b(regression|least squares|best.?fit|trend ?line|line of best fit)\b", t): add("topic:regress", 0.75, "fitting a line to data")
    if re.search(r"\b(k-?means|cluster)", t): add("topic:kmeans", 0.9, "clustering")
    if re.search(r"\b(pca|principal component|dimensionality)", t): add("lab:pca", 0.9, "dimensionality reduction")
    for pat, tg, why in ((r"\b(svm|support vector|kernel)", "lab:svm", "support vector machine"), (r"\b(decision tree|random forest|boosting|gini|xgboost)", "lab:tree", "tree-based models"),
                         (r"\b(mlp|perceptron|multilayer|neural net|hidden layer|xor)", "lab:mlp", "a multilayer perceptron"), (r"\b(cnn|convolution|kernel size|pooling|conv2d)", "lab:conv", "convolutional networks"),
                         (r"\b(rnn|lstm|gru|recurrent|state.?space model|sequence model)", "lab:rnn", "sequence models"), (r"\b(transformer|attention|softmax|self-attention)", "lab:attention", "attention / transformers"),
                         (r"\b(autoencoder|vae|variational)", "lab:autoencoder", "autoencoders"), (r"\b(gan\b|diffusion|flow matching|generative adversarial|denois)", "lab:diffusion", "GANs / diffusion"),
                         (r"\b(clip|multimodal|vision-language|embedding)", "lab:embedding", "multimodal embeddings"), (r"\b(reinforcement|q-learning|reward|rlhf|policy|alignment)", "lab:rl", "reinforcement learning / alignment"),
                         (r"\b(tensor|broadcast|reshape)", "lab:tensor", "tensor operations")):
        if re.search(pat, t): add(tg, 0.85, why)
    # ---- calculus, equations, functions
    if re.search(r"(d/dx|\bderivative|\bdifferentiate|\bdiff\()", t): f = _formula(t0, ("derivative", "differentiate", "diff", r"d/dx", "tangent", "slope")); add("topic:deriv", 0.88, "a derivative", **({"f": f} if f else {}))
    if re.search(r"(∫|\bintegra|\barea under|\bantiderivative)", t):
        rng = re.search(r"from\s*(" + NUM + r")\s*to\s*(" + NUM + ")", t); f = _formula(re.sub(r"(?i)from\s*" + NUM + r"\s*to\s*" + NUM, " ", t0.replace("∫", " ")), ("integral", "integrate", "area under", "curve", "antiderivative", "dx")); fl = {"f": f} if f else {}
        if rng: fl.update(a=rng.group(1), b=rng.group(2))
        add("topic:integral", 0.88, "an integral / area under a curve", **fl)
    if re.search(r"\b(limit|lim)\b|→", t): add("topic:limit", 0.85, "a limit")
    if re.search(r"\b(taylor|maclaurin)\b", t): add("topic:taylor", 0.9, "a Taylor polynomial")
    if re.search(r"\b(ode|differential equation)\b|\by'\s*=|dy/dx", t): add("topic:ode", 0.88, "a differential equation")
    if re.search(r"\b(fourier|square wave)\b", t): add("topic:fourier", 0.85, "Fourier series")
    if re.search(r"\b(series|sequence|converge|sum of|partial sums?|Σ)", t, re.I): add("topic:seq", 0.7, "a sequence or series")
    if re.search(r"\b(newton)'?s? method\b", t): add("topic:newton", 0.9, "Newton's method")
    if re.search(r"\b(prime|gcd|lcm|factori[sz]e|divisor|modulo|mod)\b", t): add("topic:numtheory", 0.85, "number theory")
    if re.search(r"\b(mandelbrot|julia set)\b", t): add("topic:mandel", 0.95, "a fractal")
    if re.search(r"(?<![\w.])(" + NUM + r")?\s*[-+]\s*(" + NUM + r")?\s*[ij]\b|\bcomplex\b|\bimaginary\b", t) and not re.search(r"[a-z]{3,}\(", t.replace("complex", "")): add("topic:cplx", 0.8, "complex numbers", z1=t0.strip().replace("j", "i") if re.fullmatch(r"[\d\s+\-.ij]+", t0) else "3 + 2i")
    um = re.fullmatch(r"\s*(" + NUM + r")\s*([a-zA-Zµ°/^\d]+)\s+(?:to|in|->|into)\s+([a-zA-Z°/^\d]+)\s*", t0)
    if um: add("topic:units", 0.9, "a unit conversion", value=um.group(1), **{"from": um.group(2), "to": um.group(3)})
    if "=" in t0 and not re.search(r"[<>]|==", t0) and not re.search(r"\w\s*\(.*\)\s*=\s*$", t0):
        lhs_rhs = [s for s in t0.split("=") if s.strip()]
        if len(lhs_rhs) == 2 and (_vars(t0) & set("xyzt")) and not re.search(r"^\s*(y|f\s*\(\w\))\s*=", t0, re.I):
            deg2 = re.search(r"\w\s*(\^|\*\*)\s*2|[a-z]²", t0); only = {v for v in _vars(t0) if v in "xyzt"}
            if deg2 and len(only) == 1 and not re.search(r"sin|cos|exp|ln|log", t): add("topic:quad", 0.8, "a quadratic equation", **{}); add("topic:solve", 0.85, "an equation to solve", eq=_eq(t0))
            else: add("topic:solve", 0.86, "an equation to solve", eq=_eq(t0))
    if re.search(r"\b(plot|graph|draw)\b(?!\s*\()", t) or re.search(r"^\s*(y|f\s*\(x\))\s*=", t0, re.I):
        f = _formula(t0, ("plot", "graph", "draw", "function"))
        if _vars(f) >= {"x", "y"}: add("topic:surface", 0.85, "a function of two variables: a 3-D surface", f=f)
        elif re.search(r"\bpolar\b|\br\s*=", t): add("topic:polar", 0.8, "a polar curve", **({"r": _formula(t0, ("polar", "plot", "r"))}))
        else: add("topic:plot", 0.82, "a function to plot", f=f)
    elif re.fullmatch(r"[\w\s+\-*/^().,]+", t0) and (_vars(t0) & {"x"}) and "=" not in t0 and not re.search(r"\s{2,}", t0) and not re.search(r"\b(is|the|of|and|what|how)\b", t):
        f = t0.strip()
        add("topic:surface" if _vars(f) >= {"x", "y"} else "topic:plot", 0.6, "a formula in x" + (" and y: a 3-D surface" if _vars(f) >= {"x", "y"} else ": a function to plot"), f=f)
    # ---- plain arithmetic
    if re.fullmatch(r"[\d\s+\-*/^().,%!eEπ]+|[\d\s+\-*/^().,%]*\b(sqrt|sin|cos|tan|ln|log|exp|abs)\b[\w\s+\-*/^().,%]*", t0) and not _vars(re.sub(r"\b(sqrt|sin|cos|tan|ln|log|exp|abs)\b", "", t)) - {"e"}: add("topic:calc", 0.7, "an expression to calculate")
    best = {}
    for d in out:
        d.area, d.sub = where(d.target)
        if d.kind == "python": d.area, d.sub = "Python", "Math from code"
        k = d.target
        if k not in best or d.score > best[k].score: best[k] = d
    return sorted(best.values(), key=lambda d: -d.score)[:limit]
