"""Logistic regression fitted with Newton's method (pure Python, ridge penalty)."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Sequence


@dataclass(frozen=True)
class LogReg:
    features: tuple
    mean: tuple
    std: tuple
    weights: tuple  # on standardized features
    bias: float
    l2: float

    def terms(self, row: Sequence[float]) -> List[float]:
        """Each feature's contribution to the logit for this row."""
        return [w * (x - m) / s for w, x, m, s in zip(self.weights, row, self.mean, self.std)]

    def score(self, row: Sequence[float]) -> float:
        """The logit; ranking by it equals ranking by click probability."""
        return self.bias + sum(self.terms(row))

    def save(self, path: Path, **extra) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        body = {
            "features": list(self.features), "mean": list(self.mean), "std": list(self.std),
            "weights": list(self.weights), "bias": self.bias, "l2": self.l2, **extra,
        }
        path.write_text(json.dumps(body, indent=2) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "LogReg":
        body = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            features=tuple(body["features"]), mean=tuple(body["mean"]), std=tuple(body["std"]),
            weights=tuple(body["weights"]), bias=body["bias"], l2=body["l2"],
        )


def solve(matrix: List[List[float]], vector: List[float]) -> List[float]:
    """Solve ``matrix @ x = vector`` by Gaussian elimination with pivoting."""
    size = len(vector)
    a = [row[:] + [vector[i]] for i, row in enumerate(matrix)]
    for col in range(size):
        pivot = max(range(col, size), key=lambda r: abs(a[r][col]))
        if abs(a[pivot][col]) < 1e-12:
            raise ValueError("singular matrix")
        a[col], a[pivot] = a[pivot], a[col]
        for r in range(col + 1, size):
            factor = a[r][col] / a[col][col]
            for c in range(col, size + 1):
                a[r][c] -= factor * a[col][c]
    x = [0.0] * size
    for r in range(size - 1, -1, -1):
        x[r] = (a[r][size] - sum(a[r][c] * x[c] for c in range(r + 1, size))) / a[r][r]
    return x


def fit(
    rows: Sequence[Sequence[float]],
    labels: Sequence[int],
    features: Sequence[str],
    l2: float,
    max_iter: int = 50,
    tol: float = 1e-7,
) -> LogReg:
    """Fit click probability from feature rows.

    Features are standardized first, so ``l2`` penalizes every weight on the
    same scale. The loss is summed over rows (not averaged); the bias is not
    penalized.
    """
    if not any(labels) or all(labels):
        raise ValueError("training needs both clicked and unclicked rows")
    d = len(features)
    n = len(rows)
    mean = [sum(row[j] for row in rows) / n for j in range(d)]
    std = [math.sqrt(sum((row[j] - mean[j]) ** 2 for row in rows) / n) or 1.0 for j in range(d)]
    z = [[(row[j] - mean[j]) / std[j] for j in range(d)] + [1.0] for row in rows]
    w = [0.0] * (d + 1)
    for _ in range(max_iter):
        grad = [0.0] * (d + 1)
        hess = [[0.0] * (d + 1) for _ in range(d + 1)]
        for zi, y in zip(z, labels):
            logit = max(-30.0, min(30.0, sum(wj * xj for wj, xj in zip(w, zi))))
            p = 1.0 / (1.0 + math.exp(-logit))
            s = max(p * (1.0 - p), 1e-9)
            r = p - y
            for a in range(d + 1):
                grad[a] += r * zi[a]
                sa = s * zi[a]
                row = hess[a]
                for b in range(a + 1):
                    row[b] += sa * zi[b]
        for a in range(d + 1):
            for b in range(a):
                hess[b][a] = hess[a][b]
        for j in range(d):
            grad[j] += l2 * w[j]
            hess[j][j] += l2
        step = solve(hess, grad)
        w = [wj - sj for wj, sj in zip(w, step)]
        if max(abs(s) for s in step) < tol:
            break
    return LogReg(tuple(features), tuple(mean), tuple(std), tuple(w[:d]), w[d], l2)
