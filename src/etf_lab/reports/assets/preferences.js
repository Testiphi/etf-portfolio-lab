// Only display choices persist across sessions. Research inputs stay in this tab.
function setupPreferences({ $, key, m, shared }) {
  const defaults = key + ':defaults',
    filters = key + ':filters';
  const optionIds = ['defaultBenchmark', 'defaultPolicy', 'defaultScale', 'defaultTable'];
  const localIds = [
    'train',
    'min',
    'max',
    'rate',
    'shrink',
    'step',
    'bps',
    'goal',
    ...(m.demo
      ? []
      : [
          'expiry',
          'side',
          'liquid',
          'strike',
          'tone',
          'horizon',
          'kind',
          'eventSort',
          'matched',
          'covered',
          'eventSearch',
        ]),
  ];
  for (const id of ['benchmark', 'policy', 'scale'])
    $('default' + id[0].toUpperCase() + id.slice(1)).innerHTML = $(id).innerHTML;
  $('defaultBenchmark').value = Object.keys(m.indices)[0] || '';
  const value = (el) => (el.type === 'checkbox' ? el.checked : el.value);
  const collect = (ids) => Object.fromEntries(ids.map((id) => [id, value($(id))]));
  const initial = collect([...optionIds, ...localIds]);
  function restore(ids, data) {
    for (const id of ids) {
      const el = $(id),
        v = data?.[id];
      if (el.type === 'checkbox') {
        if (typeof v === 'boolean') el.checked = v;
      } else if (typeof v === 'string' && v.length < 128) {
        if (el.options && !Array.from(el.options).some((o) => o.value === v)) continue;
        el.value = v;
        if (el.type === 'number' && (!el.value || !el.checkValidity())) el.value = initial[id];
      }
    }
  }
  function apply() {
    $('scale').value = $('defaultScale').value;
    $('scale').dispatchEvent(new Event('change'));
    const full = $('defaultTable').value === 'table';
    $('stats').classList.toggle('full-table', full);
    $('tableMode').textContent = full ? '指标卡片' : '完整表格';
  }
  try {
    restore(optionIds, JSON.parse(localStorage.getItem(defaults)));
  } catch {}
  if (!shared())
    try {
      restore(localIds, JSON.parse(sessionStorage.getItem(filters)));
    } catch {}
  apply();
  for (const id of optionIds)
    $(id).onchange = () => {
      apply();
      try {
        localStorage.setItem(defaults, JSON.stringify(collect(optionIds)));
        $('preferenceStatus').textContent = '偏好已保存到本机。';
      } catch {
        $('preferenceStatus').textContent = '本地存储不可用，偏好仅本页有效。';
      }
    };
  for (const id of localIds)
    $(id).addEventListener('input', () => {
      if (shared()) return;
      try {
        sessionStorage.setItem(filters, JSON.stringify(collect(localIds)));
      } catch {}
    });
  return () => {
    restore([...optionIds, ...localIds], initial);
    apply();
    try {
      localStorage.removeItem(defaults);
      sessionStorage.removeItem(filters);
    } catch {}
  };
}
