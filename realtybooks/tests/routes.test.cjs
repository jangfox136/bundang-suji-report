/* Exercise actual generated books in a DOM; this is not a visual-browser test. */
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {JSDOM,VirtualConsole}=require('jsdom');
const root=path.resolve(__dirname,'..');
const read=p=>JSON.parse(fs.readFileSync(path.join(root,p),'utf8'));
const manifest=read('data/manifest.json'),geo=read('data/geo.json'),audit=read('data/audit.json'),developments=read('data/developments.json');
const books=Object.fromEntries(manifest.complexes.map(c=>[c.id,read('data/books/'+c.id+'.json')]));
const errors=[],console=new VirtualConsole();console.on('jsdomError',e=>errors.push(e.message));console.on('error',e=>errors.push(String(e)));
const dom=new JSDOM(fs.readFileSync(path.join(root,'index.html'),'utf8'),{url:'https://example.com/realtybooks/',runScripts:'outside-only',pretendToBeVisual:true,virtualConsole:console});
const w=dom.window;w.scrollTo=()=>{};w.HTMLElement.prototype.scrollIntoView=()=>{};
w.HTMLDialogElement.prototype.showModal=function(){this.open=true;};w.HTMLDialogElement.prototype.close=function(){this.open=false;};
w.__REALTYBOOKS_BUNDLE__= {manifest,geo,audit,developments,books,askingHistory:read("data/asking-history.json")};w.eval(fs.readFileSync(path.join(root,'engine.js'),'utf8'));w.eval(fs.readFileSync(path.join(root,'asking.js'),'utf8'));w.eval(fs.readFileSync(path.join(root,'app.js'),'utf8'));
const tick=()=>new Promise(r=>setTimeout(r,2));
let count=0;
async function go(route){w.location.hash=route;await tick();await tick();const text=w.document.querySelector('#main').textContent;assert(!text.includes('기록을 불러오지 못했습니다.'),route);assert(!text.includes('자료를 읽는 중 오류'),route);assert(!/undefined|NaN|\bInfinity\b/.test(text),route);count++;}
(async()=>{
 await tick();await go('#/');assert.equal(w.document.querySelectorAll('.region-tile').length,18);
 assert.equal(w.document.querySelectorAll('.neighborhood-region').length,22);
 assert.equal(w.document.querySelectorAll('#home-map .marker').length,0);
 assert(!w.document.querySelector('#main').textContent.includes('어느 동네부터 살펴볼까?'));
 const homeSvg=w.document.querySelector('.neighborhood-map'),initialBox=homeSvg.getAttribute('viewBox');
 w.document.querySelector('[data-home-zoom="in"]').click();assert.notEqual(homeSvg.getAttribute('viewBox'),initialBox);
 const homeText=w.document.querySelector('.neighborhood-region text').getAttribute('transform');assert(Number(homeText.match(/scale\(([^)]+)\)/)[1])<1);
 w.document.querySelector('[data-home-zoom="reset"]').click();assert.equal(homeSvg.getAttribute('viewBox'),initialBox);
 const neighborhood=w.document.querySelector('.neighborhood-region');await go(neighborhood.getAttribute('href'));assert(w.document.querySelector('#dong-map .map-svg'));
 await go('#/dong/geumgok');const marker=w.document.querySelector('.marker');assert(marker.querySelector('text').textContent.includes('청솔'));
 const before=marker.getAttribute('transform');w.document.querySelector('[data-zoom="in"]').click();const after=w.document.querySelector('.marker').getAttribute('transform');assert.notEqual(before,after);const labelScale=Number(after.match(/scale\(([^)]+)\)/)[1]);assert(labelScale>1&&labelScale<1.3);
 const theme=w.document.querySelector('#theme');theme.click();assert.equal(w.document.documentElement.dataset.theme,'dark');theme.click();assert.equal(w.document.documentElement.dataset.theme,'light');
 await go('#/atlas');assert(w.document.querySelector('.map-svg'));
 for(const d of manifest.legalDongs)await go('#/dong/'+encodeURIComponent(d.name));
 for(const d of manifest.adminDongs)await go('#/admin/'+encodeURIComponent(d.name));
 for(const c of manifest.complexes){
  assert.equal(books[c.id].id,c.id);
  for(const ch of ['01','02','03','04','05']){await go('#/book/'+c.id+'/'+ch);assert(w.document.querySelector('#chapter .chapter-heading'),c.id+'/'+ch);}
 }
 const sample=manifest.complexes.find(c=>books[c.id].transactions.length>50);assert(sample);
 await go('#/book/'+sample.id+'/03');
 const oneYear=w.document.querySelector('[data-years="1"]');oneYear.click();assert(oneYear.isConnected===false);assert(w.document.querySelector('[data-years="1"]').classList.contains('active'));
 const area=w.document.querySelector('[data-recent-area]:not([data-recent-area="all"])');if(area){const selected=area.dataset.recentArea;area.click();for(const row of w.document.querySelectorAll('#chapter tbody tr')){if(row.children.length===5)assert.equal(row.children[1].textContent,selected+'㎡');}}
 await go('#/search');const input=w.document.querySelector('#global-search');input.value=sample.name;input.dispatchEvent(new w.Event('input'));assert(w.document.querySelector('.search-row'));
 const labelled=manifest.complexes.find(c=>(books[c.id].plans||[]).some(p=>p.typeMatch==='source-labelled-type-sheet'));
 if(labelled){
  await go('#/book/'+labelled.id+'/02');const button=w.document.querySelector('[data-plan-area="source-types"]');assert(button);button.click();
  assert(w.document.querySelector('.plan-stage img'));assert(!w.document.querySelector('#chapter').textContent.includes('source-types㎡'));
  assert(w.document.querySelector('#chapter').textContent.includes('소수점 전용면적'));
 }
 await go('#/asking-sample');assert(w.document.querySelector('.asking-table'));assert(w.document.querySelector('#main').textContent.includes('주간 비교 자료 부족'));
 const select=w.document.querySelector('#asking-weeks');select.value='4';select.dispatchEvent(new w.Event('change'));assert.equal(w.document.querySelectorAll('.asking-table thead th').length,5);
 await go('#/sources');assert(w.document.querySelector('#main').textContent.includes(String(audit.sourceTradeRows))||w.document.querySelector('#main').textContent.includes(audit.sourceTradeRows.toLocaleString('ko-KR')));
 assert.deepEqual(errors,[]);process.stdout.write(`Passed ${count} generated-data routes, all complex chapters, dark mode, area/year filters and search.\n`);dom.window.close();
})().catch(e=>{process.stderr.write(e.stack+'\n'+errors.join('\n'));dom.window.close();process.exitCode=1;});
