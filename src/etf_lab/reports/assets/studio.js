(() => {
  'use strict';
  const $ = (id) => document.getElementById(id),
    m = JSON.parse($('meta').textContent);
  const P = Portfolio,
    colors = ['#53debf', '#80aaff', '#f2ba68', '#b79cff', '#ff887e'];
  const esc = (x) => String(x).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');
  const fmt = (x, percent = true) =>
    x == null ? '—' : (x * (percent ? 100 : 1)).toFixed(2) + (percent ? '%' : '');
  const bp = (x) => +(x / 100).toFixed(2) + '%';
  const key = m.demo ? 'etf-lab:demo:1' : 'etf-lab:workspace:2',
    past = [],
    future = [];
  const periods = {
    1: '1个月',
    3: '3个月',
    6: '6个月',
    12: '1年',
    36: '3年',
    60: '5年',
    ytd: '今年以来',
    all: '全部',
  };
  const report = (msg) => {
    $('alert').textContent = msg;
  };
  const W = Workspace;
  const notify = (msg) => {
    $('syncNote').hidden = false;
    $('syncNote').querySelector('span').textContent = msg;
  };
  const storage = W.store(key, m, notify);
  function fresh(p) {
    return { ...p, id: W.uid(), name: W.name(state.list, p.name) };
  }
  function copyPreset(p, reset) {
    if (reset) {
      const { start, end, period, policy, benchmark } = P.seed(m);
      Object.assign(state, { start, end, period, policy, benchmark });
    }
    state.active = state.list.push(fresh({ ...p, name: p.name + ' 副本' })) - 1;
    state.compare = false;
  }
  let state = P.seed(m),
    shared = false,
    replacing = null,
    beforeSlide = null;
  let worker,
    db,
    ready = false,
    pending = false,
    generation = 0,
    timer,
    sent;
  const timing = (window.labTimings = { samples: [], started: performance.now() });
  if (!m.demo) setupChain({ $, m, fmt, esc });
  const drawRisk = m.demo ? () => {} : setupRisk({ $, m, active: () => active(), esc, fmt });
  const showEvents = m.demo ? () => {} : setupEvents({ $, m, esc, fmt });
  const display = createResults({ $, m, esc, bp, fmt, timing });
  const active = () => state.list[state.active];
  const ids = () => (state.compare ? state.selected : [state.active]);
  const snapshot = () => JSON.stringify(state);
  // Views and rows are always validated before restoring persisted or shared input.
  function load() {
    try {
      state = storage.read();
    } catch {
      report('本地配置不可用，已载入默认示例。');
    }
    W.identify(state);
    const hash = location.hash.slice(1);
    if (m.demo) return;
    if (hash.startsWith('share=')) {
      try {
        state = P.restore(hash.slice(6), m);
        shared = true;
      } catch {
        report('分享链接无效，已保留本地配置。');
      }
    } else if (hash.startsWith('copy=')) {
      const p = P.seed(m).list[m.presets.findIndex((p) => p.key === hash.slice(5))];
      if (p && state.list.length < 16) {
        past.push(snapshot());
        copyPreset(p, true);
        report('已按示例复现全区间与每日再平衡。撤销可回到原配置。');
      } else report('无法复制，请检查示例或删除多余组合。');
      history.replaceState(null, '', location.pathname + location.search);
    }
  }
  function save() {
    $('import').disabled = shared;
    if (shared) {
      $('saved').innerHTML = '分享预览 · <button id="imported">另存到本机</button>';
      $('imported').onclick = () => {
        try {
          const local = storage.read();
          if (!P.check(local, m) || local.list.length + state.list.length > 16) throw Error();
          const offset = local.list.length;
          state.selected = state.selected.map((i) => i + offset);
          state.active += offset;
          for (const item of state.list) {
            local.list.push({ ...item, id: W.uid(), name: W.name(local.list, item.name) });
          }
          state.list = local.list;
          shared = false;
          past.length = future.length = 0;
          history.replaceState(null, '', location.pathname + location.search);
          render();
        } catch {
          report('无法另存，请检查本地存储或剩余组合名额。');
        }
      };
      return;
    }
    storage.write(state, (msg) => {
      $('saved').textContent = msg;
      $('reloadLocal').disabled = msg !== '已保存到本机';
    });
  }
  function remember(old) {
    if (old === snapshot()) return;
    past.push(old);
    if (past.length > 50) past.shift();
    future.length = 0;
  }
  let queued = false;
  function change(fn) {
    const old = snapshot();
    report('');
    fn();
    remember(old);
    // Batch synchronous changes, keeping independent pointer events responsive.
    if (!queued) {
      queued = true;
      queueMicrotask(() => {
        queued = false;
        render();
      });
    }
  }
  function travel(from, to) {
    if (!from.length) return;
    to.push(snapshot());
    state = JSON.parse(from.pop());
    report('');
    render();
  }
  function choose(i) {
    state.active = i;
    if (state.compare && !state.selected.includes(i)) {
      if (state.selected.length === 4) {
        state.selected.pop();
        report('已用新选择替换对比列表中的最后一组。');
      }
      state.selected.push(i);
    }
  }
  function append(p) {
    if (state.list.length >= 16) return report('最多保存 16 个组合，请先删除一项。');
    change(() => {
      state.list.push(fresh(p));
      choose(state.list.length - 1);
    });
  }
  function balance() {
    const rows = active().rows,
      total = P.sum(rows);
    $('balance').innerHTML =
      '<span>已分配 ' +
      bp(total) +
      '</span><b class="' +
      (total === 10000 ? 'ok' : 'warn') +
      '">' +
      (total > 10000 ? '超出 ' : '剩余 ') +
      bp(Math.abs(10000 - total)) +
      '</b>';
    $('bar').innerHTML = rows
      .map(
        (r, i) =>
          '<i style="background:' +
          colors[i % 5] +
          ';width:' +
          (r.w / Math.max(total, 10000)) * 100 +
          '%"></i>',
      )
      .join('');
    rows.forEach((r, i) => {
      for (const input of $('holdings').children[i].querySelectorAll('input')) {
        if (input !== document.activeElement || input.type === 'range') input.value = r.w / 100;
      }
    });
  }
  function inputs() {
    $('holdings').innerHTML = active()
      .rows.map(
        ({ key, w, lock }, i) =>
          '<article><div class="line"><button class="asset" data-op="replace" title="替换标的"><small style="color:' +
          colors[i % 5] +
          '">' +
          key +
          '</small> ' +
          esc(m.funds[key][0]) +
          ' ⇄</button>' +
          '<button class="minor" aria-label="' +
          (lock ? '解锁 ' : '锁定 ') +
          key +
          '" data-op="lock" aria-pressed="' +
          lock +
          '">' +
          (lock ? '解锁' : '锁定') +
          '</button><button class="minor" aria-label="删除 ' +
          key +
          '" data-op="remove">×</button></div>' +
          '<div class="line"><input aria-label="' +
          key +
          ' 滑块" type="range" min="0" max="100" step="0.01" value="' +
          w / 100 +
          '" ' +
          (lock ? 'disabled' : '') +
          '>' +
          '<input aria-label="' +
          key +
          ' 权重百分比" type="number" min="0" max="100" step="0.01" value="' +
          w / 100 +
          '" ' +
          (lock ? 'disabled' : '') +
          '>%</div></article>',
      )
      .join('');
    balance();
  }
  function render() {
    const focused = document.activeElement;
    const { period, index, op } = focused.dataset;
    const row = focused.closest('#holdings article');
    const rowIndex = row ? [...$('holdings').children].indexOf(row) : -1;
    $('studio').classList.toggle('comparing', state.compare);
    $('dateError').textContent = '';
    for (const id of ['start', 'end']) $(id).removeAttribute('aria-invalid');
    $('share').disabled = false;
    $('trial').hidden = state.compare || !active().rows.length;
    $('newGuide').hidden = active().rows.length > 0;
    $('confirmReset').hidden = true;
    $('defaults').setAttribute('aria-expanded', 'false');
    $('single').setAttribute('aria-pressed', String(!state.compare));
    $('compare').setAttribute('aria-pressed', String(state.compare));
    $('searchbox').hidden = $('url').hidden = true;
    $('add').setAttribute('aria-expanded', 'false');
    $('picker').innerHTML = state.list
      .map((p, i) => '<option value="' + i + '">' + (i + 1) + ' · ' + esc(p.name) + '</option>')
      .join('');
    $('picker').value = state.active;
    $('name').value = active().name;
    $('auto').checked = state.auto;
    $('undo').disabled = !past.length;
    $('redo').disabled = !future.length;
    $('delete').disabled = state.list.length === 1;
    $('single').classList.toggle('active', !state.compare);
    $('compare').classList.toggle('active', state.compare);
    $('mobileEditor').textContent = '编辑 · ' + active().name;
    $('title').textContent = state.compare ? '组合对比 · ' + ids().length + ' / 4' : active().name;
    $('choices').hidden = !state.compare;
    $('choices').innerHTML =
      '<small>点击加入或移除</small>' +
      state.list
        .map((p, i) => {
          const j = ids().indexOf(i);
          return (
            '<button data-index="' +
            i +
            '" aria-pressed="' +
            (j >= 0) +
            '" class="' +
            (j >= 0 ? 'picked' : '') +
            '" style="--c:' +
            colors[j] +
            '">' +
            (j >= 0 ? '✓ ' : '＋ ') +
            esc(p.name) +
            '</button>'
          );
        })
        .join('');
    $('periods').innerHTML = Object.entries(periods)
      .map(
        ([k, v]) =>
          '<button data-period="' +
          k +
          '" aria-pressed="' +
          (state.period === k) +
          '" class="' +
          (state.period === k ? 'active' : '') +
          '">' +
          v +
          '</button>',
      )
      .join('');
    for (const id of ['start', 'end', 'policy', 'benchmark']) $(id).value = state[id];
    if (state.period !== 'custom') {
      $('start').value = offset(m.last, state.period);
      $('end').value = m.last;
    }
    inputs();
    // Re-rendered controls must not drop keyboard users back at the document root.
    let target;
    if (period) target = $('periods').querySelector('[data-period="' + period + '"]');
    if (index) target = $('choices').querySelector('[data-index="' + index + '"]');
    if (op && rowIndex >= 0) {
      const nodes = $('holdings').children;
      target =
        nodes[Math.min(rowIndex, nodes.length - 1)]?.querySelector('[data-op="' + op + '"]') || $('add');
    }
    target?.focus({ preventScroll: true });
    $('mobileEditor').setAttribute('aria-expanded', String($('studio').classList.contains('expanded')));
    save();
    schedule();
  }
  function search() {
    const normalize = (x) => x.toLowerCase().replace(/[\s-]/g, '');
    const q = normalize($('search').value);
    const aliases = m.aliases || {};
    const all = Object.entries(m.funds).filter(([k, [n, c]]) =>
      [k, n, c, ...(m.demo ? [] : (aliases[k] || '').split(' '))].some((x) => normalize(x).includes(q)),
    );
    const filtered = all.filter(([, [, c]]) => !$('category').value || $('category').value === c);
    const candidates = filtered.filter(([k]) => !active().rows.some((r) => r.key === k));
    $('scope').textContent =
      '可选范围 ' +
      Object.keys(m.funds).length +
      ' 只 · 匹配 ' +
      filtered.length +
      ' 只 · 已添加 ' +
      (filtered.length - candidates.length) +
      ' 只';
    $('matches').innerHTML =
      candidates
        .map(([k, [n, c]]) => {
          const dates = m.health?.find((row) => row[0] === k);
          const span = dates ? ' · ' + dates[1] + ' 至 ' + dates[2] : '';
          return (
            '<button data-symbol="' +
            k +
            '">' +
            k +
            ' ' +
            esc(n) +
            '<br><small>' +
            esc(c + span) +
            '</small></button>'
          );
        })
        .join('') ||
      (!all.length
        ? '当前数据未收录匹配标的。清空搜索可查看支持列表。'
        : !filtered.length
          ? '当前类别无匹配，请切换至全部类别。'
          : '匹配的标的已添加，请在持仓中调整。');
  }
  function openSearch(index = null) {
    replacing = index;
    $('searchbox').hidden = false;
    $('add').setAttribute('aria-expanded', 'true');
    $('search').value = $('category').value = '';
    search();
    $('search').focus();
  }
  function weight(input, i) {
    const rows = active().rows,
      r = rows[i];
    if (r.lock) return;
    if (beforeSlide === null) beforeSlide = snapshot();
    const raw = Number(input.value);
    const invalid = raw < 0 || raw > 100 || !Number.isFinite(raw);
    r.w = Math.max(0, Math.min(10000, Math.round((raw || 0) * 100)));
    if (state.auto && rows.some((a) => a !== r && !a.lock)) {
      const limit = 10000 - P.sum(rows.filter((a) => a.lock));
      r.w = Math.min(r.w, Math.max(0, limit));
      P.distribute(rows, 'scale', r);
    }
    report(invalid || r.w !== Math.round(raw * 100) ? '已按可用权重调整输入。' : '');
    balance();
    schedule(65);
  }
  function finish() {
    if (beforeSlide === null) return;
    remember(beforeSlide);
    beforeSlide = null;
    save();
    balance();
    $('undo').disabled = !past.length;
    $('redo').disabled = !future.length;
    schedule();
  }
  function wire() {
    $('category').innerHTML =
      '<option value="">全部类别</option>' +
      [...new Set(Object.values(m.funds).map((x) => x[1]))]
        .map((c) => '<option>' + esc(c) + '</option>')
        .join('');
    $('benchmark').innerHTML =
      '<option value="">不使用基准</option>' +
      Object.entries(m.indices)
        .map(([k, v]) => '<option value="' + k + '">' + esc(v) + '</option>')
        .join('');
    $('method').textContent = m.demo
      ? '全部资产和路径为程序生成。按共同工作日对齐，零费用。收益按 365.25 天年化，波动按 252 日折算。模拟年无风险利率为 2%。'
      : 'ETF 前复权收盘价与指数收盘点位按共同交易日对齐，剔除缺失及零权重项。起点 1，收盘再平衡或买入持有，费用为零。收益按自然日 365.25 年化，样本波动按 252 日折算。夏普使用固定年无风险利率 ' +
        (100 * m.rf).toFixed(4) +
        '%（与本次示例报告一致）。超额为累计收益差。短期年化可能极端。';
    $('samples').innerHTML = m.presets
      .map((p, i) => '<button data-preset="' + i + '">' + esc(p.name) + '</button>')
      .join('');
    $('samples').onclick = (e) => {
      const p = P.seed(m).list[e.target.dataset.preset];
      if (!p) return;
      if (state.list.length >= 16) return report('最多保存 16 个组合。');
      change(() => copyPreset(p, !$('keepWindow').checked));
    };
    $('reloadLocal').onclick = () => location.reload();
    window.addEventListener('storage', (e) => {
      if (!shared && e.key === key) notify('其他标签页已更新组合。本页编辑会按组合合并。');
    });
    $('backup').onclick = () =>
      W.download(
        new Blob([JSON.stringify(W.pack(state), null, 2)], { type: 'application/json' }),
        'ETF-Lab.json',
      );
    let incoming = [];
    const fileStatus = (msg) => {
      $('fileStatus').textContent = msg;
      $('confirmFile').hidden = !incoming.length;
    };
    $('import').onclick = () => $('file').click();
    $('file').onchange = async (e) => {
      const file = e.target.files[0];
      e.target.value = '';
      incoming = [];
      fileStatus('');
      if (!file) return;
      try {
        if (file.size > 256 * 1024) throw Error();
        const list = W.unpack(await file.text(), m);
        if (state.list.length + list.length > 16)
          return fileStatus('剩余名额不足。最多保存 16 个组合。');
        incoming = list;
        fileStatus(
          '将追加 ' + list.length + ' 个组合，重名自动编号。' + list.map((p) => p.name).join('、'),
        );
      } catch {
        fileStatus('文件无效，请检查版本、代码及权重。最大 256 KB。');
      }
    };
    $('cancelFile').onclick = () => {
      incoming = [];
      fileStatus('');
    };
    $('appendFile').onclick = () => {
      if (!incoming.length || state.list.length + incoming.length > 16)
        return fileStatus('请检查剩余名额。');
      change(() => {
        state.active = state.list.length;
        state.compare = false;
        for (const p of incoming) state.list.push(fresh(p));
        incoming = [];
        fileStatus('已追加，可撤销。');
      });
    };
    $('undo').onclick = () => travel(past, future);
    $('redo').onclick = () => travel(future, past);
    $('trial').onclick = () => {
      if (state.list.length >= 16) return report('最多保留 16 个组合，请先删除一项。');
      if (P.sum(active().rows) !== 10000) return report('请先将当前权重配满，然后复制对比。');
      change(() => {
        const base = state.active;
        const copy = structuredClone(active());
        copy.name = copy.name.slice(0, 28) + ' 试调';
        state.active = state.list.push(fresh(copy)) - 1;
        state.compare = true;
        state.selected = [base, state.active];
        $('studio').classList.add('expanded');
        selectTool('charts');
      });
      queueMicrotask(() => {
        const input = $('holdings').querySelector('input[type=range]:enabled');
        (input || $('picker')).focus({ preventScroll: true });
      });
    };
    $('defaults').onclick = () => {
      $('confirmReset').hidden = false;
      $('defaults').setAttribute('aria-expanded', 'true');
      $('cancelReset').focus();
    };
    $('cancelReset').onclick = () => {
      $('confirmReset').hidden = true;
      $('defaults').setAttribute('aria-expanded', 'false');
      $('defaults').focus();
    };
    $('acceptReset').onclick = () =>
      change(() => {
        state = P.seed(m);
        resetPreferences();
        selectTool('charts');
        state.list.forEach((p) => (p.id = W.uid()));
      });
    $('mobileEditor').onclick = () =>
      $('mobileEditor').setAttribute('aria-expanded', String($('studio').classList.toggle('expanded')));
    $('picker').onchange = (e) => change(() => choose(+e.target.value));
    $('single').onclick = () => change(() => (state.compare = false));
    $('compare').onclick = () =>
      change(() => {
        state.compare = true;
        choose(state.active);
        if (ids().length === 1 && state.list.length > 1) state.selected.push(state.active ? 0 : 1);
      });
    $('choices').onclick = (e) => {
      if (!e.target.dataset.index) return;
      const i = +e.target.dataset.index,
        j = ids().indexOf(i);
      if (j < 0 && ids().length >= 4) return report('最多对比四组，请先移除一组。');
      if (j >= 0 && ids().length === 1) return report('至少保留一个组合。');
      change(() => {
        if (j < 0) choose(i);
        else {
          state.selected.splice(j, 1);
          if (i === state.active) choose(ids()[0]);
        }
      });
    };
    $('name').onchange = (e) => {
      const old = snapshot();
      e.target.value = active().name = W.name(
        state.list.filter((p) => p !== active()),
        e.target.value,
      );
      remember(old);
      $('picker').selectedOptions[0].textContent = state.active + 1 + ' · ' + active().name;
      $('mobileEditor').textContent = '编辑 · ' + active().name;
      if (!state.compare) $('title').textContent = active().name;
      else
        $('choices').querySelector('[data-index="' + state.active + '"]').textContent =
          '✓ ' + active().name;
      $('undo').disabled = !past.length;
      $('redo').disabled = !future.length;
      save();
      schedule();
    };
    $('create').onclick = () => {
      if (state.list.length === 16) return report('已达到 16 组上限。');
      $('studio').classList.add('expanded');
      const comparing = state.compare;
      append({ name: '新组合 ' + (state.list.length + 1), rows: [] });
      if (!comparing) {
        state.benchmark = $('defaultBenchmark').value;
        state.policy = $('defaultPolicy').value;
      }
      queueMicrotask(() => openSearch());
    };
    $('copy').onclick = () =>
      append({ ...structuredClone(active()), name: active().name.slice(0, 28) + ' 副本' });
    $('delete').onclick = () =>
      change(() => {
        const i = state.active;
        state.list.splice(i, 1);
        state.selected = state.selected.filter((x) => x !== i).map((x) => (x > i ? x - 1 : x));
        if (!state.selected.length) state.selected = [0];
        state.active = state.selected[0];
      });
    $('reset').onclick = () =>
      change(() => {
        active().rows = [];
      });
    $('auto').onchange = (e) =>
      change(() => {
        state.auto = e.target.checked;
        if (state.auto) P.distribute(active().rows, 'scale');
      });
    for (const id of ['equal', 'normalize'])
      $(id).onclick = () =>
        change(() => {
          if (!P.distribute(active().rows, id))
            report('请先添加资产或解锁权重，锁定合计不能超过 100%。');
        });
    $('add').onclick = () => openSearch();
    $('close').onclick = () => {
      $('searchbox').hidden = true;
      $('add').setAttribute('aria-expanded', 'false');
      $('add').focus();
    };
    $('search').oninput = $('category').onchange = search;
    $('search').onkeydown = (e) => {
      if (e.key === 'Escape') $('close').click();
      if (e.key === 'Enter') $('matches').querySelector('button')?.click();
    };
    $('matches').onclick = (e) => {
      const k = e.target.closest('button')?.dataset.symbol;
      if (!k || active().rows.some((r) => r.key === k)) return;
      change(() => {
        const rows = active().rows;
        if (replacing !== null) rows[replacing].key = k;
        else {
          const r = { key: k, w: Math.max(0, 10000 - P.sum(rows)), lock: false };
          rows.push(r);
          if (state.auto && !r.w) {
            const free = rows.filter((a) => !a.lock);
            r.w = Math.round((10000 - P.sum(rows.filter((a) => a.lock))) / free.length);
            r.w = Math.max(0, r.w);
            P.distribute(rows, 'scale', r);
          }
        }
      });
      $('add').focus({ preventScroll: true });
    };
    const h = $('holdings'),
      index = (e) => [...h.children].indexOf(e.target.closest('article'));
    h.onclick = (e) => {
      const op = e.target.closest('button')?.dataset.op;
      if (!op) return;
      const i = index(e),
        rows = active().rows;
      if (op === 'lock') return change(() => (rows[i].lock = !rows[i].lock));
      if (rows[i].lock) return report('请先解锁该标的。');
      if (op === 'replace') return openSearch(i);
      change(() => {
        rows.splice(i, 1);
        if (state.auto) P.distribute(rows, 'scale');
      });
    };
    h.oninput = (e) => weight(e.target, index(e));
    h.onchange = (e) => {
      finish();
      e.target.value = active().rows[index(e)].w / 100;
    };
    h.onfocusout = finish;
    $('periods').onclick = (e) => {
      if (e.target.dataset.period) change(() => (state.period = e.target.dataset.period));
    };
    for (const id of ['policy', 'benchmark'])
      $(id).onchange = (e) => change(() => (state[id] = e.target.value));
    for (const id of ['start', 'end'])
      $(id).oninput = $(id).onchange = () => {
        const a = $('start').value,
          b = $('end').value;
        if (!a || !b || a > b || a.length !== 10 || b.length !== 10) {
          invalidate();
          generation++;
          pending = false;
          clearTimeout(timer);
          $('share').disabled = true;
          $('url').hidden = true;
          $('output').hidden = true;
          $('quick').textContent = '';
          $('coverage').textContent = '';
          $('dateError').textContent = '请填写有效日期，起始日不能晚于截止日。';
          $(id).setAttribute('aria-invalid', 'true');
          return;
        }
        if (!$('share').disabled && state.period === 'custom' && state.start === a && state.end === b)
          return;
        change(() => Object.assign(state, { period: 'custom', start: a, end: b }));
      };
    $('jump').onclick = () => {
      $('studio').classList.remove('expanded');
      $('mobileEditor').setAttribute('aria-expanded', 'false');
      $('results').scrollIntoView();
      $('results').setAttribute('tabindex', '-1');
      $('results').focus({ preventScroll: true });
    };
    $('extend').onclick = () => $('periods').querySelector('[data-period="36"]').click();
    $('backToStudy').onclick = () => {
      const i = state.list.findIndex((p) => p.id === originalStudy);
      if (i < 0) return;
      change(() => {
        state.compare = false;
        choose(i);
        selectTool('research');
      });
      queueMicrotask(() => $('research').scrollIntoView());
    };
    $('edit').onclick = () => {
      $('studio').classList.add('expanded');
      $('mobileEditor').setAttribute('aria-expanded', 'true');
      $('picker').focus();
      $('picker').scrollIntoView({ block: 'center' });
    };
    $('share').hidden = !!m.demo;
    $('share').onclick = async () => {
      if (m.demo) return;
      try {
        const base =
          location.protocol === 'file:'
            ? 'https://testiphi.github.io/etf-portfolio-lab/lab.html'
            : location.origin + location.pathname;
        const link =
          base +
          '#share=' +
          P.share({ ...state, period: 'custom', start: $('start').value, end: $('end').value });
        $('url').value = link;
        $('url').hidden = false;
        $('url').select();
        if (location.protocol === 'file:')
          return report('此链接指向 GitHub Pages，需部署兼容版本后才能访问。');
        try {
          await navigator.clipboard.writeText(link);
          report('链接已复制，按当前请求日期固定区间，不含名称与研究设置。');
        } catch {
          report('请复制下方链接。日期固定，不含名称与研究设置。');
        }
      } catch (e) {
        report(e.message);
      }
    };
  }

  function offset(end, period) {
    if (period === 'all') return m.first;
    if (period === 'ytd') return end.slice(0, 4) + '-01-01';
    const d = new Date(end),
      day = d.getUTCDate();
    d.setUTCDate(1);
    d.setUTCMonth(d.getUTCMonth() - Number(period));
    const last = new Date(Date.UTC(d.getUTCFullYear(), d.getUTCMonth() + 1, 0)).getUTCDate();
    d.setUTCDate(Math.min(last, day));
    return d.toISOString().slice(0, 10);
  }
  function schedule(delay = 0) {
    invalidate();
    researchCallback = null;
    $('quick').textContent = '';
    generation++;
    clearTimeout(timer);
    pending = false;
    $('url').hidden = true;
    if ($('share').disabled) return;
    $('difference').hidden = true;
    $('applied').hidden = true;
    const invalid = ids().find((i) => P.sum(state.list[i].rows) !== 10000);
    if (invalid !== undefined) {
      $('output').hidden = true;
      $('coverage').textContent = '';
      $('message').textContent = state.list[invalid].name + ' · 请添加标的并将权重调整到 100%。';
      return;
    }
    if (!ready) return;
    $('message').textContent = '';
    $('output').style.opacity = '.55';
    $('output').setAttribute('aria-busy', 'true');
    timer = setTimeout(() => {
      pending = true;
      send();
    }, delay);
  }
  function send() {
    if (!pending || sent) return;
    pending = false;
    const { benchmark, policy, period } = state;
    const end = period === 'custom' ? state.end : m.last,
      start = period === 'custom' ? state.start : offset(end, period);
    const portfolios = ids().map((i) => Object.fromEntries(state.list[i].rows.map((r) => [r.key, r.w])));
    const query = {
        portfolios,
        benchmark,
        policy,
        start,
        end,
        rf: m.rf,
        training: active().rows.map((r) => r.key),
      },
      id = generation;
    sent = { at: performance.now(), start, end };
    if (worker) {
      watchdog = setTimeout(fallback, 8000);
      worker.postMessage({ id, query });
    } else {
      try {
        const result = Engine.compute(db, query);
        receive({ id, result, compute: performance.now() - sent.at });
      } catch (e) {
        fail(e.message);
      }
    }
  }
  function receive({ id, result, compute }) {
    clearTimeout(watchdog);
    const task = sent;
    sent = null;
    if (id !== generation) return send();
    const t = performance.now();

    $('output').style.opacity = '1';
    $('output').setAttribute('aria-busy', 'false');
    $('output').hidden = !!result.error;
    $('message').textContent = result.error || '';
    $('coverage').textContent = result.range ? '共同可用 ' + result.range.join(' 至 ') : '';
    if (result.error) {
      jumpAfterApply = false;
      return;
    }
    const days = result.days,
      span = days[0] + ' 至 ' + days.at(-1);
    $('coverage').textContent +=
      ' · 实算 ' + span + ' · ' + days.length + ' 个交易日' + (days.length < 30 ? ' · 短样本' : '');
    $('window').textContent = '图示 ' + span;
    result.rows.forEach((r, j) => {
      r.ref = j >= ids().length;
      r.color = r.ref ? '#9dadc3' : colors[j];
      r.name = r.ref ? m.indices[state.benchmark] : state.list[ids()[j]].name;
      if (!r.ref && ids().filter((i) => state.list[i].name === r.name).length > 1)
        r.name += ' · ' + (ids()[j] + 1);
    });
    invalidate.preview(result.trainingDays);
    display(result, state, ids());
    if (jumpAfterApply) {
      jumpAfterApply = false;
      $('applied').hidden = false;
      $('studio').classList.remove('expanded');
      $('mobileEditor').setAttribute('aria-expanded', 'false');
      $('stats').focus({ preventScroll: true });
      $('stats').scrollIntoView({ block: 'start' });
    }
    if (state.compare && ids().length === 2) {
      const [a, b] = result.rows;
      const equal = a.nav.every((v, i) => Math.abs(v - b.nav[i]) < 1e-12);
      const pp = (value) => (value > 0 ? '+' : '') + (value * 100).toFixed(2) + ' 个百分点';
      $('difference').textContent = equal
        ? '两组走势相同。调整一组权重，即可查看差异。'
        : b.name +
          ' 相对 ' +
          a.name +
          '　累计收益 ' +
          pp(b.total - a.total) +
          '　回撤幅度 ' +
          pp(a.depth - b.depth);
      $('difference').hidden = false;
    }
    drawRisk();
    showEvents(result, active(), ids().indexOf(state.active));
    const render = performance.now() - t;
    timing.samples.push({
      compute,
      render,
      chart: timing.chart,
      transfer: t - task.at - compute,
      days: days.length,
      count: ids().length,
    });
    if (timing.samples.length > 200) timing.samples.shift();
    timing.first ??= performance.now() - timing.started;
    $('output').dataset.generation = id;
    $('quick').textContent =
      '累计 ' +
      fmt(result.rows[ids().indexOf(state.active)].total) +
      '　回撤 ' +
      fmt(result.rows[ids().indexOf(state.active)].depth);
  }
  function fail(msg) {
    clearTimeout(watchdog);
    ready = false;
    sent = null;
    $('output').hidden = true;
    $('message').textContent = msg + ' ';
    const retry = document.createElement('button');
    retry.textContent = '重新加载';
    retry.onclick = () => location.reload();
    $('message').append(retry);
  }
  function init(data) {
    clearTimeout(watchdog);
    if (data.version !== m.version) return fail('行情版本不一致，请刷新。');
    ready = true;
    timing.parse = data.parse;
    timing.mode = worker ? 'Worker' : '主线程';
    schedule();
  }
  function fallback() {
    clearTimeout(watchdog);
    worker?.terminate();
    worker = null;
    sent = null;
    ready = false;
    watchdog = setTimeout(() => fail('读取行情超时。'), 12000);
    const script = document.createElement('script');
    script.src = 'data/market.js';
    script.onerror = () => fail('日线文件加载失败。');
    script.onload = () => {
      try {
        const t = performance.now();
        db = Engine.prepare(self.marketText);
        self.marketText = null;
        init({ version: db.version, parse: performance.now() - t });
      } catch {
        fail('日线文件损坏。');
      }
    };
    document.head.append(script);
  }
  let jumpAfterApply = false,
    originalStudy;
  let researchId = 0,
    researchCallback;
  const invalidate = setupResearch({
    $,
    esc,
    m,
    active,
    state: () => state,
    run(research, done) {
      if (!ready) return done({ error: '日线尚未就绪，请稍后重试。' });
      const id = ++researchId;
      if (worker) {
        researchCallback = done;
        worker.postMessage({ id, research });
      } else {
        setTimeout(() => {
          if (id !== researchId) return;
          try {
            done(walk(db, research.rows, research.query, research.options));
          } catch (e) {
            done({ error: e.message });
          }
        }, 0);
      }
    },
    apply(p) {
      if (state.list.length >= 16) return report('组合已满，请先删除一项。');
      originalStudy = state.list[state.active].id;
      jumpAfterApply = true;
      change(() => {
        const base = state.active;
        state.active = state.list.push(fresh(p)) - 1;
        state.selected = [base, state.active];
        state.compare = true;
        selectTool('charts');
      });
    },
  });
  let watchdog;
  window.addEventListener('pagehide', finish);
  if (!m.demo) {
    const age = Math.floor((Date.now() - Date.parse(m.last)) / 86400000);
    const checkRows = m.health.map(([code, ...values]) => {
      const r = m.checks[code] || {};
      const period = r.first ? r.first + ' 至 ' + r.last : '—';
      return [
        code,
        ...values,
        m.nav_dates[code] || '无记录',
        r.source || '—',
        period,
        r.overlap ?? '—',
        r.status || '无记录',
      ];
    });
    const count = checkRows.filter(
      (r) => r.at(-1) === '重叠区间一致（阈值内）' && r[2] === m.last && r[7].endsWith(m.last),
    ).length;
    $('freshness').textContent =
      '行情截至 ' +
      m.last +
      '　·　' +
      count +
      '/' +
      m.health.length +
      ' 只通过近期核验' +
      (age > 7 ? '　·　超过七天未更新' : '');
    const navDays = Object.values(m.nav_dates).sort();
    const navDate =
      navDays.length && navDays[0] !== navDays.at(-1)
        ? navDays[0].slice(0, 4) === navDays.at(-1).slice(0, 4)
          ? navDays[0].slice(5) + ' 至 ' + navDays.at(-1).slice(5)
          : navDays[0] + ' 至 ' + navDays.at(-1)
        : m.auxiliary.fund_nav;
    const dates = [
      ['ETF 行情', m.last],
      ['基金净值末日', navDate],
      ['国债曲线', m.auxiliary.bond_yield],
      ['汇率', m.auxiliary.fx_rate],
      ['持仓披露', m.factors.holdings_date],
      ['因子归因', m.factors.date],
      ['期货期权', m.chain.date],
    ];
    const delayed = m.health
      .filter(([key]) => !m.nav_dates[key] || m.nav_dates[key] < m.last)
      .map(([key]) => key);
    $('lagNote').textContent = delayed.length
      ? '净值披露滞后　' +
        delayed.map((code) => code + '（' + (m.nav_dates[code] || '无记录') + '）').join('、') +
        '。回测按场内价格计算，折溢价仅比较同日数据。'
      : '价格与最新净值日期一致。';
    const stale = Object.entries(m.index_dates).filter(([, day]) => day < m.last);
    $('indexLag').textContent = stale
      .map(
        ([code, day]) =>
          (code === 'hkHSTECH' ? '恒生科技指数（非工作台基准）' : code) + ' 最近数据 ' + day,
      )
      .join(' · ');
    $('dataDates').innerHTML = dates
      .map(([label, day]) => '<div><small>' + label + '</small><b>' + esc(day) + '</b></div>')
      .join('');
    $('revisions').textContent = m.revisions
      .map(
        (r) =>
          r.symbol +
          ' · ' +
          r.dates.join('、') +
          ' 除息，每份 ' +
          r.cash +
          ' 元。核对 ' +
          r.checked_days +
          ' 个历史交易日，其中 ' +
          r.raw_differences +
          ' 日存在跨源原价差异，保留原始收盘价。',
      )
      .join(' ');
    $('healthTable').innerHTML =
      '<table><thead><tr><th>ETF</th><th>首日</th><th>末日</th><th>有效日</th><th>缺口</th><th>净值截至</th><th>本次来源</th><th>核验区间</th><th>重叠日</th><th>状态</th></tr></thead><tbody>' +
      checkRows
        .map((row) => '<tr>' + row.map((v) => '<td>' + esc(v) + '</td>').join('') + '</tr>')
        .join('') +
      '</tbody></table>';
  }
  const buttons = [...$('tools').querySelectorAll('[data-tool]')];
  if (!m.demo) $('eventCount').textContent = m.events.length;
  function selectTool(id, push = true) {
    if (push && history.state?.tool !== id) history.pushState({ tool: id }, '');
    if (!shared)
      try {
        sessionStorage.setItem(key + ':tool', id);
      } catch {}
    for (const button of buttons) {
      const pane = $(button.dataset.tool),
        visible = pane.id === id;
      button.setAttribute('aria-pressed', String(visible));
      button.setAttribute('aria-controls', pane.id);
      pane.hidden = !visible;
      if (pane.tagName === 'DETAILS') {
        pane.open = visible;
        const heading = pane.querySelector('summary');
        heading.tabIndex = -1;
        heading.onclick = (e) => e.preventDefault();
      }
    }
  }
  for (const button of buttons) button.onclick = () => selectTool(button.dataset.tool);
  const copiedPreset = location.hash.startsWith('#copy=');
  const firstVisit = (() => {
    try {
      return (
        !m.demo &&
        !location.hash &&
        !location.search &&
        !localStorage.getItem(key) &&
        !localStorage.getItem(key + ':intro')
      );
    } catch {
      return false;
    }
  })();
  load();
  wire();
  if (firstVisit) {
    $('welcome').hidden = false;
    const dismiss = () => {
      $('welcome').hidden = true;
      try {
        localStorage.setItem(key + ':intro', '1');
      } catch {}
    };
    $('endWelcome').onclick = () => {
      dismiss();
      $('single').focus();
    };
    $('tryExample').onclick = () => {
      dismiss();
      $('trial').click();
      queueMicrotask(() => document.activeElement?.scrollIntoView({ block: 'nearest' }));
    };
    $('startEmpty').onclick = () => {
      dismiss();
      $('create').click();
    };
    $('studio').addEventListener('click', (e) => {
      if (!$('welcome').hidden && !$('welcome').contains(e.target)) dismiss();
    });
    $('studio').addEventListener('input', dismiss, { once: true });
  }
  // A skip link should work without replacing a share fragment or reloading the editor.
  document.querySelector('.skip')?.addEventListener('click', (e) => {
    e.preventDefault();
    $('main').focus();
  });
  const resetPreferences = setupPreferences({ $, key, m, shared: () => shared });
  const validTool = (id) => (buttons.some((b) => b.dataset.tool === id) ? id : 'charts');
  let previous;
  try {
    previous = sessionStorage.getItem(key + ':tool');
  } catch {}
  const initialView = validTool(
    history.state?.tool ||
      new URLSearchParams(location.search).get('view') ||
      (shared || copiedPreset ? 'charts' : previous),
  );
  history.replaceState({ tool: initialView }, '');
  selectTool(initialView, false);
  window.addEventListener('popstate', (event) => selectTool(validTool(event.state?.tool), false));
  render();
  // A same-document share link should not silently leave the previous editor visible.
  window.addEventListener('hashchange', () => location.reload());
  try {
    if (m.demo) {
      const t = performance.now();
      db = Engine.prepare($('demoPrices').textContent);
      init({ version: db.version, parse: performance.now() - t });
    } else if (location.protocol === 'file:') fallback();
    else {
      worker = new Worker('assets/runner.js');
      watchdog = setTimeout(fallback, 12000);
      worker.onmessage = ({ data }) => {
        if (data.research) {
          if (data.id === researchId) researchCallback?.(data.research);
        } else if (data.ready) init(data);
        else receive(data);
      };
      worker.onerror = (e) => {
        e.preventDefault();
        fallback();
      };
    }
  } catch {
    fallback();
  }
})();
