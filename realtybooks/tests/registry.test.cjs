const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const p=process.argv[2]||path.join(__dirname,'../data/manifest.json');
const data=JSON.parse(fs.readFileSync(p,'utf8')),owners=new Map();
for(const c of data.complexes){
 for(const id of c.officialIds){assert(!owners.has(id),`Duplicate official identifier ${id}`);owners.set(id,c.id);}
 if(c.components)assert.equal(c.components.reduce((n,x)=>n+x.households,0),c.households,`Management group households: ${c.name}`);
}
for(const [a,b] of [['41135100050374','41135100006257'],['41135100006279','41135100006275'],['41135100006275','41135100006281'],['41135100053682','41135100006267']]){
 assert(owners.has(a)&&owners.has(b));assert.notEqual(owners.get(a),owners.get(b),`Distinct same-parcel complexes merged: ${a} / ${b}`);
}
assert.equal(owners.size,data.coverage.officialApartmentIds);
process.stdout.write(`Registry regression passed: ${owners.size} unique official IDs, distinct same-parcel brands, reconciled management household totals.\n`);
