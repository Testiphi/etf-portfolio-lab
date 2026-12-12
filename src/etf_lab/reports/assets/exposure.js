(function (root) {
  function exposures(rows, snapshot) {
    const map = new Map();
    for (const r of rows) {
      if (!r.w) continue;
      for (const [key, [name, share]] of Object.entries(
        snapshot.holdings[r.key] || {},
      )) {
        const record = map.get(key) || { key, name, weight: 0, via: [] };
        record.weight += (share * r.w) / 10000;
        record.via.push(r.key);
        map.set(key, record);
      }
    }
    return [...map.values()].sort((a, b) => b.weight - a.weight);
  }
  function stress(rows, types, s) {
    const effects = rows.map(({ key, w }) => {
      const us = ['513100', '513500'].includes(key);
      const move = us ? (1 + s.us) * (1 + s.fx) - 1 : s[types[key]];
      return { key, move, impact: (w / 10000) * move };
    });
    return { effects, total: effects.reduce((a, r) => a + r.impact, 0) };
  }
  root.RiskLab = { stress, exposures };
})(typeof self === 'undefined' ? module.exports : self);

function setupRisk({ $, m, active, esc, fmt }) {
  const snapshot = m.factors;
  const table = (headers, rows) =>
    '<div class="scrollTable"><table><thead><tr>' +
    headers.map((v) => '<th>' + v + '</th>').join('') +
    '</tr></thead><tbody>' +
    rows
      .map(
        (row) =>
          '<tr>' + row.map((v) => '<td>' + esc(v) + '</td>').join('') + '</tr>',
      )
      .join('') +
    '</tbody></table></div>';
  const config = {
    broad: ['境内权益', -10],
    bond: ['债券价格', -2],
    gold: ['黄金', 5],
    us: ['美股', -12],
    fx: ['美元兑人民币', 3],
    cross_border: ['其他跨境', -8],
  };
  $('shock').innerHTML = Object.entries(config)
    .map(
      ([k, [name, v]]) =>
        '<label>' +
        name +
        ' %<input id="s-' +
        k +
        '" type="number" min="-100" max="300" step="0.1" value="' +
        v +
        '"></label>',
    )
    .join('');
  function draw() {
    if (!$('riskLab').open) return;
    const rows = active().rows.filter((r) => r.w);
    $('riskLabel').textContent =
      active().name +
      ' · 持仓披露 ' + snapshot.holdings_date + ' · 归因截至 ' +
      snapshot.date +
      ' · 不随回测日期变化';
    if (Portfolio.sum(rows) !== 10000) {
      $('riskBody').hidden = true;
      $('riskLabel').textContent += ' · 请将权重配满';
      return;
    }
    $('riskBody').hidden = false;
    const stocks = RiskLab.exposures(rows, snapshot);
    $('penetration').innerHTML =
      '<p>已披露成分覆盖组合 ' +
      fmt(stocks.reduce((s, r) => s + r.weight, 0)) +
      ' · 仅列已知部分，未重新归一化</p>' +
      (stocks.length
        ? table(
            ['股票', '代码', '来源 ETF', '组合权重'],
            stocks.map((r) => [
              r.name,
              r.key.split('.')[1],
              r.via.join(' / '),
              fmt(r.weight),
            ]),
          )
        : '该组合没有匹配的披露持仓。');
    const factors = rows.filter((r) => snapshot.models[r.key]);
    $('usFactors').innerHTML = factors.length
      ? table(
          [
            '标的',
            '美股指数收益',
            '汇率',
            '残差',
            'ETF',
            '指数 β',
            '汇率 β',
            'R²',
          ],
          factors.map((r) => {
            const p = snapshot.models[r.key];
            return [
              r.key + ' · ' + p.series,
              fmt(p.equity),
              fmt(p.fx),
              fmt(p.residual),
              fmt(p.etf),
              p.beta[0].toFixed(2),
              p.beta[1].toFixed(2),
              p.r2.toFixed(2),
            ];
          }),
        ) +
        '<p>' +
        factors
          .map((r) => {
            const p = snapshot.models[r.key];
            return (
              r.key +
              ' · ' +
              p.start +
              ' 至 ' +
              p.end +
              ' · ' +
              p.n +
              ' 个收益日'
            );
          })
          .join(' / ') +
        '</p>'
      : '当前未配置纳指 ETF（513100）或标普 ETF（513500）。';
    const inputs = Object.keys(config).map((k) => $('s-' + k));
    if (inputs.some((e) => !e.value || !e.checkValidity())) {
      $('shockResult').textContent =
        '冲击需在 -100% 至 300% 内，保留一位小数。';
      return;
    }
    const scenario = Object.fromEntries(
      Object.keys(config).map((k) => [k, +$('s-' + k).value / 100]),
    );
    const { total, effects } = RiskLab.stress(rows, m.types, scenario);
    $('shockResult').innerHTML =
      '<h2>组合情景变化 ' +
      fmt(total) +
      '</h2>' +
      table(
        ['资产', '假设变化', '组合贡献'],
        effects.map((r) => [m.funds[r.key][0], fmt(r.move), fmt(r.impact)]),
      );
  }
  $('riskLab').ontoggle = draw;
  $('shock').oninput = draw;
  return draw;
}
