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
  const preparePrint = setupPrint($, m, esc, table);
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
    const short = data.days.length < 30;
    $('annualNote').hidden = !short;
    $('annualNote').open = false;
    $('tableMode').hidden = !state.compare;
    if (short) {
      $('extrapolation').innerHTML = table(
        ['组合', '年化收益', '年化波动', '夏普'],
        rows.map((r) => [label(r), fmt(r.annual), fmt(r.vol), fmt(r.sharpe, false)]),
      );
      for (const k of ['annual', 'vol', 'sharpe']) delete fields[k];
    }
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
              (Object.keys(fields)[i] === 'depth' ? 'warn' : i === 0 ? 'ok' : '') +
              '">' +
              v +
              '</b></div>',
          )
          .join('');
    if (state.compare) {
      for (const row of $('stats').querySelectorAll('tbody tr'))
        Array.from(row.cells)
          .slice(1)
          .forEach((cell, i) => (cell.dataset.metric = Object.values(fields)[i]));
    }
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
    preparePrint(data, state.policy, Boolean(state.benchmark), Object.values(fields), rows.map(vals));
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
            '" title="点击显示或隐藏这条曲线" aria-pressed="' +
            mask[i] +
            '">● ' +
            esc(r.name) +
            '</button><button data-focus="' +
            i +
            '" title="单独查看此组合" aria-label="单独查看第' +
            (i + 1) +
            '条曲线">◎</button></span>',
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
  $('tableMode').onclick = () => {
    const full = $('stats').classList.toggle('full-table');
    $('tableMode').textContent = full ? '指标卡片' : '完整表格';
  };
  $('saveCsv').onclick = () => {
    if (!latest || $('output').getAttribute('aria-busy') === 'true') return;
    // Column positions distinguish identical names. Guard spreadsheet formula prefixes.
    const text = (s) => '"' + s.replace(/^[\s=+\-@]+/, "'$&").replaceAll('"', '""') + '"';
    const header = [
      '日期',
      ...latest.rows.flatMap((r, i) =>
        ['净值', '回撤'].map((k) => text(i + 1 + ' ' + r.name + ' ' + k)),
      ),
    ];
    const lines = latest.days.map((day, i) =>
      [day, ...latest.rows.flatMap((r) => [r.nav[i], r.dd[i]])].join(','),
    );
    Workspace.download(
      new Blob(['\ufeff' + [header.join(','), ...lines].join('\r\n')], {
        type: 'text/csv;charset=utf-8',
      }),
      'ETF-Lab.csv',
    );
  };
  $('saveChart').onclick = () => {
    if (!latest || $('output').getAttribute('aria-busy') === 'true') return;
    const canvas = document.createElement('canvas'),
      source = $('curve'),
      ctx = canvas.getContext('2d');
    const shown = latest.rows.filter((_, i) => mask[i]);
    canvas.width = Math.max(600, source.width);
    canvas.height = source.height + 70 + shown.length * 25;
    ctx.fillStyle = '#101925';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = 'white';
    ctx.font = '16px sans-serif';
    ctx.fillText($('curveTitle').textContent + '  ·  ' + $('window').textContent, 16, 26);
    shown.forEach((r, i) => {
      ctx.fillStyle = r.color;
      ctx.fillText('● ' + r.name, 16, 55 + i * 25, canvas.width - 32);
    });
    ctx.drawImage(source, (canvas.width - source.width) / 2, canvas.height - source.height);
    canvas.toBlob((blob) => {
      if (blob) Workspace.download(blob, 'ETF-Lab.png');
    });
  };
  $('print').onclick = () => window.print();
  return display;
}
