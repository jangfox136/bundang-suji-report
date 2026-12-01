from pathlib import Path
import base64,gzip,json,re
ROOT=Path(__file__).resolve().parents[1]
manifest=json.loads((ROOT/'data/manifest.json').read_text(encoding='utf-8'))
payload={'manifest':manifest,'geo':json.loads((ROOT/'data/geo.json').read_text(encoding='utf-8')),'audit':json.loads((ROOT/'data/audit.json').read_text(encoding='utf-8')),'developments':json.loads((ROOT/'data/developments.json').read_text(encoding='utf-8')),'books':{c['id']:json.loads((ROOT/'data/books'/(c['id']+'.json')).read_text(encoding='utf-8')) for c in manifest['complexes']}}
encoded=base64.b64encode(gzip.compress(json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode('utf-8'),compresslevel=9,mtime=0)).decode()
bootstrap="window.__REALTYBOOKS_READY__=(async()=>{const bytes=Uint8Array.from(atob('"+encoded+"'),c=>c.charCodeAt(0));const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'));window.__REALTYBOOKS_BUNDLE__=JSON.parse(await new Response(stream).text());})();"
html=(ROOT/'index.html').read_text(encoding='utf-8');html=html.replace('<link rel="stylesheet" href="./styles.css">','<style>'+(ROOT/'styles.css').read_text(encoding='utf-8')+'</style>')
html=re.sub(r'<script defer src="\./(?:engine|app)\.js"></script>','',html)
for asset in ['logo.svg']:
 data_uri='data:image/svg+xml;base64,'+base64.b64encode((ROOT/asset).read_bytes()).decode();html=html.replace('./'+asset,data_uri)
scripts='<script>'+bootstrap+'</script><script>'+(ROOT/'engine.js').read_text(encoding='utf-8')+'</script><script>'+(ROOT/'app.js').read_text(encoding='utf-8')+'</script>'
html=html.replace('</body>',scripts+'</body>');(ROOT/'RealtyBooks_Bundang.html').write_text(html,encoding='utf-8')
print('Standalone HTML bytes:',(ROOT/'RealtyBooks_Bundang.html').stat().st_size,'books:',len(payload['books']))
