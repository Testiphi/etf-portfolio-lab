const test = require('node:test'),
  assert = require('node:assert/strict');
const { Events: E } = require('../src/etf_lab/reports/assets/events.js');
test('semantic topic, negation and positive-weight matches', () => {
  const e = { topic: '利率', title: '美联储政策', platform: '测试' };
  assert.ok(E.score(e, '债市') > 0);
  assert.equal(E.score(e, '芯片'), 0);
  assert.equal(E.classify('金价未上涨').tone, '偏负');
  assert.equal(
    E.related(
      e,
      [
        { key: 'a', w: 10 },
        { key: 'b', w: 0 },
      ],
      { a: ['国债'], b: ['国债'] },
    ).length,
    1,
  );
});
test('event starts after observation and rejects truncated horizon', () => {
  const data = {
    days: ['01', '03', '04'],
    rows: [{ nav: [1, 3, 6] }, { ref: true, nav: [1, 1, 1] }],
  };
  assert.equal(E.event(data, '02', 0, 1).excess, 1);
  assert.equal(E.event(data, '01', 0, 2), null);
  assert.equal(E.event(data, '00', 0, 1), null);
});
