// Results are only replaced after the controller accepts a current worker response.
function createResults({ $, m, esc, bp, fmt, timing }) {
  let latest,
    previous,
    mask = [];
  const table = (headers, rows) =>
    '<table><thead><tr>' +
    headers.map((x) => '<th>' + x + '</th>').join('') +
    '</tr></thead><tbody>' +
    rows.map((row) => '<tr>' + row.map((x) => '<td>' + x + '</td>').join('') + '</tr>').join('') +
    '</tbody></table>';
  const label = (r) => '<span style="color:' + r.color + '">' + esc(r.name) + '</span>';
  function display(data, state, selected) {
    latest = data;
    const signature = selected.join(',') + '|' + state.benchmark;
    if (signature !== previous) mask = [];
    previous = signature;
    const { rows } = latest;
    const fields = {
      total: '累计收益',
      annual: '年化收益',
      vol: '年化波动',
      depth: '最大回撤',
      sharpe: '夏普',
      excess: '累计超额',
    };
    if (!state.benchmark) delete fields.excess;
    const vals = (r) => Object.keys(fields).map((k) => fmt(r[k], k !== 'sharpe'));
    $('stats').innerHTML = state.compare
      ? table(
          ['组合', ...Object.values(fields)],
          rows.map((r) => [label(r), ...vals(r)]),
        )
      : vals(rows[0])
          .map(
            (v, i) =>
              '<div><small>' +
              Object.values(fields)[i] +
              '</small><b class="' +
              (i === 3 ? 'warn' : i === 0 ? 'ok' : '') +
              '">' +
              v +
              '</b></div>',
          )
          .join('');
    const groups = selected.map((i) => state.list[i].rows);
    const keys = [...new Set(groups.flat().map((r) => r.key))];
    $('allocation').innerHTML = table(
      ['ETF', ...groups.map((_, i) => label(rows[i]))],
      keys.map((k) => [
        esc(m.funds[k][0]),
        ...groups.map((g) => bp(g.find((r) => r.key === k)?.w || 0)),
      ]),
    );
    $('corr').innerHTML = table(
      ['组合', ...rows.map(label), '峰值 → 谷底'],
      rows.map((r, i) => [
        label(r),
        ...latest.corr[i].map((x) => fmt(x, false)),
        r.peak + ' → ' + r.trough,
      ]),
    );
    if (mask.length !== rows.length) mask = rows.map(() => true);
    legend();
  }
  function legend() {
    $('legend').innerHTML =
      latest.rows
        .map(
          (r, i) =>
            '<span style="--c:' +
            r.color +
            '"><button data-toggle="' +
            i +
            '" class="' +
            (mask[i] ? '' : 'off') +
            '">● ' +
            esc(r.name) +
            '</button><button data-focus="' +
            i +
            '" title="单独查看">◎</button></span>',
        )
        .join('') + '<button>全部</button>';
    const begin = performance.now();
    Charts.draw(latest, mask);
    timing.chart = performance.now() - begin;
  }
  $('legend').onclick = (e) => {
    if (!e.target.matches('button')) return;
    const { toggle, focus } = e.target.dataset;
    if (toggle != null) mask[toggle] = !mask[toggle];
    else mask = mask.map((_, i) => focus == null || i === +focus);
    if (!mask.some(Boolean)) mask.fill(true);
    legend();
    const selector =
      toggle != null
        ? '[data-toggle="' + toggle + '"]'
        : focus != null
          ? '[data-focus="' + focus + '"]'
          : ':scope > button';
    $('legend').querySelector(selector)?.focus({ preventScroll: true });
  };
  return display;
}
