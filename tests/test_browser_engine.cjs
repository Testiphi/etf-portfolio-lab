const test = require('node:test');
const assert = require('node:assert/strict');
const { Engine: E } = require('../src/etf_lab/reports/assets/engine.js');
const { Portfolio: P } = require('../src/etf_lab/reports/assets/portfolio.js');
const m = {
  first: '2020-01-01',
  last: '2020-01-04',
  indices: {},
  funds: { A: [], B: [] },
  presets: [
    { name: 'private', weights: { A: 0.6, B: 0.4 } },
    { name: 'other', weights: { B: 1 } },
  ],
};
test('weights conserve basis points including locked and zero rows', () => {
  for (let i = 1; i < 10000; i += 17) {
    const rows = [{ w: i, lock: true }, { w: 0 }, { w: 39 }, { w: 66 }];
    for (const mode of ['equal', 'scale']) {
      assert.ok(P.distribute(rows, mode));
      assert.equal(P.sum(rows), 10000);
      assert.equal(rows[0].w, i);
    }
  }
  assert.equal(P.distribute([{ lock: true, w: 10000 }], 'equal'), false);
  assert.throws(() => E.normalize({ A: 0 }));
  assert.throws(() => E.normalize({ A: 1, B: -1 }));
});
test('share accepts only known assets, valid dates and bounded weights, omits names', () => {
  const s = P.seed(m),
    hash = P.share(s);
  assert.ok(!decodeURIComponent(hash).includes('private'));
  assert.ok(P.check(P.restore(hash, m), m));
  const raw = JSON.parse(decodeURIComponent(hash));
  for (const props of [
    {
      groups: [
        [
          ['A', 5000],
          ['A', 5000],
        ],
      ],
    },
    { groups: [[['__proto__', 10000]]] },
    { start: '2020-02-31' },
    { benchmark: 'x' },
    { groups: [[['A', 12000]]] },
    { v: 1 },
    { groups: [] },
  ]) {
    assert.throws(() => P.restore(encodeURIComponent(JSON.stringify({ ...raw, ...props })), m));
  }
});
test('joint calendar excludes missing prices, ignores zero weights and rejects empty windows', () => {
  const db = E.prepare(
    JSON.stringify({
      schema: 2,
      dates: [m.first, '2020-01-02', m.last],
      columns: { A: [1, 1, 1], B: [1, null, 2] },
    }),
  );
  const q = { start: m.first, end: m.last, portfolios: [{ A: 1, B: 0 }], rf: 0.02, policy: 'daily' };
  const r = E.compute(db, q);
  assert.equal(r.days.length, 3);
  assert.equal(r.rows[0].sharpe, null);
  assert.equal(E.compute(db, { ...q, benchmark: 'B' }).days.length, 2);
  assert.ok(E.compute(db, { ...q, end: m.first }).error);
});
