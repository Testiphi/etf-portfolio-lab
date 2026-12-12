(function (root) {
  function smile(term, liquid) {
    return term.options
      .filter(
        (r) =>
          r.iv != null &&
          (!liquid || r.volume > 0) &&
          r.side === (r.strike >= term.forward ? 'C' : 'P'),
      )
      .map((r) => [r.strike / term.forward, r.iv])
      .sort((a, b) => a[0] - b[0]);
  }
  function interpolate(points, x) {
    const i = points.findIndex(([a]) => a >= x);
    if (i < 0) return null;
    if (points[i][0] === x) return points[i][1];
    if (!i) return null;
    const [a, l] = points[i - 1],
      [b, h] = points[i];
    return l + ((h - l) * (x - a)) / (b - a);
  }
  root.Surface = { smile, interpolate };
})(typeof self === 'undefined' ? module.exports : self);

function setupChain({ $, m, fmt, esc }) {
  const data = m.chain;
  $('sourceDay').href=data.source;
  const table = (columns, rows) =>
    '<table><thead><tr>' +
    columns.map((x) => '<th>' + x + '</th>').join('') +
    '</tr></thead><tbody>' +
    rows
      .map(
        (row) =>
          '<tr>' + row.map((v) => '<td>' + esc(v) + '</td>').join('') + '</tr>',
      )
      .join('') +
    '</tbody></table>';
  const num = (v, n = 2) => (v == null ? '—' : v.toFixed(n));
  const all = data.terms.flatMap((t) => t.options);
  $('chainInfo').textContent =
    data.date +
    ' · 中金所历史日报 · 沪深 300 收盘 ' +
    data.spot +
    ' · ' +
    all.length +
    ' 个 IO 合约 · 零成交 ' +
    all.filter((r) => !r.volume).length +
    ' · IV 无解 ' +
    all.filter((r) => r.iv == null).length;
  $('chainNote').textContent =
    '模型假设 · 连续年利率 ' +
    fmt(data.rate) +
    '，ACT/365。缺失 IV 和敏感性显示为 —。';
  $('expiry').innerHTML = data.terms
    .map((t) => '<option>' + esc(t.month) + '</option>')
    .join('');
  $('futuresGrid').innerHTML = table(
    ['合约', '收盘', '结算', '基差', '成交量', '持仓量'],
    data.futures.map((r) => [
      r.code,
      r.close,
      r.settle,
      num(r.basis),
      r.volume,
      r.oi,
    ]),
  );
  function draw() {
    const term = data.terms.find((t) => t.month === $('expiry').value);
    const liquid = $('liquid').value,
      side = $('side').value;
    const rows = term.options.filter(
      (r) =>
        (!side || r.side === side) &&
        (!liquid || r.volume) &&
        String(r.strike).includes($('strike').value.trim()),
    );
    $('termInfo').textContent =
      '估计到期 ' +
      term.end +
      ' · 平价远期 ' +
      num(term.forward) +
      ' · ' +
      rows.length +
      ' 条记录';
    $('chainRows').innerHTML = rows.length
      ? table(
          [
            '合约',
            '结算',
            '成交量',
            '持仓量',
            'IV',
            'Delta',
            'Gamma',
            'Vega',
            'Theta',
          ],
          rows.map((r) => [
            r.code,
            r.settle,
            r.volume,
            r.oi,
            fmt(r.iv),
            num(r.delta, 3),
            num(r.gamma, 6),
            num(r.vega),
            num(r.theta),
          ]),
        )
      : '当前筛选没有合约。';
  }
  function heat() {
    const ticks = [0.85, 0.9, 0.95, 0.975, 1, 1.025, 1.05, 1.1, 1.15];
    const points = data.terms.map((t) => Surface.smile(t, $('liquid').value));
    const values = points.map((p) =>
      ticks.map((x) => Surface.interpolate(p, x)),
    );
    const max = Math.max(0.01, ...values.flat().filter(Boolean));
    $('surface').innerHTML = table(
      ['到期月', ...ticks.map((x) => +(x * 100).toFixed(1) + '%')],
      values.map((row, i) => [data.terms[i].month, ...row.map((v) => fmt(v))]),
    );
    $('surface')
      .querySelectorAll('tbody tr')
      .forEach((tr, i) =>
        values[i].forEach((v, j) => {
          if (v == null) return;
          const cell = tr.children[j + 1];
          cell.style.background =
            'rgba(65,221,190,' + (0.1 + (0.82 * v) / max) + ')';
          if (v / max > 0.52) cell.style.color = '#08131e';
        }),
      );
  }
  $('chainLab').ontoggle = () => {
    if ($('chainLab').open) {
      heat();
      draw();
    }
  };
  for (const id of ['expiry', 'side', 'strike', 'liquid'])
    $(id).oninput = () => {
      draw();
      if (id === 'liquid') heat();
    };
}
