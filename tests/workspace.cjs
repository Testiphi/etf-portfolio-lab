const { test } = require('node:test');
const assert = require('node:assert/strict');
global.Portfolio = require('../src/etf_lab/reports/assets/portfolio.js').Portfolio;
const { Workspace: W } = require('../src/etf_lab/reports/assets/workspace.js');
const m = {
  presets: [
    { name: 'first', weights: { A: 1 } },
    { name: 'second', weights: { B: 1 } },
  ],
  funds: { A: [], B: [] },
  first: '2020-01-01',
  last: '2020-12-31',
  indices: {},
};
const s = W.identify(Portfolio.seed(m)),
  [a, b] = s.list;
const c = { ...a, id: W.uid(), name: 'third' };
test('views rebase onto IDs even after simultaneous addition or deletion', () => {
  const local = { ...s, compare: true, active: 1 };
  const prefs = W.view(local);
  const merged = W.merge([a, b], [a, b], [a, b, c]);
  assert.deepEqual(merged.list, [a, b, c]);
  assert.equal(W.rebase([c, b], prefs).active, 1);
  assert.deepEqual(W.rebase([c, b], prefs).selected, [1]);
  assert.deepEqual(W.merge([a, b], [a, b, c], [b]).list, [b, c]);
});
test('conflicting updates keep both edits; deleting a stale row preserves the newer version', () => {
  const x = { ...a, name: 'X' },
    y = { ...a, rows: [] };
  const r = W.merge([a], [x], [y]);
  assert.equal(r.list.length, 2);
  assert.equal(r.list[0].name, 'X');
  assert.deepEqual(r.list[1].rows, []);
  assert.notEqual(r.list[1].id, x.id);
  assert.deepEqual(W.merge([a, b], [b], [y, b]).list, [y, b]);
  assert.deepEqual(W.merge([a, b], [x, b], [b]).list, [b, x]);
  assert.throws(() =>
    W.merge(
      [],
      Array(17)
        .fill(0)
        .map(() => ({ ...a, id: W.uid() })),
      [],
    ),
  );
});
test('JSON roundtrip recreates IDs and validates every holding before append', () => {
  const file = W.pack(s),
    read = () => W.unpack(JSON.stringify(file), m);
  assert.deepEqual(W.pack({ list: read() }), file);
  assert.notEqual(read()[0].id, a.id);
  file.list[0].rows[0].w = -1;
  assert.throws(read);
  file.list[0].rows[0].w = 10000;
  file.list[0].rows.push(file.list[0].rows[0]);
  assert.throws(read);
  file.list[0].rows.pop();
  file.list[0].rows[0].key = 'unknown';
  assert.throws(read);
  assert.throws(() => W.identify({ list: [a, a] }));
});
