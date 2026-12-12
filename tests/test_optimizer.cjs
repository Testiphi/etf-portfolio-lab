const test = require('node:test'),
  assert = require('node:assert/strict');
const { Engine: E } = require('../src/etf_lab/reports/assets/engine.js');
const { Optimizer: O } = require('../src/etf_lab/reports/assets/optimizer.js');
const box = O.bounds([{}, {}], 0, 10000);
const model = {
  mean: [0.1, 0.2],
  cov: [
    [0.01, 0],
    [0, 0.04],
  ],
};
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-8, a + ' vs ' + b);
test('analytic minimum, tangency, ERC and efficient branch', () => {
  const { minimum, sharpe, curve } = O.frontier(model, box, 0);
  close(minimum.w[0], 0.8);
  close(sharpe.w[0], 2 / 3);
  close(O.parity(model, box, 0).rc[0], 0.5);
  for (let i = 1; i < curve.length; i++) {
    assert.ok(curve[i].vol >= curve[i - 1].vol - 1e-10);
    assert.ok(curve[i].mu >= curve[i - 1].mu - 1e-10);
  }
  close(curve.at(-1).mu, 0.2);
});
test('locks, impossible bounds, undefined optima and identical assets', () => {
  assert.throws(() => O.bounds([{}, {}], 0, 4900));
  const constrained = O.bounds([{ lock: true, w: 3500 }, {}], 0, 9000);
  close(O.qp(model, constrained)[0], 0.35);
  assert.equal(O.parity(model, constrained, 0), null);
  assert.equal(O.frontier(model, box, 0.21).sharpe, null);
  const zero = {
    ...model,
    cov: [
      [0, 0],
      [0, 0],
    ],
  };
  assert.equal(O.parity(zero, box, 0), null);
  assert.equal(O.frontier(zero, box, 0).sharpe, null);
  close(
    O.frontier(
      {
        mean: [0.2, 0.2],
        cov: [
          [1, 1],
          [1, 1],
        ],
      },
      box,
      0,
    ).minimum.vol,
    1,
  );
  close(O.qp({ mean: [1], cov: [[1]] }, O.bounds([{}], 0, 10000))[0], 1);
});
test('window excludes observations beyond end, diagonal shrink preserves variances', () => {
  const a = [Float64Array.from([1, 2, 3, 100]), Float64Array.from([2, 4, 6, 100])];
  const original = E.estimate(a, 0, 3, 0),
    diag = E.estimate(a, 0, 3, 1);
  close(original.mean[0], 504);
  close(original.cov[0][1], 504);
  close(diag.cov[0][0], 252);
  close(diag.cov[0][1], 0);
});
