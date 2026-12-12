const test = require('node:test'),
  assert = require('node:assert/strict');
const { RiskLab: R } = require('../src/etf_lab/reports/assets/exposure.js');
test('look-through uses disclosed shares without renormalization', () => {
  const stocks = R.exposures(
    [
      { key: 'a', w: 2000 },
      { key: 'b', w: 3000 },
    ],
    { holdings: { a: { x: ['X', 0.2] }, b: { x: ['X', 0.3] } } },
  );
  assert.equal(stocks.length, 1);
  assert.ok(Math.abs(stocks[0].weight - 0.13) < 1e-10);
});
test('FX cross term and weighted price shock', () => {
  const r = R.stress(
    [
      { key: '513100', w: 5000 },
      { key: 'a', w: 5000 },
    ],
    { a: 'bond' },
    { us: -0.1, fx: 0.1, bond: 0 },
  );
  assert.ok(Math.abs(r.total + 0.005) < 1e-10);
});
