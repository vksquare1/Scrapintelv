-- Dedicated sandbox only; no persistent test rows (rolled back).
begin;
set local search_path = scrapintel_app, pg_catalog;
do $$
declare o text := 'smoke-org'; b text := 'smoke-buyer'; s text := 'smoke-seller'; i text := 'smoke-inspector'; l text := 'smoke-lot'; k text := 'smoke-book'; r text := 'smoke-report';
begin
 insert into organisations values(o,'Fictional smoke organisation','Pune','India','fixture',now());
 insert into users(id,organisation_id,email,password_hash,role,status,name,phone,created_at)
 values (b,o,'smoke-buyer@example.invalid','not-a-password-hash','buyer','active','Smoke Buyer','fictional',now()),
 (s,o,'smoke-seller@example.invalid','not-a-password-hash','seller','active','Smoke Seller','fictional',now()),
 (i,o,'smoke-inspector@example.invalid','not-a-password-hash','inspector','active','Smoke Inspector','fictional',now());
 insert into lots(id,seller_id,metal,grade,quantity_kg,price_cents,city,spec,status,version,search_text,draft_first,draft_step,draft_last,created_at,updated_at)
 values(l,s,'Copper','Millberry',24000,629000,'Duisburg','Fictional lot','published',1,'copper',0,0,0,now(),now());
 insert into contact_requests(id,lot_id,buyer_id,seller_id,status,created_at) values('smoke-contact',l,b,s,'accepted',now());
 insert into bookings(id,lot_id,buyer_id,seller_id,inspector_id,lot,site,visit_date,scope,fee_cents,status,created_at,updated_at)
 values(k,l,b,s,i,'{}','Duisburg',current_date,'Fictional','50000','accepted',now(),now());
 insert into payments(id,user_id,booking_id,kind,amount_cents,currency,status,provider,created_at) values('smoke-pay',b,k,'inspection',50000,'EUR','paid','simulated',now());
 insert into reports(id,booking_id,observed,quantity_kg,contamination,method,findings,verdict,status,version,updated_at,submitted_at)
 values(r,k,'Fictional observation',24000,'none','visual','conforms','conforms','submitted',1,now(),now());
 if not exists(select 1 from reports rp join bookings bk on bk.id=rp.booking_id join lots lt on lt.id=bk.lot_id where rp.id=r and bk.buyer_id=b and lt.seller_id=s) then raise exception 'relationship read failed'; end if;
 begin
  insert into payments(id,user_id,booking_id,kind,amount_cents,currency,status,provider,created_at) values('smoke-pay2',b,k,'inspection',50000,'EUR','paid','simulated',now());
  raise exception 'duplicate paid booking accepted';
 exception when unique_violation then null; end;
 begin
  update lots set metal='Unknown' where id=l;
  raise exception 'invalid metal accepted';
 exception when foreign_key_violation then null; end;
 if exists(select 1 from pg_class c join pg_namespace n on n.oid=c.relnamespace where n.nspname='scrapintel_app' and c.relkind='r' and (not c.relrowsecurity or has_table_privilege('anon',c.oid,'select') or has_table_privilege('authenticated',c.oid,'select'))) then raise exception 'browser exposure'; end if;
end $$;
select 'PASS: relational workflow, FK, unique paid booking, private RLS' as evidence;
rollback;
