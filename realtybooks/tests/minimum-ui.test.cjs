const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {JSDOM}=require('jsdom'),root=path.join(__dirname,'..');
async function main(){
 const html=fs.readFileSync(path.join(root,'minimum.html'),'utf8');
 const dom=new JSDOM(html,{runScripts:'outside-only',url:'https://example.org/minimum.html'});
 const w=dom.window;
 const row={complexId:'a',areaGroup:59,name:'테스트단지',dong:'정자동',complete:false,minimum:null,sampleMinimum:null,sampleCount:0,status:'unconfirmed',reason:'provider disabled:',checkedAt:'2026-12-06T10:00:00+09:00'};
 const observation={complexId:'a',area:59.9,price:120000,floorNumber:2,provider:'테스트출처',sourceUrl:'https://example.org/listing/1',checkedAt:'2026-12-05T10:00:00+09:00'};
 const daily={days:[{date:'2026-12-06',complexCount:1,verifiedRows:0,rows:[row]}]};
 w.fetch=async url=>({ok:true,json:async()=>url.includes('asking-history')?{observations:[observation]}:daily});
 w.eval(fs.readFileSync(path.join(root,'minimum-view.js'),'utf8'));
 w.eval([...html.matchAll(/<script>([\s\S]*?)<\/script>/g)][0][1]);
 await new Promise(resolve=>setTimeout(resolve,20));
 assert.match(w.document.querySelector('#rows').textContent,/12억원/);
 assert.match(w.document.querySelector('#rows').textContent,/이전 관측/);
 assert.match(w.document.querySelector('#info').textContent,/이전 가격 1행/);
 const state=w.document.getElementById('state');state.value='fresh';state.dispatchEvent(new w.Event('change'));
 assert.equal(w.document.querySelectorAll('#rows tr').length,0);
 state.value='previous';state.dispatchEvent(new w.Event('change'));
 assert.equal(w.document.querySelectorAll('#rows tr').length,1);
 w.document.querySelector('#rows button').click();
 assert.match(w.document.querySelector('#history').textContent,/관측일 2026-12-05/);
 assert.match(w.document.querySelector('#rows').textContent,/비교 불가/);
 dom.window.close();console.log('Minimum page rendering, source/date labels, filters and history passed');
}
main().catch(error=>{console.error(error);process.exitCode=1});
