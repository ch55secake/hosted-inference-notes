"""Small weighted logistic model using the Python standard library."""

from itertools import groupby
from math import exp, fsum, isfinite, log1p, sqrt


def probability(x):
    return 1 / (1 + exp(-x)) if x >= 0 else exp(x) / (1 + exp(x))


def dot(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def solve(a, b):
    """Dense Gaussian elimination on a strictly positive definite matrix."""
    z = [list(v) + [w] for v, w in zip(a, b, strict=True)]
    n = len(a)
    for j in range(n):
        assert z[j][j] > 1e-13
        for i in range(j + 1, n):
            ratio = z[i][j] / z[j][j]
            for k in range(j, n + 1):
                z[i][k] -= ratio * z[j][k]
    y = [0.0] * n
    for i in reversed(range(n)):
        y[i] = (z[i][-1] - dot(z[i][:-1], y)) / z[i][i]
    return y


def scale(xs, m, v):
    return (1.0,) + tuple(
        (x - a) / b for x, a, b in zip(xs[: len(m)], m, v, strict=True)
    )


def predict(model, x):
    return probability(dot(model["coef"], scale(x, model["mean"], model["sd"])))


def fit(points, d):
    """Points (feature vector, label, weight), variance scaled and L2 strength one."""
    total = fsum(w for x, y, w in points)
    assert (
        total > 0
        and {int(y) for x, y, w in points} == {0, 1}
        and all(w > 0 for x, y, w in points)
    )
    m = [fsum(w * x[j] for x, y, w in points) / total for j in range(d)]
    v = [
        sqrt(fsum(w * (x[j] - m[j]) ** 2 for x, y, w in points) / total)
        for j in range(d)
    ]
    v = [1.0 if t < 1e-10 else t for t in v]
    pts = [(scale(x, m, v), int(y), w) for x, y, w in points]

    def loss(beta):
        z = sum(t * t / 2 for t in beta[1:])
        for x, y, w in pts:
            u = dot(beta, x)
            z += w * (max(u, 0) - u * y + log1p(exp(-abs(u))))
        return z

    n = d + 1
    b = [0.0] * n
    for _ in range(60):
        g = [0.0] + b[1:]
        h = [[float(i == j and i != 0) for j in range(n)] for i in range(n)]
        for x, y, w in pts:
            p = probability(dot(b, x))
            diff = w * (p - y)
            s = w * p * (1 - p)
            for i, t in enumerate(x):
                g[i] += t * diff
                for j in range(i + 1):
                    h[i][j] += t * s * x[j]
        for i in range(n):
            for j in range(i):
                h[j][i] = h[i][j]
        if max(map(abs, g)) < 1e-7:
            break
        delta = solve(h, g)
        before = loss(b)
        rate = 1
        while rate > 1e-11:
            nxt = [t - rate * step for t, step in zip(b, delta, strict=True)]
            if loss(nxt) <= before + 1.0e-10:
                b = nxt
                break
            rate /= 2
        else:
            raise ValueError("logistic step")
    else:
        raise ValueError("no convergence")
    assert all(isfinite(x) for x in b)
    return dict(mean=m, sd=v, coef=b)


def auc(values):
    """Weighted concordance. Half credit for a tie. Rows are score, label, weight."""
    positives = fsum(w for p, y, w in values if y)
    negatives = fsum(w for p, y, w in values if not y)
    if not positives or not negatives:
        return None
    correct = below = 0.0
    for key, group in groupby(sorted(values), key=lambda p: p[0]):
        rows = list(group)
        yes = fsum(w for p, y, w in rows if y)
        no = fsum(w for p, y, w in rows if not y)
        correct += yes * (below + no / 2)
        below += no
    return correct / (positives * negatives)
