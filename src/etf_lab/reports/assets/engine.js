// Pure daily backtest. The price matrix is decoded once per worker.
(function (root) {
  'use strict';
  function prepare(raw) {
    const { schema, version, dates, columns } = JSON.parse(raw);
    if (schema !== 2 || !dates.length || dates.some((d, i) => i && d <= dates[i - 1]))
      throw Error('日线格式错误');
    const series = Object.create(null);
    for (const [key, values] of Object.entries(columns)) {
      if (values.length !== dates.length) throw Error('行情长度不一致');
      series[key] = Float64Array.from(values, (x) => (Number.isFinite(x) && x > 0 ? x : NaN));
    }
    return { dates, series, version };
  }

  function normalize(weights) {
    const pairs = Object.entries(weights);
    if (pairs.some(([, w]) => !Number.isFinite(w) || w < 0)) throw Error('权重必须为非负数');
    const total = pairs.reduce((sum, [, w]) => sum + w, 0);
    if (!(total > 0 && isFinite(total))) throw Error('至少需要一项正权重');
    return pairs.filter(([, w]) => w > 0).map(([key, w]) => [key, w / total]);
  }

  function moments(xs) {
    if (xs.every((x) => x === xs[0]))
      return { dev: new Float64Array(xs.length), ss: 0, sd: xs.length > 1 ? 0 : null, mean: xs[0] };
    const mean = xs.reduce((s, x) => s + x, 0) / xs.length;
    const dev = xs.map((x) => x - mean);
    const ss = dev.reduce((s, x) => s + x * x, 0);
    return { dev, ss, sd: xs.length > 1 ? Math.sqrt(ss / (xs.length - 1)) : null, mean };
  }
  function correlation(arrays) {
    const vectors = arrays.map(moments);
    return vectors.map((a) =>
      vectors.map((b) =>
        a.ss * b.ss
          ? Math.max(
              -1,
              Math.min(1, a.dev.reduce((s, x, i) => s + x * b.dev[i], 0) / Math.sqrt(a.ss * b.ss)),
            )
          : null,
      ),
    );
  }

  function simulate(cols, pairs, days, rf, policy) {
    const n = days.length,
      nav = new Float64Array(n),
      dd = new Float64Array(n),
      ret = new Float64Array(n - 1);
    const assets = pairs.map(([key, w]) => ({ prices: cols[key], w, units: w / cols[key][0] }));
    nav[0] = 1;
    let peak = 0,
      top = 0,
      trough = 0,
      previous = assets.reduce((s, a) => s + a.units * a.prices[0], 0);
    for (let i = 1; i < n; i++) {
      let value = 0;
      for (const a of assets) value += a.units * a.prices[i];
      if (policy === 'daily') for (const a of assets) a.units = (value * a.w) / a.prices[i];
      ret[i - 1] = value / previous - 1;
      nav[i] = nav[i - 1] * (1 + ret[i - 1]);
      previous = value;
      if (nav[i] > nav[peak]) peak = i;
      dd[i] = nav[i] / nav[peak] - 1;
      if (dd[i] < dd[trough]) {
        top = peak;
        trough = i;
      }
    }
    const daily = (1 + rf) ** (1 / 252) - 1;
    const excess = moments(ret.map((x) => x - daily));
    const sd = moments(ret).sd;
    const years = (Date.parse(days.at(-1)) - Date.parse(days[0])) / 86400000 / 365.25;
    const annual = nav[n - 1] ** (1 / years) - 1;
    return {
      nav,
      dd,
      total: nav[n - 1] - 1,
      annual: Number.isFinite(annual) ? annual : null,
      vol: sd === null ? null : sd * Math.sqrt(252),
      sharpe: excess.sd ? (excess.mean / excess.sd) * Math.sqrt(252) : null,
      depth: dd[trough],
      peak: days[top],
      trough: days[trough],
    };
  }

  function align({ dates, series }, keys, start, end) {
    if (keys.some((k) => !series[k])) throw Error('找不到对应日线');
    const valid = [];
    for (let i = 0; i < dates.length; i++) if (keys.every((k) => series[k][i] > 0)) valid.push(i);
    const range = [dates[valid[0]], dates[valid.at(-1)]];
    if (!valid.length) return { error: '没有共同交易日，请更换标的或基准' };
    const ix = valid.filter((i) => dates[i] >= start && dates[i] <= end);
    if (ix.length < 2) return { range, error: '共同价格不足两个交易日，请扩大区间' };
    const days = ix.map((i) => dates[i]);
    const cols = Object.fromEntries(keys.map((k) => [k, Float64Array.from(ix, (i) => series[k][i])]));
    return { range, days, cols };
  }

  function matrix(db, keys, start, end) {
    const { days, cols, error } = align(db, keys, start, end);
    if (error) throw Error(error);
    const returns = keys.map((key) => cols[key].subarray(1).map((p, i) => p / cols[key][i] - 1));
    return { days, returns };
  }

  function estimate(returns, from, to, shrink = 0) {
    if (
      !(from >= 0 && to - from >= 2 && shrink >= 0 && shrink <= 1) ||
      returns.some((col) => col.length < to)
    )
      throw Error('训练区间或收缩系数无效');
    const stats = returns.map((col) => moments(col.subarray(from, to)));
    const mean = stats.map((a) => a.mean * 252);
    const cov = stats.map((a, i) =>
      stats.map(
        (b, j) =>
          ((a.dev.reduce((s, x, t) => s + x * b.dev[t], 0) * 252) / (to - from - 1)) *
          (i === j ? 1 : 1 - shrink),
      ),
    );
    return { mean, cov };
  }

  function compute({ dates, series }, { portfolios, benchmark, start, end, policy, rf, training }) {
    if (!['daily', 'never'].includes(policy) || !Number.isFinite(rf) || rf <= -1)
      throw Error('回测参数有误');
    if (!portfolios.length || portfolios.length > 4) throw Error('请选择 1 至 4 个组合');
    const groups = portfolios.map(normalize);
    const symbols = [...new Set(groups.flat().map((x) => x[0]))];
    const keys = benchmark ? [...symbols, benchmark] : symbols;
    const aligned = align({ dates, series }, keys, start, end);
    if (aligned.error) return aligned;
    const { days, range, cols } = aligned;
    const rows = groups.map((g) => simulate(cols, g, days, rf, policy));
    if (benchmark) {
      const ref = simulate(cols, [[benchmark, 1]], days, rf, 'never');
      rows.forEach((r) => (r.excess = r.total - ref.total));
      rows.push(ref);
    }
    const corr = correlation(rows.map(({ nav }) => nav.subarray(1).map((x, i) => x / nav[i] - 1)));
    // Training includes zero-weight candidates, and only the active portfolio.
    let trainingDays;
    if (training) {
      const universe = benchmark ? [...training, benchmark] : training;
      trainingDays = 0;
      for (let i = 0; i < dates.length; i++) {
        if (dates[i] >= start && dates[i] <= end && universe.every((k) => series[k]?.[i] > 0))
          trainingDays++;
      }
    }
    return { days, range, rows, corr, trainingDays };
  }
  root.Engine = { align, matrix, estimate, prepare, normalize, compute, correlation };
})(typeof self === 'undefined' ? module.exports : self);
