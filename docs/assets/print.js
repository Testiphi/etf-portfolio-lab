// Build vector paths only when the browser starts printing.
function setupPrint($, m, esc, table) {
  const inks = ['#006754', '#204ba1', '#9d4600', '#79218a', '#343d49'];
  let render;
  const clean = () => $('printReport')?.remove();
  window.addEventListener('afterprint', clean);
  window.addEventListener('beforeprint', () => {
    clean();
    if (
      !render ||
      $('output').hidden ||
      $('charts').hidden ||
      $('output').getAttribute('aria-busy') === 'true'
    )
      return;
    const paper = document.createElement('article');
    paper.id = 'printReport';
    paper.innerHTML = render();
    document.body.append(paper);
  });
  return ({ days, rows }, policy, benchmark, fields, values) => {
    const dash = (i) => (benchmark && i === rows.length - 1 ? '6 4' : 'none');
    const line = (i, points) =>
      '<polyline fill="none" stroke="' +
      inks[i] +
      '" stroke-width="1.7" stroke-dasharray="' +
      dash(i) +
      '" points="' +
      points +
      '"/>';
    function graph(field) {
      const base = field === 'nav' ? 1 : 0;
      let low = base,
        high = base;
      for (const r of rows)
        for (const n of r[field]) {
          low = Math.min(low, n);
          high = Math.max(high, n);
        }
      const span = high - low || 0.01;
      const labels = [0, 0.5, 1].map((f) => {
        const v = low + f * span,
          y = 128 - f * 116;
        return (
          '<path d="M65 ' +
          y +
          'H742" stroke="#ced7dc"/><text x="60" y="' +
          (y + 4) +
          '" text-anchor="end">' +
          (base ? v.toFixed(4) : (100 * v).toFixed(2) + '%') +
          '</text>'
        );
      });
      return (
        '<svg viewBox="0 0 750 151">' +
        labels.join('') +
        rows
          .map((r, i) =>
            line(
              i,
              Array.from(
                r[field],
                (v, j) =>
                  (65 + (677 * j) / (days.length - 1)).toFixed(2) +
                  ',' +
                  (128 - (116 * (v - low)) / span).toFixed(2),
              ).join(' '),
            ),
          )
          .join('') +
        '<text x="65" y="148">' +
        days[0] +
        '</text><text text-anchor="end" x="742" y="148">' +
        days.at(-1) +
        '</text></svg>'
      );
    }
    render = () =>
      '<h1>ETF Portfolio Lab · ' +
      (m.demo ? '模拟数据 · 非真实行情' : '历史回测') +
      '</h1>' +
      '<p>' +
      days[0] +
      ' 至 ' +
      days.at(-1) +
      ' · ' +
      days.length +
      ' 个共同交易日 · ' +
      (policy === 'daily' ? '每日再平衡' : '买入持有') +
      ' · 无风险年利率 ' +
      (100 * m.rf).toFixed(4) +
      '%</p>' +
      table(
        ['组合', ...fields],
        rows.map((r, i) => [
          '<svg width="32" height="10">' +
            line(i, '0,5 32,5') +
            '</svg> ' +
            esc(r.name) +
            (dash(i) !== 'none' ? '（基准）' : ''),
          ...values[i],
        ]),
      ) +
      '<h2>归一化净值</h2>' +
      graph('nav') +
      '<h2>回撤</h2>' +
      graph('dd') +
      '<p>包括全部所选序列。未计交易成本，历史表现不代表未来。' +
      (days.length < 30 ? '不足 30 个交易日，省略年化指标和夏普。' : '') +
      '</p>' +
      '<h2>目标权重</h2>' +
      $('allocation').innerHTML;
  };
}
