// A tab owns its working copy. Commit only changed IDs under an origin-wide lock.
(function (root) {
  const uid = () =>
    Array.from(crypto.getRandomValues(new Uint32Array(4)), (n) => n.toString(16).padStart(8, '0')).join(
      '',
    );
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  function identify(s) {
    const ids = new Set();
    s.list.forEach((p, i) => {
      p.id ??= 'legacy-' + i;
      if (typeof p.id !== 'string' || !/^(legacy-\d+|[a-f0-9]{32})$/.test(p.id) || ids.has(p.id))
        throw Error('组合标识无效');
      ids.add(p.id);
    });
    return s;
  }
  function name(list, raw) {
    const base = raw.trim().slice(0, 32) || '未命名组合';
    let n = base;
    for (let i = 2; list.some((p) => p.name === n); i++) {
      const suffix = ' (' + i + ')';
      n = base.slice(0, 32 - suffix.length) + suffix;
    }
    return n;
  }
  function view(s) {
    const { auto, compare, start, end, period, policy, benchmark } = s;
    return {
      auto,
      compare,
      start,
      end,
      period,
      policy,
      benchmark,
      focus: s.list[s.active].id,
      selection: s.selected.map((i) => s.list[i].id),
    };
  }
  function rebase(list, prefs) {
    const { focus, selection, ...fields } = prefs;
    const index = (id) => list.findIndex((p) => p.id === id);
    const active = Math.max(0, index(focus)),
      selected = selection.map(index).filter((i) => i >= 0);
    if (!selected.length || (fields.compare && !selected.includes(active)))
      selected.splice(0, selected.length, active);
    return { ...fields, v: 2, list, active, selected };
  }
  function merge(base, local, remote) {
    const before = new Map(base.map((p) => [p.id, p]));
    const edits = new Map(local.map((p) => [p.id, p]));
    const list = [],
      conflicts = [];
    for (const current of remote) {
      const old = before.get(current.id),
        next = edits.get(current.id);
      edits.delete(current.id);
      if (same(next, old) || same(current, next)) list.push(current);
      else if (same(current, old)) {
        if (next) list.push(next);
      } else {
        conflicts.push(current.name);
        if (next)
          list.push(next, {
            ...current,
            id: uid(),
            name: name([...remote, ...list], current.name.slice(0, 25) + ' 冲突副本'),
          });
        else list.push(current); // deletion must not discard another tab's edit
      }
    }
    for (const next of edits.values()) {
      const old = before.get(next.id);
      if (same(next, old)) continue; // deleted elsewhere
      if (old) conflicts.push(next.name);
      list.push(next);
    }
    if (!list.length || list.length > 16) throw Error('合并后组合数量超限，请先导出本页备份。');
    return { list, conflicts };
  }
  function store(key, m, notify) {
    const prefs = key + ':preferences';
    let base = [],
      bad = null,
      latest = 0;
    function decode(raw) {
      const s = identify(JSON.parse(raw));
      if (!Portfolio.check(s, m)) throw Error('组合文件无效');
      return s;
    }
    function read() {
      const raw = localStorage.getItem(key);
      let s;
      try {
        s = raw ? decode(raw) : identify(Portfolio.seed(m));
      } catch (e) {
        bad = raw;
        localStorage.setItem(key + ':unreadable', raw);
        throw e;
      }
      base = structuredClone(s.list);
      try {
        const v = JSON.parse(localStorage.getItem(prefs));
        if (v) {
          const t = rebase(s.list, v);
          if (Portfolio.check(t, m)) s = t;
        }
      } catch {}
      return s;
    }
    function write(state, status) {
      const s = structuredClone(identify(state)),
        v = view(s),
        ticket = ++latest;
      const done = (msg) => {
        if (ticket === latest) status(msg);
      };
      function commit() {
        try {
          const raw = localStorage.getItem(key);
          const current = raw && raw !== bad ? decode(raw) : null;
          const changed = !same(s.list, base);
          if (changed || !current || !current.revision) {
            const { list, conflicts } = current
              ? merge(base, s.list, current.list)
              : { list: s.list, conflicts: [] };
            const merged = rebase(list, v);
            if (!Portfolio.check(merged, m)) throw Error('合并校验失败，请导出备份。');
            localStorage.setItem(
              key,
              JSON.stringify({ ...merged, revision: (current?.revision || 0) + 1 }),
            );
            base = s.list;
            bad = null;
            if (conflicts.length) notify('其他标签页也修改了组合，已保留冲突内容。刷新查看。');
            else if (!same(list, s.list)) notify('其他标签页的修改已保留，刷新查看。');
          }
          localStorage.setItem(prefs, JSON.stringify(v));
          done('已保存到本机');
        } catch (e) {
          notify(e.message.includes('导出') ? e.message : '保存失败，请先导出本页备份。');
          done('仅本页有效 · 本地保存失败');
        }
      }
      if (navigator.locks) {
        status('保存中…');
        navigator.locks.request(key, commit).catch(() => done('仅本页有效 · 本地保存失败'));
      } else commit();
    }
    return { read, write };
  }
  function pack(s) {
    return {
      format: 'ETF-Lab/1',
      list: s.list.map((p) => ({
        name: p.name,
        rows: p.rows.map(({ key, w, lock }) => ({ key, w, lock })),
      })),
    };
  }
  function unpack(raw, m) {
    const file = JSON.parse(raw);
    if (
      file?.format !== 'ETF-Lab/1' ||
      !Portfolio.check({ ...Portfolio.seed(m), selected: [0], list: file.list }, m)
    )
      throw Error('请检查文件版本、资产代码和权重。');
    return pack(file).list.map((p) => ({ ...p, id: uid() }));
  }
  function download(blob, filename) {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 30000);
  }
  root.Workspace = { uid, identify, name, view, rebase, merge, store, pack, unpack, download };
})(typeof self === 'undefined' ? module.exports : self);
