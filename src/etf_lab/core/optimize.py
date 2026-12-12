"""Independent SciPy reference for long-only allocations. Inputs are daily simple returns."""

import numpy as np
from scipy.optimize import minimize


def estimate(returns, shrink=0.1):
    x = np.asarray(returns, dtype=float)
    if x.ndim != 2 or len(x) < 2 or not np.isfinite(x).all() or not 0 <= shrink <= 1:
        raise ValueError("Invalid daily sample")
    cov = np.atleast_2d(np.cov(x.T, ddof=1)) * 252
    return x.mean(axis=0) * 252, (1 - shrink) * cov + shrink * np.diag(np.diag(cov))


def solve(mean, cov, lower, upper, method="minimum", rf=0.0, target=None):
    """Annual arithmetic moments, annualized daily hurdle, optional minimum return."""
    lo, hi = np.asarray(lower, float), np.asarray(upper, float)
    if (
        not np.all((0 <= lo) & (lo <= hi) & (hi <= 1))
        or lo.sum() > 1 + 1e-12
        or hi.sum() < 1 - 1e-12
    ):
        raise ValueError("Infeasible bounds")
    span = hi - lo
    x = lo + span * ((1 - lo.sum()) / span.sum() if span.sum() else 0)
    constraints = [{"type": "eq", "fun": lambda w: w.sum() - 1}]
    if target is not None:
        constraints.append({"type": "ineq", "fun": lambda w: w @ mean - target})

    def objective(w):
        var = w @ cov @ w
        if method == "minimum":
            return var
        if method == "sharpe":
            return -(w @ mean - rf) / np.sqrt(max(var, 1e-20))
        if method == "parity":
            return np.sum((w * (cov @ w) / max(var, 1e-20) - 1 / len(w)) ** 2)
        raise ValueError("Unknown objective")

    if method == "sharpe":
        x = lo.copy()
        for i in np.argsort(-mean):
            x[i] += min(1 - x.sum(), span[i])
        if x @ mean <= rf:
            raise ValueError("No positive excess return")
    result = minimize(
        objective,
        x,
        method="SLSQP",
        bounds=list(zip(lo, hi)),
        constraints=constraints,
        options={"ftol": 1e-13, "maxiter": 1000},
    )
    if not result.success:
        raise ValueError(result.message)
    if method == "parity" and result.fun > 1e-10:
        raise ValueError("No equal risk solution")
    return result.x
