importScripts('engine.js', '../data/market.js');
const before = performance.now();
const db = Engine.prepare(self.marketText);
self.marketText = null;
postMessage({ ready: true, version: db.version, parse: performance.now() - before });
onmessage = ({ data: { id, query } }) => {
  const t = performance.now();
  try {
    const result = Engine.compute(db, query);
    const buffers = (result.rows || []).flatMap((r) => [r.nav.buffer, r.dd.buffer]);
    postMessage({ id, result, compute: performance.now() - t }, buffers);
  } catch (e) {
    postMessage({ id, result: { error: e.message } });
  }
};
