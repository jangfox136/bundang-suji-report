/* Pure weekly comparison: no fabricated history, no carry-forward over missing weeks. */
(function(root){
 const DAY=86400000;
 const dateOf=s=>new Date(new Date(s).getTime()+9*3600000).toISOString().slice(0,10);
 const monday=s=>{const d=new Date(s+'T00:00:00Z');d.setUTCDate(d.getUTCDate()-(d.getUTCDay()+6)%7);return d.toISOString().slice(0,10);};
 const shift=(s,n)=>new Date(Date.parse(s+'T00:00:00Z')+n*DAY).toISOString().slice(0,10);
 function build(data,{dong='',floor='all',weeks=8,now=new Date().toISOString()}={}){
  const end=monday(dateOf(now)),columns=Array.from({length:weeks},(_,i)=>shift(end,(i-weeks+1)*7));
  const eligible=(data.observations||[]).filter(r=>(!dong||r.dong===dong)&&Number.isFinite(r.price)&&r.price>0&&Number.isFinite(r.area)&&r.area>0&&r.checkedAt&&Date.parse(r.checkedAt)<=Date.parse(now)&&(floor!=='middle'||(r.floorNumber>0&&r.topFloor>0&&r.floorNumber/r.topFloor>1/3)));
  // Each provider/complex uses its last observed date within a week, avoiding stale minima.
  const last=new Map();
  for(const r of eligible){const day=dateOf(r.checkedAt),k=[monday(day),r.complexId,r.provider].join('|');if(!last.has(k)||last.get(k)<day)last.set(k,day);}
  const latestListing=new Map();
  for(const r of eligible){const k=[monday(dateOf(r.checkedAt)),r.complexId,r.provider,r.sourceUrl].join('|');if(!latestListing.has(k)||latestListing.get(k).checkedAt<r.checkedAt)latestListing.set(k,r);}
  const byWeek=new Map();
  for(const r of latestListing.values()){const day=dateOf(r.checkedAt),w=monday(day);if(day!==last.get([w,r.complexId,r.provider].join('|')))continue;
   const k=[r.complexId,r.area.toFixed(2),r.provider].join('|');if(!byWeek.has(w))byWeek.set(w,new Map());const m=byWeek.get(w);
   if(!m.has(k)||r.price<m.get(k).price||(r.price===m.get(k).price&&r.checkedAt>m.get(k).checkedAt))m.set(k,r);
  }
  // Anchor each series to its first observation in the visible comparison window.
  const baseline=new Map();for(const w of [shift(columns[0],-7),...columns])for(const [k,r] of byWeek.get(w)||[])if(!baseline.has(k))baseline.set(k,Math.floor(r.price/10000));
  const bands=[...new Set([...Array.from({length:22},(_,i)=>i+4),...baseline.values()])].sort((a,b)=>a-b);
  const rows=bands.map(band=>({band,cells:columns.map(w=>{
   const previous=byWeek.get(shift(w,-7))||new Map(),current=byWeek.get(w)||new Map(),pairs=[];
   for(const [k,r] of current){const p=previous.get(k);if(p&&baseline.get(k)===band)pairs.push({before:p,after:r,change:(r.price/p.price-1)*100});}
   return {week:w,pairs,count:pairs.length,value:pairs.length?pairs.reduce((s,p)=>s+p.change,0)/pairs.length:null};
  })}));
  return {columns,rows,latest:eligible.map(r=>r.checkedAt).sort().at(-1)||null,observations:eligible.length};
 }
 const api={build,monday,dateOf};if(typeof module!=='undefined'&&module.exports)module.exports=api;else root.RealtyAsking=api;
})(globalThis);
