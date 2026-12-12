function setupResearch({ $, esc, m, active, state, run, apply }) {
  const names = {
    original: '原组合',
    equal: '等权',
    minimum: '最小方差',
    sharpe: '最大夏普',
    parity: '风险平价',
    benchmark: '基准指数',
  };
  const colors = {
    original: '#80aaff',
    equal: '#f2ba68',
    minimum: '#53debf',
    sharpe: '#bc9aff',
    parity: '#ff887e',
    benchmark: '#93a5ba',
  };
  const f = (x) => (x == null ? '—' : (100 * x).toFixed(2) + '%');
  const label = (k) => '<b style="color:' + colors[k] + '">● ' + names[k] + '</b>';
  const table = (headers, rows) =>
    '<table><thead><tr>' +
    headers.map((x) => '<th>' + x + '</th>').join('') +
    '</tr></thead><tbody>' +
    rows.map((row) => '<tr>' + row.map((v) => '<td>' + v + '</td>').join('') + '</tr>').join('') +
    '</tbody></table>';
  let data,
    token = 0;
  let available = 0;
  function preview(days) {
    available = Math.max(0, days - 1);
    const train = Number($('train').value);
    const valid = $('train').value !== '' && $('train').checkValidity();
    const short = available <= train;
    $('training').textContent =
      '可用 ' +
      available +
      ' 个日收益 · ' +
      (!valid
        ? '训练窗口应为 60 到 2520 个交易日'
        : short
          ? '训练需 ' + train + ' 日，样本外至少还需 1 日'
          : '训练 ' + train + ' 日 · 样本外 ' + (available - train) + ' 日');
    $('solve').disabled = !valid || short;
    $('extend').hidden = !short || state().period === '36' || available >= 700;
    $('shorten').hidden = !short || available < 61;
    if (short && $('extend').hidden && $('shorten').hidden)
      $('training').textContent += '。请扩大日期范围或检查候选标的。';
  }
  $('shorten').onclick = () => {
    $('train').value = Math.max(60, Math.floor(available * 0.7));
    $('train').dispatchEvent(new Event('input', { bubbles: true }));
    $('advanced').open = true;
  };
  $('goal').onchange = () => {
    if (!data) return;
    if (data.first.targets[$('goal').value]) {
      $('strategy').value = $('goal').value;
      weights();
      $('notice').textContent = '';
    } else clear('该目标在当前约束下不可用，请调整约束。');
  };
  function clear(msg = '') {
    token++;
    data = null;
    $('notice').textContent = msg;
    $('researchOutput').hidden = true;
    $('universe').textContent =
      '仅优化「' +
      active().name +
      '」 · ' +
      active().rows.length +
      ' 只资产 · 使用上方请求日期与基准，调仓规则独立设置。';
  }
  function path(id, lines, horizontal, vertical) {
    const canvas = $(id),
      c = canvas.getContext('2d'),
      w = canvas.clientWidth,
      h = 230;
    if (!w) return;
    canvas.width = w * 2;
    canvas.height = h * 2;
    c.scale(2, 2);
    const xmax = Math.max(0.001, ...lines.map((l) => Math.max(...l.x)));
    const lo = Math.min(0, ...lines.map((l) => Math.min(...l.y)));
    const hi = Math.max(lo + 0.001, ...lines.map((l) => Math.max(...l.y)));
    const X = (v) => 54 + ((w - 80) * v) / xmax,
      Y = (v) => 20 + ((hi - v) / (hi - lo)) * 165;
    c.font = '11px Segoe UI';
    c.fillStyle = '#aabbce';
    c.fillText(vertical, 3, 11);
    for (let i = 0; i <= 4; i++) {
      const v = lo + ((hi - lo) * i) / 4;
      c.fillStyle = '#283649';
      c.fillRect(54, Y(v), w - 70, 1);
      c.fillStyle = '#aabbce';
      c.fillText(id === 'frontier' ? f(v) : v.toFixed(2), 2, Y(v) + 3);
    }
    c.textAlign = 'center';
    for (let i = 0; i <= 2; i++)
      c.fillText(
        id === 'frontier' ? f((xmax * i) / 2) : data.days[Math.round((xmax * i) / 2)].slice(0, 7),
        X((xmax * i) / 2),
        203,
      );
    c.fillText(horizontal, w / 2, 224);
    for (const l of lines) {
      c.strokeStyle = c.fillStyle = l.color;
      c.lineWidth = 1.7;
      c.beginPath();
      if (l.x.length === 1) {
        c.arc(X(l.x[0]), Y(l.y[0]), 5, 0, Math.PI * 2);
        c.fill();
      } else {
        l.x.forEach((v, i) => c.lineTo(X(v), Y(l.y[i])));
        c.stroke();
      }
    }
  }
  function plots() {
    if (!data || !$('research').open) return;
    const { curve, targets } = data.first;
    path(
      'frontier',
      [
        { x: curve.map((p) => p.vol), y: curve.map((p) => p.mu), color: '#dae8f9' },
        ...Object.entries(targets)
          .filter(([, p]) => p)
          .map(([k, p]) => ({ x: [p.vol], y: [p.mu], color: colors[k] })),
      ],
      '年化波动',
      '算术年化收益',
    );
    path(
      'outcurve',
      Object.entries(data.paths)
        .filter(([, p]) => !p.failed)
        .map(([k, p]) => ({ x: p.nav.map((_, i) => i), y: p.nav, color: colors[k] })),
      '共同交易日',
      '净值',
    );
  }
  function weights() {
    const { history, first, keys } = data,
      k = $('strategy').value,
      p = first.targets[k];
    $('weights').innerHTML = table(
      ['资产', '原权重', '优化权重', '风险贡献'],
      keys.map((s, i) => [
        esc(m.funds[s][0]),
        f(first.targets.original.w[i]),
        f(p.w[i]) +
          '<span class="track"><i style="background:' +
          colors[k] +
          ';width:' +
          p.w[i] * 100 +
          '%"></i></span>',
        f(p.rc[i]),
      ]),
    );
    $('history').innerHTML = table(
      ['训练起始', '调仓日', '持有至', ...keys],
      history.map((h) => [h.from, h.asOf, h.until, ...keys.map((_, i) => f(h.weights[k]?.[i]))]),
    );
  }
  function show(result) {
    data = result;
    const { history, first, paths, days } = data;
    $('researchOutput').hidden = false;
    $('trange').textContent =
      history[0].from + ' 至 ' + history[0].asOf + ' · 白线为约束下的均值方差前沿';
    $('models').innerHTML = table(
      ['方案', '算术年化', '年化波动', '夏普'],
      Object.entries(first.targets).map(([k, p]) =>
        p ? [label(k), f(p.mu), f(p.vol), p.sharpe?.toFixed(2) ?? '—'] : [label(k), '—', '—', '—'],
      ),
    );
    const choices = ['minimum', 'sharpe', 'parity'].filter((k) => first.targets[k]);
    $('strategy').innerHTML = choices
      .map((k) => '<option value="' + k + '">' + names[k] + '</option>')
      .join('');
    if (choices.includes($('goal').value)) $('strategy').value = $('goal').value;
    $('notice').textContent =
      (choices.includes($('goal').value) ? '' : '所选目标不可用，下方展示其他可行方案。 ') +
      (!first.targets.sharpe ? '最大夏普缺少正超额收益或存在零风险解。 ' : '') +
      (!first.targets.parity ? '未找到满足约束的等风险解。' : '');
    $('orange').textContent =
      days[0] +
      ' 至 ' +
      days.at(-1) +
      ' · ' +
      (days.length - 1) +
      ' 个收益日 · ' +
      history.length +
      ' 个持有期';
    $('scores').innerHTML = table(
      ['方案', '累计收益', '最大回撤', '双边换手', '累计费用'],
      Object.entries(paths).map(([k, p]) =>
        p.failed
          ? [label(k), p.failed + ' 无解', '—', '—', '—']
          : [label(k), f(p.nav.at(-1) - 1), f(p.dd), f(p.traded), f(p.cost)],
      ),
    );
    weights();
    plots();
  }
  $('strategy').onchange = weights;
  $('research').ontoggle = plots;
  new ResizeObserver(plots).observe($('frontier'));
  const params = ['train', 'step', 'min', 'max', 'shrink', 'rate', 'bps'];
  clear.preview = preview;
  params.forEach(
    (id) =>
      ($(id).oninput = () => {
        clear();
        preview(available + 1);
      }),
  );
  $('solve').onclick = () => {
    if (params.some((id) => $(id).value === '' || !$(id).checkValidity()))
      return clear('参数超出范围或精度无效。');
    const v = Object.fromEntries(params.map((k) => [k, +$(k).value]));
    if ($('share').disabled || Portfolio.sum(active().rows) !== 10000)
      return clear('请检查请求区间并将当前组合配满。');
    clear('正在计算…');
    const id = token;
    const query = { start: $('start').value, end: $('end').value, benchmark: state().benchmark };
    const options = {
      ...v,
      min: Math.round(v.min * 100),
      max: Math.round(v.max * 100),
      shrink: v.shrink / 100,
      rate: v.rate / 100,
    };
    run({ rows: active().rows, query, options }, (result) => {
      if (id !== token) return;
      if (result.error) return clear(result.error);
      show(result);
    });
  };
  $('apply').onclick = () => {
    if (!data) return;
    const k = $('strategy').value,
      w = data.first.targets[k].w;
    const rows = active().rows.map((r, i) => ({
      ...r,
      w: r.lock ? r.w : Math.floor(w[i] * 10000 + 1e-8),
    }));
    let left = 10000 - Portfolio.sum(rows);
    const order = w
      .map((v, i) => i)
      .filter((i) => !rows[i].lock)
      .sort((i, j) => w[j] * 10000 - rows[j].w - (w[i] * 10000 - rows[i].w));
    for (const i of order)
      if (left && rows[i].w < Math.round(10000 * data.box.hi[i])) {
        rows[i].w++;
        left--;
      }
    if (left) return clear('无法在给定精度下分配权重。');
    apply({ name: names[k] + ' · ' + data.history[0].asOf, rows });
  };
  return clear;
}
