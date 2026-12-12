// Persistent canvas surfaces. Pointer interaction moves a DOM overlay only.
const Charts = (() => {
  let model, visible, xAt;
  const el = (id) => document.getElementById(id);
  function surface(id) {
    const node = el(id),
      w = node.clientWidth,
      h = node.clientHeight,
      scale = Math.min(devicePixelRatio, 2);
    if (node.width !== Math.round(w * scale) || node.height !== Math.round(h * scale)) {
      node.width = Math.round(w * scale);
      node.height = Math.round(h * scale);
    }
    const c = node.getContext('2d');
    c.setTransform(scale, 0, 0, scale, 0, 0);
    c.clearRect(0, 0, w, h);
    c.font = '11px Segoe UI, sans-serif';
    return { c, w, h };
  }
  function axis(c, w, values, y, h, percent) {
    let low = 0,
      high = 0;
    for (const arr of values)
      for (const v of arr) {
        low = Math.min(low, v);
        high = Math.max(high, v);
      }
    if (low === high) low = high - 0.01;
    const scale = (v) => y + (h * (high - v)) / (high - low);
    c.textAlign = 'right';
    const n = h > 120 ? 4 : 2;
    for (let i = 0; i <= n; i++) {
      const t = low + ((high - low) * i) / n,
        py = scale(t);
      c.fillStyle = '#a1b4cc';
      c.fillText(percent ? (100 * t).toFixed(1) + '%' : t.toFixed(2), 49, py + 4);
      c.fillStyle = '#273548';
      c.fillRect(56, py, w - 64, 1);
    }
    return scale;
  }
  function redraw() {
    if (!model || el('output').hidden || el('charts').hidden) return;
    hideTip();
    const { days, rows } = model,
      { c, w, h } = surface('curve');
    const shown = rows.filter((_, i) => visible[i]);
    xAt = (i) => 56 + (i * (w - 66)) / (days.length - 1);
    for (const key of ['nav', 'dd']) {
      const y = axis(
        c,
        w,
        shown.map((r) => r[key]),
        key === 'nav' ? 12 : 220,
        key === 'nav' ? 178 : 68,
        key === 'dd',
      );
      for (const r of shown) {
        c.beginPath();
        c.strokeStyle = r.color;
        c.lineWidth = r.ref ? 1.2 : 1.8;
        c.setLineDash(r.ref ? [5, 4] : []);
        r[key].forEach((v, i) => c.lineTo(xAt(i), y(v)));
        c.stroke();
        if (shown.length === 1) {
          c.lineTo(w - 10, y(0));
          c.lineTo(56, y(0));
          c.fillStyle = r.color + '18';
          c.fill();
        }
      }
    }
    c.fillStyle = '#a1b4cc';
    const n = Math.min(days.length - 1, w < 480 ? 2 : 4);
    for (let i = 0; i <= n; i++) {
      const j = Math.round(((days.length - 1) * i) / n);
      c.textAlign = i === 0 ? 'left' : i === n ? 'right' : 'center';
      c.fillText(days[j], xAt(j), 312);
    }
    drawRisk(shown);
  }
  function drawRisk(shown) {
    const { c, w } = surface('scatter');
    const pts = shown.filter((r) => r.vol !== null && r.annual !== null);
    if (!pts.length) {
      c.fillStyle = '#a1b4cc';
      c.fillText('样本不足', 10, 60);
      return;
    }
    const y = axis(
      c,
      w,
      pts.map((r) => [r.annual]),
      33,
      128,
      true,
    );
    const max = Math.max(0.01, ...pts.map((r) => r.vol)) * 1.1;
    c.fillStyle = '#a1b4cc';
    c.textAlign = 'left';
    c.fillText('年化收益', 4, 15);
    c.textAlign = 'center';
    c.fillText('年化波动率', w / 2, 205);
    for (let i = 0; i <= 3; i++)
      c.fillText((((max * i) / 3) * 100).toFixed(1) + '%', 56 + (i * (w - 88)) / 3, 184);
    for (const r of pts) {
      c.fillStyle = r.color;
      c.beginPath();
      c.arc(56 + (r.vol / max) * (w - 88), y(r.annual), 5, 0, 2 * Math.PI);
      c.fill();
    }
  }
  function hideTip() {
    el('tip').hidden = el('cursor').hidden = true;
  }
  el('curve').onpointerleave = hideTip;
  el('curve').onpointermove = (e) => {
    if (!model) return;
    const i = Math.max(
      0,
      Math.min(
        model.days.length - 1,
        Math.round(((e.offsetX - 56) / (e.target.clientWidth - 66)) * (model.days.length - 1)),
      ),
    );
    const tip = el('tip'),
      x = xAt(i);
    tip.textContent = model.days[i] + ' · 净值 / 回撤';
    model.rows.forEach((r, j) => {
      if (!visible[j]) return;
      const div = document.createElement('div');
      div.style.color = r.color;
      div.textContent = r.name + '  ' + r.nav[i].toFixed(3) + ' / ' + (100 * r.dd[i]).toFixed(2) + '%';
      tip.append(div);
    });
    el('cursor').style.left = x + 'px';
    tip.style.left = x > e.target.clientWidth / 2 ? '0' : 'auto';
    tip.style.right = x > e.target.clientWidth / 2 ? 'auto' : '0';
    tip.hidden = el('cursor').hidden = false;
  };
  new ResizeObserver(redraw).observe(el('graph'));
  return {
    draw(data, mask) {
      model = data;
      visible = mask;
      redraw();
    },
  };
})();
