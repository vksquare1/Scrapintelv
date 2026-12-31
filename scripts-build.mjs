import {readFileSync,writeFileSync,mkdirSync,readdirSync} from 'node:fs';
const read=p=>readFileSync(new URL(p,import.meta.url),'utf8');
const source=p=>read(p).replace(/^import .*?;\s*$/gm,'').replace(/\bexport\s+(?=(const|function|class)\b)/g,'');
const assets=Object.fromEntries(readdirSync(new URL('./assets/',import.meta.url)).map(n=>[n,'data:'+(n.endsWith('.jpg')?'image/jpeg':'video/mp4')+';base64,'+readFileSync(new URL('./assets/'+n,import.meta.url)).toString('base64')]));
const app=source('./web/app.mjs');const js='window.SCRAPINTEL_OFFLINE=true;window.SCRAPINTEL_ASSETS='+JSON.stringify(assets)+';\n'+source('./src/domain.mjs')+'\n'+source('./web/i18n.mjs')+'\n'+source('./web/export.mjs')+'\n'+app;
const html=read('./web/index.html').replace('<link rel="stylesheet" href="/style.css">','<style>'+read('./web/style.css')+'</style>').replace('<script type="module" src="/app.mjs"></script>','<script type="module">'+js.replaceAll('</script','<\\/script')+'</script>');
mkdirSync(new URL('./dist/',import.meta.url),{recursive:true});writeFileSync(new URL('./dist/scrapintel_v15.html',import.meta.url),html);console.log('Portable fixture HTML generated:',Buffer.byteLength(html));
