(function (root) {
  'use strict';
  const E = root.Engine,
    O = root.Optimizer;
  function validate(options) {
    const { train, step, bps, shrink, rate } = options;
    if (
      !Number.isInteger(train) ||
      train < 60 ||
      train > 2520 ||
      ![0, 21, 63, 126, 252].includes(step) ||
      ![bps, shrink, rate].every(Number.isFinite) ||
      bps < 0 ||
      bps > 100 ||
      shrink < 0 ||
      shrink > 1 ||
      rate < 0 ||
      rate > 0.2
    )
      throw Error('请检查训练长度、收缩比例、成本和利率');
  }
  // Last training close t -> first hold return t (from close t to t+1).
  function walk(db, rows, { start, end, benchmark }, options) {
    validate(options);
    const { train, step, bps, shrink, rate, min, max } = options;
    const box = O.bounds(rows, min, max);
    const keys = rows.map((r) => r.key);
    const { days, returns } = E.matrix(db, benchmark ? [...keys, benchmark] : keys, start, end);
    const n = days.length - 1;
    if (n <= train)
      throw Error('当前仅有 ' + n + ' 个日收益，需要超过 ' + train + ' 个。请扩大区间或缩短训练窗口。');
    const rf = 252 * ((1 + rate) ** (1 / 252) - 1);
    const original = rows.map((r) => r.w / 10000);
    const equal = rows.map(() => 1 / rows.length);
    const paths = {};
    const history = [];
    let first;
    for (let t = train; t < n; t += step || n) {
      const model = E.estimate(returns.slice(0, keys.length), t - train, t, shrink);
      const { minimum, sharpe, curve } = O.frontier(model, box, rf, t === train);
      const targets = {
        original: O.describe(model, original, rf),
        equal: O.describe(model, equal, rf),
        minimum,
        sharpe,
        parity: O.parity(model, box, rf),
      };
      if (t === train) first = { targets, curve, model };
      const stop = Math.min(n, t + (step || n));
      const record = { from: days[t - train], asOf: days[t], until: days[stop], weights: {} };
      history.push(record);
      const configs = Object.entries(targets).map(([id, p]) => [id, p?.w, returns]);
      if (benchmark) configs.push(['benchmark', [1], [returns.at(-1)]]);
      for (const [id, w, x] of configs) {
        record.weights[id] = w;
        const p = (paths[id] ??= { nav: [1], traded: 0, cost: 0, dd: 0, peak: 1 });
        if (!w || p.failed) {
          p.failed ??= days[t];
          continue;
        }
        let value = p.nav.at(-1);
        // Both buys and sells are charged. Initial funding and liquidation excluded.
        const trade = p.drift ? O.sum(w.map((v, i) => Math.abs(v - p.drift[i]))) : 0;
        p.traded += trade;
        p.cost += (value * trade * bps) / 10000;
        value *= 1 - (trade * bps) / 10000;
        const amounts = w.map((v) => v * value);
        for (let k = t; k < stop; k++) {
          for (let i = 0; i < w.length; i++) amounts[i] *= 1 + x[i][k];
          value = O.sum(amounts);
          p.nav.push(value);
          p.peak = Math.max(value, p.peak);
          p.dd = Math.min(p.dd, value / p.peak - 1);
        }
        p.drift = amounts.map((v) => v / value);
      }
    }
    return { keys, first, history, paths, days: days.slice(train), box };
  }
  root.walk = walk;
})(typeof self === 'undefined' ? module.exports : self);
