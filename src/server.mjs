import http from 'node:http';
import {DatabaseSync} from 'node:sqlite';
import {randomBytes,createHash} from 'node:crypto';
import {mkdirSync,readFileSync,existsSync} from 'node:fs';
import {dirname,resolve} from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {seed,view,act,ACCOUNTS,COLLECTIONS,DomainError,deny,VERSION} from './domain.mjs';
const root=fileURLToPath(new URL('../',import.meta.url));
const sha=v=>createHash('sha256').update(v).digest('hex');
export function openRepository(path=':memory:'){
 if(path!==':memory:'){if(!path.endsWith('.fixture.sqlite'))throw Error('Use an isolated *.fixture.sqlite database');mkdirSync(dirname(path),{recursive:true})}
 const db=new DatabaseSync(path);db.exec("PRAGMA foreign_keys=ON; PRAGMA journal_mode=WAL; CREATE TABLE IF NOT EXISTS fixture_records (collection TEXT NOT NULL, id TEXT NOT NULL, position INTEGER NOT NULL, data TEXT NOT NULL CHECK(json_valid(data)), PRIMARY KEY(collection,id)); CREATE INDEX IF NOT EXISTS fixture_records_order ON fixture_records(collection,position); CREATE TABLE IF NOT EXISTS fixture_sessions (hash TEXT PRIMARY KEY, uid TEXT NOT NULL, expires INTEGER NOT NULL); PRAGMA user_version=1;");
 const tx=fn=>{db.exec('BEGIN IMMEDIATE');try{let v=fn();db.exec('COMMIT');return v}catch(e){db.exec('ROLLBACK');throw e}};
 const put=s=>{const del=db.prepare('DELETE FROM fixture_records WHERE collection=?'),ins=db.prepare('INSERT INTO fixture_records(collection,id,position,data) VALUES(?,?,?,?)');for(const k of COLLECTIONS){del.run(k);s[k].forEach((v,i)=>ins.run(k,v.id,i,JSON.stringify(v)))}};
 const load=()=>{const s=Object.fromEntries(COLLECTIONS.map(k=>[k,[]]));for(const row of db.prepare('SELECT collection,data FROM fixture_records ORDER BY collection,position').all())s[row.collection].push(JSON.parse(row.data));return s};
 if(!db.prepare('SELECT count(*) n FROM fixture_records').get().n)tx(()=>put(seed()));
 return {db,load,mutate:(uid,a,x)=>tx(()=>{const s=load(),result=act(s,uid,a,x);put(s);return result}),reset:()=>tx(()=>{db.exec('DELETE FROM fixture_sessions');put(seed())}),close:()=>db.close()};
}
export function createServer({path=':memory:',mode=process.env.APP_MODE||'fixture'}={}){
 if(mode!=='fixture'||process.env.NODE_ENV==='production')throw Error('Production and sandbox startup blocked: approved providers and release gates required.');
 const repo=openRepository(path),db=repo.db, rate=new Map();
 function auth(req){const m=/^Bearer ([a-f0-9]{64})$/.exec(req.headers.authorization||'');if(!m)deny(401,'signInRequired');const u=db.prepare('SELECT uid FROM fixture_sessions WHERE hash=? AND expires>?').get(sha(m[1]),Date.now());if(!u)deny(401,'signInRequired');return u.uid}
 const server=http.createServer(async(req,res)=>{
  res.setHeader('X-Content-Type-Options','nosniff');res.setHeader('Referrer-Policy','no-referrer');res.setHeader('Cache-Control','no-store');res.setHeader('X-Frame-Options','DENY');res.setHeader('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; media-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'");
  const json=(status,v)=>{res.writeHead(status,{'Content-Type':'application/json; charset=utf-8'});res.end(JSON.stringify(v))};
  try{
   if(!/^(localhost|127\.0\.0\.1)(:\d+)?$/.test(req.headers.host||''))deny(403,'forbidden');
   if(req.headers.origin&&req.headers.origin!=='http://'+req.headers.host)deny(403,'forbidden');
   const url=new URL(req.url,'http://localhost'),p=url.pathname,method=req.method;
   const body=async()=>{if(!req.headers['content-type']?.startsWith('application/json'))deny(415,'invalid');let size=0,parts=[];for await(const c of req){size+=c.length;if(size>1_000_000)deny(413,'invalidPhoto');parts.push(c)}try{const v=JSON.parse(Buffer.concat(parts));if(!v||typeof v!=='object'||Array.isArray(v))deny(400,'invalid');return v}catch(e){if(e instanceof DomainError)throw e;deny(400,'invalid')}};
   if(p.startsWith('/api/')){const k=req.socket.remoteAddress,minute=Math.floor(Date.now()/60000),r=rate.get(k);const n=r?.minute===minute?r.n+1:1;rate.set(k,{minute,n});if(n>300)deny(429,'rateLimit');
    if(p==='/api/health'&&method==='GET')return json(200,{mode:'fixture',version:VERSION,externalServices:false});
    if(p==='/api/session'&&method==='POST'){let x=await body();if(!repo.load().users.some(u=>u.id===x.account))deny(401,'signInRequired');const token=randomBytes(32).toString('hex');db.prepare('DELETE FROM fixture_sessions WHERE expires<=?').run(Date.now());db.prepare('INSERT INTO fixture_sessions VALUES(?,?,?)').run(sha(token),x.account,Date.now()+3600000);return json(200,{token,state:view(repo.load(),x.account)})}
    const uid=auth(req);
    if(p==='/api/state'&&method==='GET')return json(200,view(repo.load(),uid));
    if(p==='/api/logout'&&method==='POST'){db.prepare('DELETE FROM fixture_sessions WHERE hash=?').run(sha(req.headers.authorization.slice(7)));return json(200,{ok:true})}
    if(p==='/api/reset'&&method==='POST'){const x=await body();if(x.confirm!=='RESET SCRAPINTEL FIXTURE')deny(400,'invalid');repo.reset();return json(200,{ok:true})}
    if(p==='/api/action'&&method==='POST'){const x=await body(),v=repo.mutate(uid,x.action,x.payload);return json(200,{result:v,state:view(repo.load(),uid)})}
    deny(404,'notFound');
   }
   if(method!=='GET')deny(405,'forbidden');
   const reactIndex=resolve(root,'react-dist/index.html');
   let f=p==='/'||p==='/app'||p==='/react'||p==='/react/'?'react-dist/index.html':
    p.startsWith('/react/')?p.slice(1):
    /^\/assets\/asset-\d\d\.(jpg|mp4)$/.test(p)?p.slice(1):null;
   if(!f||!existsSync(resolve(root,f)))deny(404,'notFound');
   const mime=f.endsWith('.html')?'text/html; charset=utf-8':f.endsWith('.mjs')||f.endsWith('.js')?'application/javascript':f.endsWith('.css')?'text/css':f.endsWith('.jpg')?'image/jpeg':f.endsWith('.png')?'image/png':f.endsWith('.svg')?'image/svg+xml':'video/mp4';
   const data=readFileSync(resolve(root,f));res.writeHead(200,{'Content-Type':mime,'Content-Length':data.length});res.end(data);
  }catch(e){if(!res.headersSent)json(e instanceof DomainError?e.status:500,{error:e instanceof DomainError?e.key:'serverError'});else res.end()}
 });
 return {server,repo};
}
if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){const {server}=createServer({path:process.env.DB_PATH||resolve(root,'data/scrapintel.fixture.sqlite')});server.listen(Number(process.env.PORT)||4183,'127.0.0.1',()=>console.log('ScrapIntel local fixture: http://127.0.0.1:'+server.address().port))}
