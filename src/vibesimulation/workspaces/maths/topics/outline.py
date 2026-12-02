"""How the Mathematics tab's topic list is organised: six areas with their subtopics (the machine-learning maths curriculum), then the foundations (calculator, calculus, geometry,
complex numbers, 3-D, statistics, series) and the Lab. A leaf points at a picture topic ("topic:key", optionally with an example "topic:key#2") or at a Lab starter script ("lab:recipe").
Every picture topic appears at least once in the list (a test checks this)."""

OUTLINE = [
    ("1. Linear Algebra", [
        ("Vectors and Matrices", [("Vectors: sum and length", "topic:vectors"), ("Matrix as a transformation", "topic:matrix"), ("Linear equations", "topic:linear")]),
        ("Dot Products, Norms, and Angles", "topic:vectors#0"),
        ("Linear Transformations and Rank", "topic:matrix"),
        ("Eigenvalues, Eigenvectors, and SVD", [("Eigenvalues of a 2×2 matrix", "topic:matrix"), ("Principal components (PCA) in the Lab", "lab:pca")]),
        ("Tensor Operations", "lab:tensor"),
    ]),
    ("2. Multivariable Calculus and Optimization", [
        ("Partial Derivatives and Gradients", [("Level curves and gradient", "topic:levels"), ("3D surface z = f(x, y)", "topic:surface"), ("Parametric surfaces", "topic:psurface")]),
        ("Jacobians and Hessians", "lab:jacobian"),
        ("Chain Rule and Backpropagation", "lab:backprop"),
        ("Gradient Descent Variants", "topic:graddesc"),
        ("Convexity, Regularization, and Constraint Handling", "lab:regularize"),
    ]),
    ("3. Probability and Information Theory", [
        ("Probability Distributions and Expectations", [("Normal distribution", "topic:normal"), ("Binomial and Poisson", "topic:discrete")]),
        ("Bayes' Theorem and Maximum Likelihood", "topic:bayes"),
        ("Latent Variables and Graphical Models", "lab:em"),
        ("Entropy, Cross-Entropy, and KL Divergence", "topic:entropy"),
    ]),
    ("4. Classical Machine Learning", [
        ("Linear and Logistic Regression", [("Data and best-fit line", "topic:regress"), ("Logistic regression", "topic:logistic")]),
        ("Support Vector Machines and Kernel Methods", "lab:svm"),
        ("Decision Trees, Random Forests, and Gradient Boosting", "lab:tree"),
        ("Clustering and Dimensionality Reduction", [("k-means clustering", "topic:kmeans"), ("PCA in the Lab", "lab:pca")]),
    ]),
    ("5. Deep Learning Architectures", [
        ("Multilayer Perceptrons", "lab:mlp"),
        ("Convolutional Neural Networks", "lab:conv"),
        ("Sequence Models (RNNs, LSTMs, GRUs, State Space Models)", "lab:rnn"),
        ("Transformers and Self-Attention", "lab:attention"),
    ]),
    ("6. Generative AI, Multimodal Models, and Post-Training", [
        ("Autoencoders and VAEs", "lab:autoencoder"),
        ("GANs and Diffusion / Flow Matching Models", "lab:diffusion"),
        ("Vision-Language and Multimodal Models", "lab:embedding"),
        ("Alignment and Reinforcement Learning", "lab:rl"),
    ]),
    ("Foundations: calculator and everyday maths", [
        ("Calculator", [("Calculator", "topic:calc"), ("Unit conversion", "topic:units"), ("Number bases & floating point", "topic:bits"), ("Equation solver", "topic:solve"), ("Integrals", "topic:integral"), ("Number theory & primes", "topic:numtheory")]),
        ("Functions and calculus", [("Function plotter", "topic:plot"), ("Derivative & tangent", "topic:deriv"), ("Area under a curve", "topic:area"), ("Newton's method", "topic:newton"), ("Quadratic & its roots", "topic:quad")]),
        ("Limits, sequences and series", [("Limit of a function (ε–δ)", "topic:limit"), ("Sequences & series", "topic:seq"), ("Taylor polynomials", "topic:taylor"), ("Fourier series", "topic:fourier"), ("Differential equations", "topic:ode")]),
        ("Geometry and trigonometry", [("Unit circle & trig waves", "topic:circle"), ("Parametric curves", "topic:param"), ("Polar curves", "topic:polar")]),
        ("Complex numbers", [("Complex arithmetic", "topic:cplx"), ("Complex functions", "topic:domain"), ("Mandelbrot & Julia sets", "topic:mandel")]),
        ("Random experiments", [("Estimating π with random darts", "topic:pi")]),
    ]),
    ("Workspace", [("Lab · MATLAB-style", "topic:lab")]),
]


def leaves(nodes=None):
    """Every (title, target) leaf, depth first."""
    out = []
    for n in (OUTLINE if nodes is None else nodes):
        title, rest = n
        if isinstance(rest, str): out.append((title, rest))
        else: out += leaves(rest)
    return out


def parse(target):
    """'topic:key#2' -> ('topic', 'key', 2);  'lab:pca' -> ('lab', 'pca', None)."""
    kind, _, rest = target.partition(":"); key, _, ex = rest.partition("#")
    return kind, key, int(ex) if ex else None
