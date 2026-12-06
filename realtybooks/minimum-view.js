(function(root){
'use strict';
function kstDay(stamp){
 if(typeof stamp!=='string'||!/(?:Z|[+-]\d\d:\d\d)$/i.test(stamp))return null;
 const instant=Date.parse(stamp);
 return Number.isFinite(instant)?new Date(instant+9*3600000).toISOString().slice(0,10):null;
}
function latestPrices(days,observations,through){
 const result=new Map();
 function add(id,area,item,coverage){
  const day=kstDay(item?.checkedAt),floor=item?.floorNumber??item?.floor;
  if(!id||!Number.isFinite(area)||area<=0||!day||day>through||
     !Number.isInteger(floor)||floor<2||!Number.isInteger(item.price)||item.price<=0||
     !/^https:\/\//i.test(item.sourceUrl||''))return;
  const key=id+'/'+Math.floor(area),old=result.get(key);
  if(!old||day>old.day||(day===old.day&&item.price<old.item.price))
   result.set(key,{day,item:{...item,floorNumber:floor},coverage});
 }
 for(const item of observations)add(item.complexId,item.area,item,'sample');
 for(const day of days){
  if(day.date>through)continue;
  for(const row of day.rows||[]){
   if(row.complete&&row.minimum!=null&&row.winner)add(row.complexId,row.areaGroup,row.winner,'verified');
   if(row.sampleWinner)add(row.complexId,row.areaGroup,row.sampleWinner,'sample');
  }
 }
 return result;
}
function priceState(row,entry,date){
 if(row.complete&&row.minimum==null)return 'empty';
 if(!entry)return 'missing';
 return entry.day===date?'fresh':'previous';
}
const api={kstDay,latestPrices,priceState};
if(typeof module==='object'&&module.exports)module.exports=api;else root.MinimumView=api;
})(typeof globalThis==='object'?globalThis:this);
