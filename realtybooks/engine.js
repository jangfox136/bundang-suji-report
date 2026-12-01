(function(global){
  'use strict';
  const valid=t=>Number.isFinite(t.price)&&t.price>0&&Number.isFinite(t.area)&&t.area>0&&!t.cancelled;
  const median=xs=>{if(!xs.length)return null;const s=[...xs].sort((a,b)=>a-b),i=Math.floor(s.length/2);return s.length%2?s[i]:(s[i-1]+s[i])/2;};
  function selected(trades,area='all',years=3,asOf=null,includeCancelled=false){
    const end=asOf?new Date(asOf.slice(0,10)+'T23:59:59Z'):new Date();
    const start=new Date(end);if(years)start.setUTCFullYear(start.getUTCFullYear()-years);
    return trades.filter(t=>(includeCancelled||valid(t))&&(area==='all'||Number(t.area).toFixed(2)===area)&&(!years||new Date(t.date)>=start)&&new Date(t.date)<=end).sort((a,b)=>b.date.localeCompare(a.date));
  }
  function annual(trades,area,fromYear,toYear,{excludeDirect=true}={}){
    const rows=selected(trades,area,0,`${toYear}-12-31`).filter(t=>!excludeDirect||t.tradeType!=='직거래');
    const groups=new Map();for(const t of rows){const year=Number(t.date.slice(0,4));if(!groups.has(year))groups.set(year,[]);groups.get(year).push(t.price);}
    const out=[];for(let year=fromYear;year<=toYear;year++){const p=groups.get(year)||[];out.push({year,n:p.length,mean:p.length?p.reduce((a,b)=>a+b,0)/p.length:null,median:median(p),min:p.length?Math.min(...p):null,max:p.length?Math.max(...p):null});}return out;
  }
  function samePeriod(trades,year,throughMonth){return trades.filter(t=>valid(t)&&Number(t.date.slice(0,4))===year&&Number(t.date.slice(5,7))<=throughMonth).length;}
  function liquidity(trades,asOf,households,coverageYears=[]){
    const now=new Date(asOf),year=now.getUTCFullYear();let month=now.getUTCMonth()-1;
    let y=year;if(month<1){month+=12;y--;}
    const periods=[y-2,y-1,y].map(year=>({year,count:coverageYears.includes(year)?samePeriod(trades,year,month):null,from:`${year}-01-01`,to:`${year}-${String(month).padStart(2,'0')}`}));
    const current=periods[2].count,previous=periods[1].count;
    return {year:y,throughMonth:month,periods,current,previous,change:previous&&current!==null?(current-previous)/previous*100:null,turnover:households>0&&current!==null?current/households*100:null};
  }
  function monthly(trades,from,to,coverageMonths=[]){
    const counts=new Map();for(const t of trades){if(!valid(t))continue;const m=t.date.slice(0,7);counts.set(m,(counts.get(m)||0)+1);}
    const out=[];let cursor=new Date(from+'-01T00:00:00Z'),end=new Date(to+'-01T00:00:00Z');
    while(cursor<=end){const month=cursor.toISOString().slice(0,7);out.push({month,count:coverageMonths.includes(month)?counts.get(month)||0:null});cursor.setUTCMonth(cursor.getUTCMonth()+1);}return out;
  }
  function money(n){if(n==null||!Number.isFinite(Number(n)))return '자료 확인 필요';n=Math.round(n);const high=Math.floor(n/10000),low=n%10000;return high?`${high}억${low?' '+low.toLocaleString('ko-KR')+'만원':'원'}`:low.toLocaleString('ko-KR')+'만원';}
  function areas(trades,plans=[]){return [...new Set([...trades.filter(t=>t.area>0).map(t=>Number(t.area).toFixed(2)),...plans.filter(p=>p.exclusiveArea>0).map(p=>Number(p.exclusiveArea).toFixed(2))])].sort((a,b)=>Number(a)-Number(b));}
  global.RBEngine={valid,median,selected,annual,samePeriod,liquidity,monthly,money,areas};
})(typeof window!=='undefined'?window:globalThis);
