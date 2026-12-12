// Percentages are stored as integer basis points, including unfinished edits.
(function (root) {
  const own = (o, k) => Object.hasOwn(o, k);
  const sum = (rows) => rows.reduce((s, r) => s + r.w, 0);
  function distribute(rows, mode, skip) {
    const free = rows.filter((r) => !r.lock && r !== skip);
    const left = 10000 - sum(rows) + sum(free);
    if (!free.length || left < 0) return false;
    const total = sum(free);
    let used = 0,
      cumulative = 0;
    free.forEach((r, i) => {
      cumulative += r.w;
      const fraction = mode === 'equal' || !total ? (i + 1) / free.length : cumulative / total;
      const target = Math.round(fraction * left);
      r.w = target - used;
      used = target;
    });
    return true;
  }

  function check(s, m) {
    const idx = (i) => Number.isInteger(i) && i >= 0 && i < s.list.length;
    const date = (d) =>
      typeof d === 'string' &&
      /^\d{4}-\d\d-\d\d$/.test(d) &&
      isFinite(Date.parse(d)) &&
      new Date(d).toISOString().slice(0, 10) === d;
    if (
      !s ||
      s.v !== 2 ||
      !Array.isArray(s.list) ||
      !s.list.length ||
      s.list.length > 16 ||
      !idx(s.active) ||
      !Array.isArray(s.selected) ||
      !s.selected.length ||
      s.selected.length > 4 ||
      !s.selected.every(idx) ||
      new Set(s.selected).size !== s.selected.length ||
      typeof s.compare !== 'boolean' ||
      typeof s.auto !== 'boolean' ||
      (s.compare && !s.selected.includes(s.active)) ||
      !['daily', 'never'].includes(s.policy) ||
      !['1', '3', '6', '12', '36', '60', 'ytd', 'all', 'custom'].includes(s.period) ||
      !date(s.start) ||
      !date(s.end) ||
      s.start > s.end ||
      typeof s.benchmark !== 'string' ||
      (s.benchmark && !own(m.indices, s.benchmark))
    )
      return false;
    return s.list.every(
      (p) =>
        p &&
        typeof p.name === 'string' &&
        p.name.length <= 32 &&
        Array.isArray(p.rows) &&
        p.rows.length <= Object.keys(m.funds).length &&
        p.rows.every(
          (r) =>
            r &&
            typeof r.key === 'string' &&
            own(m.funds, r.key) &&
            Number.isInteger(r.w) &&
            r.w >= 0 &&
            r.w <= 10000 &&
            typeof r.lock === 'boolean',
        ) &&
        new Set(p.rows.map((r) => r.key)).size === p.rows.length,
    );
  }
  function seed(m) {
    return {
      v: 2,
      list: m.presets.map((p) => ({
        name: p.name,
        rows: Object.entries(p.weights).map(([key, x]) => ({
          key,
          w: Math.round(x * 10000),
          lock: false,
        })),
      })),
      active: 0,
      selected: [0, 1],
      compare: false,
      auto: true,
      start: m.first,
      end: m.last,
      period: 'all',
      policy: 'daily',
      benchmark: Object.keys(m.indices)[0] || '',
    };
  }
  function share(s) {
    const ids = s.compare ? s.selected : [s.active];
    const { period, start, end, benchmark, policy } = s;
    const groups = ids.map((i) => s.list[i].rows.map((r) => [r.key, r.w]));
    if (groups.some((g) => g.reduce((a, x) => a + x[1], 0) !== 10000))
      throw Error('请先将组合配满 100%');
    return encodeURIComponent(JSON.stringify({ v: 2, period, start, end, benchmark, policy, groups }));
  }
  function restore(hash, m) {
    if (hash.length > 6000) throw Error();
    const { v, period, start, end, benchmark, policy, groups } = JSON.parse(decodeURIComponent(hash));
    if (
      !Array.isArray(groups) ||
      groups.length > 4 ||
      groups.some(
        (g) => !Array.isArray(g) || g.some((pair) => !Array.isArray(pair) || pair.length !== 2),
      )
    )
      throw Error();
    const list = groups.map((g, i) => ({
      name: '分享组合 ' + (i + 1),
      rows: g.map(([key, w]) => ({ key, w, lock: false })),
    }));
    const s = {
      v,
      list,
      period,
      start,
      end,
      benchmark,
      policy,
      active: 0,
      selected: list.map((_, i) => i),
      compare: list.length > 1,
      auto: true,
    };
    if (!check(s, m) || list.some((p) => sum(p.rows) !== 10000)) throw Error();
    return s;
  }
  root.Portfolio = { sum, distribute, check, seed, share, restore };
})(typeof self === 'undefined' ? module.exports : self);
