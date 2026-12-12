// Long-only box constraints. Every pair transfer preserves the fully invested budget.
(function (root) {
  'use strict';
  const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
  const mul = (A, x) => A.map((r) => dot(r, x));
  const sum = (a) => a.reduce((s, x) => s + x, 0);
  function bounds(rows, min, max) {
    if (!Number.isInteger(min) || !Number.isInteger(max) || min < 0 || max > 10000 || min > max)
      throw Error('请检查权重上下限');
    const lo = rows.map((r) => (r.lock ? r.w : min) / 1e4),
      hi = rows.map((r) => (r.lock ? r.w : max) / 1e4);
    if (sum(lo) > 1 + 1e-12 || sum(hi) < 1 - 1e-12) throw Error('约束不可行，请调整上下限或解除锁定');
    return { lo, hi };
  }
  function fill({ lo, hi }, scores) {
    const w = lo.slice();
    let cash = 1 - sum(w);
    for (const i of w.map((_, i) => i).sort((a, b) => scores[b] - scores[a])) {
      const delta = Math.max(0, Math.min(cash, hi[i] - w[i]));
      w[i] += delta;
      cash -= delta;
    }
    return w;
  }
  // Minimize 1/2 w' C w - lambda mu' w. Stop at the feasible KKT gap.
  function qp({ cov, mean }, box, lambda = 0, initial) {
    const { lo, hi } = box;
    const w = initial ? initial.slice() : fill(box, mean);
    const g = mul(cov, w).map((v, i) => v - lambda * mean[i]);
    for (let step = 0; step < 30000; step++) {
      let buy = -1,
        sell = -1;
      for (let i = 0; i < w.length; i++) {
        if (w[i] < hi[i] - 1e-13 && (buy < 0 || g[i] < g[buy])) buy = i;
        if (w[i] > lo[i] + 1e-13 && (sell < 0 || g[i] > g[sell])) sell = i;
      }
      if (buy < 0 || sell < 0 || g[sell] - g[buy] <= 1e-11) return w;
      const a = cov[buy][buy] + cov[sell][sell] - 2 * cov[buy][sell];
      const d = Math.min(
        w[sell] - lo[sell],
        hi[buy] - w[buy],
        a > 0 ? (g[sell] - g[buy]) / a : Infinity,
      );
      w[buy] += d;
      w[sell] -= d;
      for (let k = 0; k < w.length; k++) g[k] += d * (cov[k][buy] - cov[k][sell]);
    }
    throw Error('二次规划未收敛，请提高协方差收缩比例');
  }
  function describe({ cov, mean }, w, rf) {
    const marginal = mul(cov, w),
      variance = dot(w, marginal),
      vol = Math.sqrt(Math.max(0, variance)),
      mu = dot(mean, w);
    return {
      w,
      mu,
      vol,
      sharpe: vol > 1e-10 ? (mu - rf) / vol : null,
      rc: w.map((x, i) => (vol > 1e-10 ? (x * marginal[i]) / variance : null)),
    };
  }
  function frontier(model, box, rf, points = true) {
    const minimum = describe(model, qp(model, box), rf);
    const extreme = fill(box, model.mean),
      cap = dot(extreme, model.mean);
    const curve = [minimum];
    let last = minimum,
      left = 0,
      right = 1e-6;
    // At the positive tangency, lambda = variance / excess mean.
    const gap = (p, t) => p.vol * p.vol - t * (p.mu - rf);
    for (let i = 0; i < 50; i++) {
      last = describe(model, qp(model, box, right, last.w), rf);
      if (points) curve.push(last);
      if ((!points || cap - last.mu <= 1e-10) && (cap <= rf || gap(last, right) <= 0)) break;
      right *= 2;
    }
    let sharpe = null;
    if (cap > rf + 1e-12 && minimum.vol > 1e-10) {
      for (let j = 0; j < 48; j++) {
        const t = (left + right) / 2;
        sharpe = describe(model, qp(model, box, t, last.w), rf);
        if (gap(sharpe, t) > 0) left = t;
        else right = t;
      }
    }
    return { minimum, sharpe, curve };
  }
  // Positive log-barrier risk budgeting, normalized only after convergence.
  function parity(model, box, rf) {
    const C = model.cov;
    if (C.some((r, i) => r[i] <= 1e-18)) return null;
    const x = C.map((r, i) => 1 / Math.sqrt(r[i]));
    for (let iter = 0; iter < 2000; iter++) {
      for (let i = 0; i < x.length; i++) {
        const b = dot(C[i], x) - C[i][i] * x[i];
        x[i] = (Math.hypot(b, 2 * Math.sqrt(C[i][i])) - b) / (2 * C[i][i]);
      }
      const total = sum(x),
        p = describe(
          model,
          x.map((v) => v / total),
          rf,
        );
      if (p.vol > 1e-10 && p.rc.every((v) => Math.abs(v - 1 / x.length) < 1e-9)) {
        return p.w.every((v, i) => v >= box.lo[i] - 1e-10 && v <= box.hi[i] + 1e-10) ? p : null;
      }
    }
    return null;
  }
  root.Optimizer = { parity, frontier, bounds, fill, qp, describe, dot, sum, mul };
})(typeof self === 'undefined' ? module.exports : self);
