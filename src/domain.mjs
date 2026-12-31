/** ScrapIntel 15 fixture domain. Same rules in local HTTP and offline demo. No real identities/payment. */
export const VERSION='15.0.0', HS={Copper:'7404',Aluminium:'7602',Zinc:'7902'}, FEE=50000, PLAN=5000;
export const ACCOUNTS=[
 ['buyer-a','buyer','Buyer India A','Pune','buyer-a@example.invalid'],['buyer-b','buyer','Buyer India B','Delhi','buyer-b@example.invalid'],
 ['seller-a','seller','Rhein Metal Demo','Duisburg','seller-a@example.invalid'],['seller-b','seller','Bavaria Metals Demo','Nürnberg','seller-b@example.invalid'],
 ['inspector-a','inspector','Inspector West','Duisburg','inspector-a@example.invalid'],['inspector-b','inspector','Inspector South','Nürnberg','inspector-b@example.invalid'],
 ['admin','admin','ScrapIntel Operations','Germany','admin@example.invalid']
].map(([id,role,name,city,email])=>({id,role,name,city,email,org:id==='admin'||role==='inspector'?'scrapintel':id,verified:true,available:true,metals:Object.keys(HS),phone:'Fictional only',country:role==='buyer'?'India':'Germany'}));
export class DomainError extends Error{constructor(status,key){super(key);this.status=status;this.key=key}}
export const deny=(status,key)=>{throw new DomainError(status,key)};
const must=(v,key='invalid')=>{if(!v)deny(400,key)};
const text=(v,max=200)=>{must(typeof v==='string'&&v.trim().length>0&&v.trim().length<=max);return v.trim()};
const number=(v,min,max)=>{must(typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max);return v};
const date=v=>{must(typeof v==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(v)&&!isNaN(Date.parse(v))&&new Date(v+'T00:00:00Z').toISOString().slice(0,10)===v);return v};
const email=v=>{v=text(v,120);must(/^[^\s@]+@[^\s@]+\.invalid$/i.test(v),'fictionalEmail');return v};
const id=()=>crypto.randomUUID();
const stamp=()=>new Date().toISOString();
const role=(u,...roles)=>{if(!roles.includes(u.role))deny(403,'forbidden')};
const get=(arr,i)=>{const a=arr.find(x=>x.id===i);if(!a)deny(404,'notFound');return a};
const own=(a,allowed)=>{if(!allowed)deny(403,'forbidden');return a};
const phase=(a,...states)=>{if(!states.includes(a.status))deny(409,'stateConflict')};
const photo=v=>{if(!v)return '';must(typeof v==='string'&&v.length<900000&&(/^data:image\/(jpeg|png|webp);base64,[A-Za-z0-9+/=]+$/.test(v)||/^asset-0[1-6]\.jpg$/.test(v)),'invalidPhoto');return v};
const publicUser=u=>({id:u.id,name:u.name,city:u.city,role:u.role,org:u.org,verified:u.verified,available:u.available,metals:u.metals});
const notice=(s,user,key,ref)=>s.notices.unshift({id:id(),user,key,ref,read:false,at:stamp()});
const adminNotice=(s,key,ref)=>notice(s,'admin',key,ref);
const audit=(s,u,action,ref)=>s.audit.unshift({id:id(),actor:u.id,action,ref,at:stamp()});
const lotsSeed=[
 ['lot-copper','seller-a','Copper','Millberry',24,629000,'Duisburg','asset-06.jpg'],
 ['lot-aluminium','seller-b','Aluminium','6063 extrusion',38,162000,'Nürnberg','asset-05.jpg'],
 ['lot-zinc','seller-a','Zinc','Zinc die-cast scrap',19,137000,'Duisburg','asset-04.jpg']
].map(([id,seller,metal,grade,qty,price,city,photo])=>({id,seller,metal,hs:HS[metal],grade,qty,price,city,spec:'Illustrative declared grade; verify agreed composition and contamination.',photo,status:'published',version:1,updated:'2026-12-28T12:00:00.000Z'}));
export const COLLECTIONS=['users','lots','revisions','contacts','bookings','reports','payments','subscriptions','saved','notices','audit','applications','privacy','draftHistory'];
export function seed(){return {users:structuredClone(ACCOUNTS),lots:structuredClone(lotsSeed),revisions:structuredClone(lotsSeed.map(l=>({...l,id:l.id+'-v1',lot:l.id}))),contacts:[],bookings:[],reports:[],payments:[],subscriptions:[],saved:[],notices:[],audit:[],applications:[],privacy:[],draftHistory:[]}}
export function account(s,uid){return get(s.users,uid)}
const buyerOrSeller=(u,b)=>u.id===b.buyer||u.id===b.seller;
const bookingAccess=(u,b)=>u.role==='admin'||buyerOrSeller(u,b)||u.id===b.inspector;
const visibleLot=(u,l)=>l.status==='published'||u.role==='admin'||l.seller===u.id;
export function view(s,uid){
 const u=account(s,uid), admin=u.role==='admin', bookings=s.bookings.filter(b=>bookingAccess(u,b));
 const contacts=s.contacts.filter(c=>admin||buyerOrSeller(u,c)).map(c=>({...c,details:c.status==='accepted'&&buyerOrSeller(u,c)?{buyer:contactInfo(account(s,c.buyer)),seller:contactInfo(account(s,c.seller))}:undefined}));
 const active=s.subscriptions.some(q=>q.buyer===u.id&&q.status==='active'&&Date.parse(q.until)>Date.now());
 return {version:VERSION,fixture:true,user:u,users:s.users.map(publicUser),lots:s.lots.filter(l=>visibleLot(u,l)),contacts,bookings,
 reports:s.reports.filter(r=>bookings.some(b=>b.id===r.booking)&&(r.status==='submitted'||r.inspector===u.id||admin)),
 payments:s.payments.filter(p=>admin||p.buyer===u.id),saved:s.saved.filter(x=>x.user===u.id).map(x=>x.lot),notices:s.notices.filter(n=>n.user===u.id),audit:admin?s.audit.slice(0,200):[],applications:s.applications.filter(a=>admin||a.user===u.id),privacy:s.privacy.filter(a=>admin||a.user===u.id),subscription:s.subscriptions.find(q=>q.buyer===u.id)||null,entitled:active,
 market:active?Object.keys(HS).map((metal,i)=>({metal,hs:HS[metal],index:[870000,240000,274000][i],asking:s.lots.filter(l=>l.metal===metal&&l.status==='published').map(l=>l.price),date:'2026-12-28',source:'Fictional scenario—not live market data'})):[],drafts:s.draftHistory.filter(h=>h.seller===u.id).map(h=>({lot:h.lot,undo:h.undo.length,redo:h.redo.length}))};
}
function contactInfo(u){return {name:u.name,email:u.email,phone:u.phone,city:u.city}}
function validatedLot(x){
 must(Object.hasOwn(HS,x.metal)&&x.hs===HS[x.metal],'invalidHS');
 return {metal:x.metal,hs:x.hs,grade:text(x.grade,100),qty:number(x.qty,0.001,1000000),price:Math.round(number(x.price,1,100000000)),city:text(x.city,100),spec:text(x.spec,1500),photo:photo(x.photo),status:x.status==='published'?'published':'draft'};
}
function recordRevision(s,l){s.revisions.push({...structuredClone(l),id:l.id+'-v'+l.version,lot:l.id})}
function history(s,l){let h=s.draftHistory.find(h=>h.lot===l.id);if(!h){h={id:id(),lot:l.id,seller:l.seller,undo:[],redo:[]};s.draftHistory.push(h)}return h}
export function act(s,uid,action,x={}){
 const u=account(s,uid);let ref='', result=null;
 switch(action){
 case 'profile':{
  const patch={name:text(x.name,100),city:text(x.city,100),email:email(x.email),phone:text(x.phone,60)};
  if(u.role==='inspector'){patch.available=!!x.available;must(Array.isArray(x.metals)&&x.metals.length>0&&x.metals.every(m=>Object.hasOwn(HS,m)));patch.metals=[...new Set(x.metals)]}
  Object.assign(u,patch);ref=u.id;break;
 }
 case 'apply':{
  must(['buyer','seller','inspector'].includes(x.role));const a={id:id(),user:uid,role:x.role,name:text(x.name,100),city:text(x.city,100),email:email(x.email),phone:text(x.phone,60),registration:text(x.registration,160),details:text(x.details,1000),status:'pending',at:stamp()};s.applications.push(a);ref=a.id;adminNotice(s,'applicationReceived',a.id);break;
 }
 case 'reviewApplication':{
  role(u,'admin');const a=get(s.applications,x.id);phase(a,'pending');must(['approved','rejected'].includes(x.status));a.status=x.status;ref=a.id;if(x.status==='approved'){const newId='fixture-'+id();s.users.push({id:newId,role:a.role,name:a.name,city:a.city,email:a.email,phone:a.phone,org:a.role==='inspector'?'scrapintel':newId,verified:true,available:true,metals:Object.keys(HS),country:a.role==='buyer'?'India':'Germany'});a.account=newId}notice(s,a.user,'applicationReviewed',a.id);break;
 }
 case 'createLot':{
  role(u,'seller');const l={...validatedLot(x),id:id(),seller:u.id,version:1,updated:stamp()};s.lots.unshift(l);recordRevision(s,l);ref=l.id;result=l;break;
 }
 case 'editLot':{
  role(u,'seller');const l=own(get(s.lots,x.id),s.lots.some(y=>y.id===x.id&&y.seller===u.id));must(x.version===l.version,'versionConflict');phase(l,'draft','published');const patch=validatedLot(x);const h=history(s,l);if(l.status==='draft'&&patch.status==='draft'){h.undo.push(structuredClone(l));h.undo=h.undo.slice(-20);h.redo=[]}else{h.undo=[];h.redo=[]}Object.assign(l,patch,{version:l.version+1,updated:stamp()});recordRevision(s,l);ref=l.id;break;
 }
 case 'undoLot':case 'redoLot':{
  role(u,'seller');const l=get(s.lots,x.id);own(l,l.seller===u.id);phase(l,'draft');const h=history(s,l),from=action==='undoLot'?'undo':'redo',to=from==='undo'?'redo':'undo';if(!h[from].length)deny(409,'stateConflict');h[to].push(structuredClone(l));const old=h[from].pop();Object.assign(l,old,{version:l.version+1,updated:stamp()});recordRevision(s,l);ref=l.id;break;
 }
 case 'withdrawLot':{
  role(u,'seller');const l=get(s.lots,x.id);own(l,l.seller===u.id);phase(l,'draft','published');l.status='withdrawn';l.version++;recordRevision(s,l);ref=l.id;break;
 }
 case 'saveLot':{
  role(u,'buyer');const l=get(s.lots,x.id);phase(l,'published');const i=s.saved.findIndex(z=>z.user===uid&&z.lot===l.id);if(i<0)s.saved.push({id:id(),user:uid,lot:l.id});else s.saved.splice(i,1);ref=l.id;break;
 }
 case 'requestContact':{
  role(u,'buyer');const l=get(s.lots,x.id);phase(l,'published');if(s.contacts.some(c=>c.lot===l.id&&c.buyer===uid&&['requested','accepted'].includes(c.status)))deny(409,'duplicate');const c={id:id(),lot:l.id,buyer:uid,seller:l.seller,status:'requested',at:stamp()};s.contacts.push(c);notice(s,l.seller,'contactRequested',c.id);ref=c.id;break;
 }
 case 'respondContact':{
  role(u,'seller');const c=get(s.contacts,x.id);own(c,c.seller===uid);phase(c,'requested');must(['accepted','declined'].includes(x.status));c.status=x.status;c.responded=stamp();notice(s,c.buyer,'contactReviewed',c.id);ref=c.id;break;
 }
 case 'createBooking':{
  role(u,'buyer');const l=get(s.lots,x.lot);phase(l,'published');must(s.contacts.some(c=>c.lot===l.id&&c.buyer===uid&&c.status==='accepted'),'contactRequired');
  const b={id:id(),lot:l.id,lotSnapshot:structuredClone(l),buyer:uid,seller:l.seller,site:text(x.site,200),date:date(x.date),scope:text(x.scope,1500),status:'paymentPending',inspector:null,fee:FEE,at:stamp()};s.bookings.push(b);ref=b.id;result=b;break;
 }
 case 'payInspection':{
  role(u,'buyer');const b=get(s.bookings,x.id);own(b,b.buyer===uid);const old=s.payments.find(p=>p.booking===b.id&&p.status==='paid');if(old){result=old;ref=b.id;break} phase(b,'paymentPending','paymentFailed');
  const success=x.outcome==='success';must(success||x.outcome==='failure');const p={id:id(),booking:b.id,buyer:uid,type:'inspection',amount:FEE,currency:'EUR',status:success?'paid':'failed',at:stamp(),fixture:true};s.payments.push(p);b.status=success?'paid':'paymentFailed';if(success){adminNotice(s,'bookingPaid',b.id);notice(s,b.seller,'inspectionBooked',b.id)}ref=b.id;result=p;break;
 }
 case 'cancelBooking':{
  const b=get(s.bookings,x.id);own(b,u.role==='admin'||b.buyer===uid);phase(b,'paymentPending','paymentFailed','paid','assigned','declined');b.status='cancelled';const p=s.payments.find(p=>p.booking===b.id&&p.status==='paid');if(p)p.status='refunded';notice(s,b.buyer,'bookingCancelled',b.id);if(b.inspector)notice(s,b.inspector,'bookingCancelled',b.id);notice(s,b.seller,'bookingCancelled',b.id);ref=b.id;break;
 }
 case 'assign':{
  role(u,'admin');const b=get(s.bookings,x.id);phase(b,'paid','declined');const i=account(s,x.inspector);must(i.role==='inspector'&&i.verified&&i.available&&i.metals.includes(b.lotSnapshot.metal),'inspectorUnavailable');must(!s.bookings.some(z=>z.id!==b.id&&z.inspector===i.id&&z.date===b.date&&['assigned','accepted'].includes(z.status)),'inspectorUnavailable');b.inspector=i.id;b.status='assigned';notice(s,i.id,'jobAssigned',b.id);notice(s,b.buyer,'jobAssigned',b.id);ref=b.id;break;
 }
 case 'respondJob':{
  role(u,'inspector');const b=get(s.bookings,x.id);own(b,b.inspector===uid);phase(b,'assigned');must(['accepted','declined'].includes(x.status));b.status=x.status;if(x.status==='declined')adminNotice(s,'jobDeclined',b.id);else notice(s,b.buyer,'jobAccepted',b.id);ref=b.id;break;
 }
 case 'saveReport':case 'submitReport':{
  role(u,'inspector');const b=get(s.bookings,x.id);own(b,b.inspector===uid);phase(b,'accepted');const fields={observed:text(x.observed,1500),qty:number(x.qty,0,1000000),contamination:text(x.contamination,500),method:text(x.method,500),findings:text(x.findings,2000),photo:photo(x.photo),verdict:x.verdict};must(['conforms','variance','inconclusive'].includes(fields.verdict));
  let r=s.reports.find(r=>r.booking===b.id);if(r){phase(r,'draft');Object.assign(r,fields)}else{r={id:id(),booking:b.id,inspector:uid,declared:b.lotSnapshot.spec,lotSnapshot:structuredClone(b.lotSnapshot),...fields,status:'draft'};s.reports.push(r)}if(action==='submitReport'){r.status='submitted';r.submitted=stamp();b.status='submitted';notice(s,b.buyer,'reportReady',r.id);adminNotice(s,'reportReady',r.id)}ref=r.id;result=r;break;
 }
 case 'subscribe':{
  role(u,'buyer');let q=s.subscriptions.find(a=>a.buyer===uid);if(q&&q.status==='active'&&Date.parse(q.until)>Date.now()){ref=q.id;break}must(['success','failure'].includes(x.outcome));if(!q){q={id:id(),buyer:uid,status:'inactive',until:null};s.subscriptions.push(q)}const success=x.outcome==='success';q.status=success?'active':'pastDue';q.until=success?new Date(Date.now()+30*86400000).toISOString():null;s.payments.push({id:id(),buyer:uid,type:'subscription',amount:PLAN,currency:'EUR',status:success?'paid':'failed',at:stamp(),fixture:true});ref=q.id;break;
 }
 case 'cancelSubscription':{
  role(u,'buyer');const q=s.subscriptions.find(a=>a.buyer===uid);if(!q)deny(404,'notFound');q.status='cancelled';ref=q.id;break;
 }
 case 'readNotice':{const n=get(s.notices,x.id);own(n,n.user===uid);n.read=true;ref=n.id;break}
 case 'privacyRequest':{must(['export','delete'].includes(x.type));const a={id:id(),user:uid,type:x.type,status:'pending',at:stamp()};s.privacy.push(a);adminNotice(s,'privacyRequested',a.id);ref=a.id;break}
 default:deny(404,'notFound');
 }
 audit(s,u,action,ref);return result??{id:ref};
}
