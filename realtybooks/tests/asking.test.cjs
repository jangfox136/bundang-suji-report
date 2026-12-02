const assert=require('node:assert/strict');
const {build,monday,dateOf}=require('../asking.js');
const row=(checkedAt,price,extra={})=>({checkedAt,price,complexId:'a',provider:'test',sourceUrl:'https://example.com/a',area:59.98,dong:'구미동',floorNumber:6,topFloor:15,...extra});
const prev='2026-11-29T12:00:00+09:00',curr='2026-12-02T12:00:00+09:00';
const model=(rows,opts={})=>build({observations:rows},{now:'2026-12-02T16:00:00+09:00',weeks:4,...opts});
const cell=(m,b)=>m.rows.find(r=>r.band===b).cells.at(-1);
assert.equal(monday('2026-12-02'),'2026-11-30');
assert.equal(dateOf('2026-11-29T16:00:00Z'),'2026-11-30');
let m=model([row(prev,99000),row(curr,101000)]);assert(Math.abs(cell(m,9).value-2.020202)<.00001);assert.equal(cell(m,10).value,null);
assert.equal(cell(model([row(curr,101000)]),10).value,null);
assert.equal(cell(model([row('2026-11-15T12:00:00+09:00',99000),row(curr,101000)]),10).value,null);
assert.equal(cell(model([row(prev,99000),row(curr,101000,{provider:'other'})]),9).value,null);
assert.equal(cell(model([row(prev,99000),row(curr,99000)]),9).value,0);
assert.equal(cell(model([row(prev,99000),row(curr,101000,{floorNumber:null})],{floor:'middle'}),9).value,null);
assert.equal(cell(model([row(prev,99000),row(curr,101000)],{dong:'금곡동'}),9).value,null);
// A re-observation of the same listing on one day supersedes its earlier price.
m=model([row(prev,100000),row(curr,90000),row('2026-12-02T13:00:00+09:00',110000)]);assert(Math.abs(cell(m,10).value-10)<1e-8);
assert.equal(cell(model([row(prev,100000),row(curr,90000,{area:84.99})]),10).value,null);
console.log('Weekly asking comparisons passed');
