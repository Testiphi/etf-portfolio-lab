// Offline concept vectors and lexicon polarity. Titles never become portfolio signals.
(function (root) {
  const themes = {
    贵金属: ['黄金', '金价', '金银', '白银', '贵金属', '避险金属'],
    利率: ['降息', '加息', '债市', '债券', '利率', '央行', '联储', '国债', '货币政策'],
    海外: ['美股', '汇率', '人民币', '美元', '港股', '标普', '纳指', '跨境', '海外'],
    科技: ['科创', '芯片', '算力', '科技', '半导体', '人工智能'],
    A股: ['沪深', 'A股', '沪指', '创业板', '上证', '宽基', '分红', '红利', '入市'],
  };
  const tags = (text) =>
    Object.keys(themes).filter((k) =>
      themes[k].some((w) => text.toLowerCase().includes(w.toLowerCase())),
    );
  function classify(title) {
    const cues =
      title.match(
        /(?:未|不|没有)?(?:上涨|涨幅|大涨|走强|突破|反弹|回升|下跌|跌幅|大跌|走弱|下滑|重挫|暴跌)/g,
      ) || [];
    const score = cues.reduce(
      (s, w) => s + (/^(未|不|没有)/.test(w) ? -1 : 1) * (/跌|弱|下滑|重挫/.test(w) ? -1 : 1),
      0,
    );
    return { tone: score > 0 ? '偏正' : score < 0 ? '偏负' : '中性', cues };
  }
  function related(e, rows, funds) {
    if (e.symbols?.length) return rows.filter((r) => r.w > 0 && e.symbols.includes(r.key));
    const topics = new Set([...tags(e.title), e.topic]);
    return rows.filter(
      (r) =>
        r.w > 0 && (e.title.includes(r.key) || tags(funds[r.key].join(' ')).some((t) => topics.has(t))),
    );
  }
  function score(e, q) {
    if (!q) return 1;
    const text = [e.title, e.topic, e.platform, ...(e.symbols || [])].join(' ').toLowerCase();
    const a = tags(q),
      b = tags(text);
    return (
      (text.includes(q.toLowerCase()) ? 2 : 0) +
      (a.length && b.length ? a.filter((t) => b.includes(t)).length / Math.sqrt(a.length * b.length) : 0)
    );
  }
  function event(result, day, index, n) {
    const i = result.days.findIndex((d) => d > day);
    if (day < result.days[0] || i < 0 || i + n >= result.days.length) return null;
    const change = (r) => r.nav[i + n] / r.nav[i] - 1;
    const value = change(result.rows[index]),
      ref = result.rows.find((r) => r.ref);
    return {
      start: result.days[i],
      end: result.days[i + n],
      value,
      excess: ref ? value - change(ref) : null,
    };
  }
  root.Events = { score, related, event, classify };
})(typeof self === 'undefined' ? module.exports : self);

function setupEvents({ $, m, esc, fmt }) {
  let data,
    limit = 6;
  function render() {
    if (!data || !$('events').open) return;
    const { result, active, index } = data;
    const q = $('eventSearch').value.trim(),
      n = +$('horizon').value;
    const records = m.events
      .map((e) => ({
        ...e,
        ...Events.classify(e.title),
        category:
          e.kind === '热榜'
            ? '热榜'
            : e.platform.includes('基金')
              ? '基金公告'
              : e.platform === '美联储'
                ? '宏观公告'
                : '市场公告',
        match: Events.related(e, active.rows, m.funds),
        score: Events.score(e, q),
        impact: Events.event(result, e.date, index, n),
      }))
      .filter(
        (e) =>
          e.score &&
          (!$('matched').checked || e.match.length) &&
          (!$('tone').value || e.tone === $('tone').value) &&
          (!$('kind').value || e.kind === $('kind').value || e.category === $('kind').value) &&
          (!$('covered').checked || e.impact),
      )
      .sort(
        (a, b) =>
          b.score - a.score ||
          ($('eventSort').value === 'related'
            ? Number(!!b.match.length) - Number(!!a.match.length)
            : 0) ||
          b.date.localeCompare(a.date),
      );
    $('eventSummary').textContent =
      records.length +
      ' 条 · ' +
      records.filter((e) => e.impact).length +
      ' 条有完整窗口 · ' +
      active.name;
    $('stories').innerHTML =
      records
        .slice(0, limit)
        .map((e) => {
          const p = e.impact;
          const date = e.date + ' ' + e.category + (e.seen ? ' ' + e.seen + ' 首见' : '');
          const related = e.match.length
            ? (e.symbols?.length ? '跟踪标的 ' : '主题相关 ') +
              e.match.map((r) => r.key).join('、') +
              ' · ' +
              fmt(Portfolio.sum(e.match) / 10000)
            : '未匹配当前持仓';
          const move = p
            ? '<div class="impact"><small>' +
              n +
              ' 日收益</small><b class="' +
              (p.value >= 0 ? 'ok' : 'warn-text') +
              '">' +
              fmt(p.value) +
              '</b><small>超额 ' +
              fmt(p.excess) +
              '</small></div>'
            : '<small>区间未覆盖</small>';
          return (
            '<article><div><small>' +
            esc(date + ' · ' + e.platform + ' · ' + e.topic + ' · ' + e.tone) +
            '</small><a target="_blank" rel="noopener noreferrer" href="' +
            esc(e.url) +
            '">' +
            esc(e.title) +
            '&nbsp;↗</a><p>' +
            esc(related) +
            '</p>' +
            (p ? '<small>' + esc(p.start + ' 至 ' + p.end) + '</small>' : '') +
            '</div>' +
            move +
            '</article>'
          );
        })
        .join('') || '<p>没有匹配事件，请修改关键词或筛选条件。</p>';
    $('showMore').hidden = records.length <= limit;
  }
  for (const id of ['eventSearch', 'tone', 'matched', 'horizon', 'kind', 'covered', 'eventSort'])
    $(id).oninput = () => {
      limit = 6;
      render();
    };
  $('showMore').onclick = () => {
    limit += 6;
    render();
  };
  $('events').ontoggle = render;
  return (result, active, index) => {
    data = { result, active, index };
    render();
  };
}
