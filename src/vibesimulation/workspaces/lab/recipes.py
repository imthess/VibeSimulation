"""Starter scripts for machine-learning maths that has no picture topic of its own. Choosing one of these entries in the Mathematics tab puts the script in the Lab editor, ready to run.
Each is short and uses only what the Lab has built in; change the numbers and run again."""

RECIPES = {
"tensor": ("Tensor operations", """% Tensor operations: shapes, reshaping, broadcasting, batched matrix products
A = reshape(1:12, 3, 4)          % a 3x4 array
B = A'                           % transpose: 4x3
C = A * B                        % matrix product: 3x3
v = [10; 20; 30];
D = A + v                        % broadcasting: v is added to every column
E = A .* 2 + 1                   % element-wise
s = sum(A)                       % sum down each column
m = mean(A, 2)                   % mean of each row
disp(size(A))
"""),
"jacobian": ("Jacobians and Hessians", """% Numerical Jacobian of F(x,y) = [x^2*y; 5*x + sin(y)] and Hessian of f(x,y) = x^2 + 3*x*y + 2*y^2
F = @(p) [p(1)^2*p(2); 5*p(1) + sin(p(2))];
p0 = [1; 2]; h = 1e-6; J = zeros(2, 2);
for k = 1:2
    d = zeros(2, 1); d(k) = h;
    J(:, k) = (F(p0 + d) - F(p0 - d)) / (2*h);
end
J
f = @(p) p(1)^2 + 3*p(1)*p(2) + 2*p(2)^2;
H = zeros(2, 2); h = 1e-4;
for i = 1:2
    for j = 1:2
        ei = zeros(2, 1); ei(i) = h; ej = zeros(2, 1); ej(j) = h;
        H(i, j) = (f(p0 + ei + ej) - f(p0 + ei - ej) - f(p0 - ei + ej) + f(p0 - ei - ej)) / (4*h*h);
    end
end
H
ev = eig(H)               % both positive: a minimum; mixed signs: a saddle
"""),
"backprop": ("Chain rule and backpropagation", """% Backpropagation by hand for y = sigmoid(w2 * tanh(w1*x + b1) + b2) with squared error
x = 0.5; t = 1; w1 = 0.8; b1 = 0.1; w2 = -0.4; b2 = 0.2;
sig = @(z) 1 ./ (1 + exp(-z));
% forward pass
a = w1*x + b1; h = tanh(a); z = w2*h + b2; y = sig(z); L = 0.5*(y - t)^2;
% backward pass (chain rule, one factor at a time)
dL_dy = y - t; dy_dz = y*(1 - y); dz = dL_dy*dy_dz;
dw2 = dz*h; db2 = dz; dh = dz*w2; da = dh*(1 - h^2); dw1 = da*x; db1 = da;
grads = [dw1 db1 dw2 db2]
% check one gradient numerically
e = 1e-6; w1p = w1 + e; Lp = 0.5*(sig(w2*tanh(w1p*x + b1) + b2) - t)^2;
numeric_dw1 = (Lp - L) / e
"""),
"regularize": ("Convexity, regularization, constraints", """% Ridge regression: a bigger penalty shrinks the weights (a convex problem with a closed form)
x = linspace(-1, 1, 12)';
y = 1 + 2*x - 3*x.^3 + 0.1*cos(25*x);
X = [ones(12,1) x x.^2 x.^3 x.^4 x.^5];
for lambda = [0 0.01 0.1 1]
    w = (X'*X + lambda*eye(6)) \\ (X'*y);
    fprintf('lambda = %g   |w| = %.3f   training error = %.4f\\n', lambda, norm(w), norm(X*w - y));
end
% constraint by projection: keep w inside the ball |w| <= 1
w = [3; -4]; if norm(w) > 1, w = w / norm(w); end
w
"""),
"em": ("Latent variables (EM for a mixture)", """% Expectation-maximisation for two 1-D Gaussians
rng(1); data = [randn(1, 60) - 2, randn(1, 60) + 2];
mu = [-1 1]; sd = [1 1]; pi_k = [0.5 0.5];
g = @(x, m, s) exp(-(x - m).^2 ./ (2*s^2)) ./ (s*sqrt(2*pi));
for it = 1:20
    r1 = pi_k(1)*g(data, mu(1), sd(1)); r2 = pi_k(2)*g(data, mu(2), sd(2));
    t = r1 + r2; r1 = r1 ./ t; r2 = r2 ./ t;                       % E-step: responsibilities
    mu = [sum(r1.*data)/sum(r1), sum(r2.*data)/sum(r2)];              % M-step
    sd = [sqrt(sum(r1.*(data-mu(1)).^2)/sum(r1)), sqrt(sum(r2.*(data-mu(2)).^2)/sum(r2))];
    pi_k = [mean(r1), mean(r2)];
end
mu, sd, pi_k
"""),
"svm": ("Support vector machine (linear)", """% Linear SVM by sub-gradient descent on the hinge loss
rng(2); X = [randn(40, 2) + 2; randn(40, 2) - 2]; y = [ones(40, 1); -ones(40, 1)];
w = [0; 0]; b = 0; C = 1; eta = 0.01;
for ep = 1:300
    m = y .* (X*w + b);
    bad = m < 1;
    gw = w - C * (X(bad, :)' * y(bad));
    gb = -C * sum(y(bad));
    w = w - eta*gw; b = b - eta*gb;
end
w, b
acc = mean(sign(X*w + b) == y)
"""),
"tree": ("Decision trees (one split)", """% The best single split (a decision stump) by Gini impurity
x = [1 2 3 4 5 6 7 8]; y = [0 0 0 1 0 1 1 1];
gini = @(v) 1 - mean(v)^2 - (1 - mean(v))^2;
best = 1e9; cut = 0;
for c = 1.5:1:7.5
    left = y(x < c); right = y(x >= c);
    score = (numel(left)*gini(left) + numel(right)*gini(right)) / numel(y);
    if score < best, best = score; cut = c; end
end
cut, best
% random forests average many such trees fitted to resampled data; boosting adds trees that fix the previous errors
"""),
"pca": ("Dimensionality reduction (PCA)", """% Principal components from the covariance matrix
rng(3); Z = randn(100, 2) * [2 0; 1.2 0.5];
Zc = Z - mean(Z);
C = (Zc' * Zc) / (size(Z, 1) - 1)
[V, D] = eig(C);
explained = diag(D)' / sum(diag(D))
scores = Zc * V;                      % the data in the new axes
plot(Z(:,1), Z(:,2), '.'); title('data'); axis equal
"""),
"mlp": ("Multilayer perceptron (XOR)", """% A 2-3-1 network learns XOR by gradient descent
rng(1); X = [0 0; 0 1; 1 0; 1 1]; T = [0; 1; 1; 0];
W1 = randn(2, 3); b1 = zeros(1, 3); W2 = randn(3, 1); b2 = 0;
sig = @(z) 1 ./ (1 + exp(-z));
for ep = 1:4000
    H = tanh(X*W1 + b1); Y = sig(H*W2 + b2);
    dY = (Y - T); dH = (dY * W2') .* (1 - H.^2);
    W2 = W2 - 0.5 * (H' * dY) / 4; b2 = b2 - 0.5 * mean(dY);
    W1 = W1 - 0.5 * (X' * dH) / 4; b1 = b1 - 0.5 * mean(dH);
end
round(Y' * 1000) / 1000
"""),
"conv": ("Convolutional networks (2-D convolution)", """% Edge detection: slide a 3x3 kernel over a small image
img = zeros(8, 8); img(:, 5:8) = 1;                  % dark left half, bright right half
K = [-1 0 1; -2 0 2; -1 0 1];                        % vertical-edge kernel
out = zeros(6, 6);
for i = 1:6
    for j = 1:6
        patch = img(i:i+2, j:j+2);
        out(i, j) = sum(sum(patch .* K));
    end
end
out
% a CNN learns the kernel values; pooling then keeps the strongest response in each block
pooled = max(out(1:2:5, 1:2:5), out(2:2:6, 2:2:6))
"""),
"rnn": ("Sequence models (a tiny RNN step)", """% A recurrent cell: the hidden state carries information from one step to the next
rng(5); Wx = randn(3, 2) * 0.5; Wh = randn(3, 3) * 0.5; b = zeros(3, 1);
xs = [1 0 -1 0.5; 0 1 0 -0.5]; h = zeros(3, 1);
for t = 1:4
    h = tanh(Wx * xs(:, t) + Wh * h + b);
    fprintf('t=%d  h = [%.3f %.3f %.3f]\\n', t, h(1), h(2), h(3));
end
% LSTMs and GRUs add gates that decide what to keep or forget; state-space models use a linear recurrence
"""),
"attention": ("Transformers and self-attention", """% Scaled dot-product self-attention on 4 tokens with 3-dimensional embeddings
rng(7); X = randn(4, 3);
Wq = randn(3, 3); Wk = randn(3, 3); Wv = randn(3, 3);
Q = X*Wq; K = X*Wk; V = X*Wv;
S = (Q * K') / sqrt(3);
A = exp(S - max(S, [], 2)); A = A ./ sum(A, 2)       % softmax over each row: attention weights
out = A * V                                          % each token becomes a weighted mix of all values
sum(A, 2)'                                           % every row of weights adds to 1
"""),
"autoencoder": ("Autoencoders and VAEs", """% A linear autoencoder with a 1-D code recovers the main direction of the data (like PCA)
rng(4); X = randn(200, 1) * [2 1] + 0.1*randn(200, 2);
We = randn(2, 1) * 0.1; Wd = randn(1, 2) * 0.1; eta = 0.01;
for ep = 1:500
    Z = X * We; Xh = Z * Wd; E = Xh - X;
    gWd = Z' * E / 200; gWe = X' * (E * Wd') / 200;
    Wd = Wd - eta*gWd; We = We - eta*gWe;
end
err = mean(mean((X*We*Wd - X).^2))
% a VAE makes the code random: z = mu + sigma .* randn, and adds a KL penalty that keeps the codes near a standard normal
"""),
"diffusion": ("GANs and diffusion models", """% Forward diffusion: a signal is turned into noise step by step; a model is trained to undo it
x0 = sin(linspace(0, 2*pi, 50)); rng(6);
betas = linspace(1e-3, 0.2, 10); a = 1 - betas; abar = cumprod(a);
for t = [1 5 10]
    xt = sqrt(abar(t)) * x0 + sqrt(1 - abar(t)) * randn(1, 50);
    fprintf('t=%2d  signal kept = %.3f  noise std = %.3f\\n', t, sqrt(abar(t)), sqrt(1 - abar(t)));
end
% a GAN instead trains a generator against a discriminator; flow matching learns a velocity field from noise to data
"""),
"embedding": ("Vision-language and multimodal models", """% Contrastive matching (CLIP style): image and text embeddings are compared by cosine similarity
rng(8); img = randn(3, 4); txt = img + 0.3*randn(3, 4);          % 3 pairs, 4-dimensional embeddings
img = img ./ sqrt(sum(img.^2, 2)); txt = txt ./ sqrt(sum(txt.^2, 2));
S = img * txt'                      % similarity of every image with every text
P = exp(5*S); P = P ./ sum(P, 2)    % softmax with a temperature: the matching pair should win in each row
[~, best] = max(P, [], 2); best'
"""),
"rl": ("Alignment and reinforcement learning", """% Q-learning on a 5-state corridor: move left/right, reward 1 at the right end
Q = zeros(5, 2); alpha = 0.5; gamma = 0.9; rng(9);
for ep = 1:200
    s = 1;
    while s < 5
        if rand < 0.2, a = randi(2); else [~, a] = max(Q(s, :)); end
        if a == 2, s2 = min(s + 1, 5); else s2 = max(s - 1, 1); end
        r = (s2 == 5);
        Q(s, a) = Q(s, a) + alpha * (r + gamma * max(Q(s2, :)) - Q(s, a));
        s = s2;
    end
end
Q
% RLHF-style alignment replaces the fixed reward with a learned reward model of human preferences
"""),
}
