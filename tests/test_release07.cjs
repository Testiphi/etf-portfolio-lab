const {Surface:S}=require('../src/etf_lab/reports/assets/chain.js');
const test=require('node:test'),assert=require('node:assert/strict');
test('only OTM contracts with valid IV enter smiles, no extrapolation',()=>{
 const term={forward:100,options:[{strike:90,side:'P',iv:.2,volume:1},{strike:90,side:'C',iv:.6,volume:2},
 {strike:110,side:'C',iv:.4,volume:0},{strike:120,side:'C',iv:null,volume:1}]};
 const pts=S.smile(term,false);
 assert.equal(pts.length,2);
 assert.equal(S.smile(term,true).length,1);
 assert.equal(S.interpolate(pts,.8),null);
 assert.equal(S.interpolate(pts,1.2),null);
 assert.ok(Math.abs(S.interpolate(pts,1)-.3)<1e-10);
});
