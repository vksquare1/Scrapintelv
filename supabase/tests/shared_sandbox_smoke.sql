-- Operator-run test; all sample mutations roll back.
begin;
set local search_path = scrapintel_app, pg_catalog;
do $$
declare o text := 'smoke-shared-org'; u text := 'smoke-shared-user'; p text := 'smoke-shared-photo';
begin
 insert into organisations values(o,'Fictional smoke organisation','Pune','India','fixture',now());
 insert into users(id,organisation_id,email,password_hash,role,status,name,phone,created_at)
 values(u,o,'smoke-shared@example.invalid','not-a-password-hash','seller','active','Smoke Seller','fictional',now());
 insert into photos(id,owner_id,attached,created_at) values(p,u,false,now());
 insert into photo_blobs values(p,decode('ffd8ffd9','hex'));
 if (select content from photo_blobs where photo_id=p) <> decode('ffd8ffd9','hex') then raise exception 'photo read mismatch'; end if;
 begin
  update photo_blobs set content=''::bytea where photo_id=p;
  raise exception 'zero-byte photo permitted';
 exception when check_violation then null; end;
 delete from photos where id=p;
 if exists(select 1 from photo_blobs where photo_id=p) then raise exception 'cascade failed'; end if;
 if has_table_privilege('anon','scrapintel_app.photo_blobs','select') then raise exception 'browser read privilege'; end if;
 if exists(select 1 from pg_roles where rolname='scrapintel_runtime') then
  if has_schema_privilege('scrapintel_runtime','scrapintel_app','create') or
    has_table_privilege('scrapintel_runtime','scrapintel_app.alembic_version','update') or
    not has_table_privilege('scrapintel_runtime','scrapintel_app.photo_blobs','insert') then raise exception 'runtime privilege check failed'; end if;
 end if;
end $$;
select 'PASS: managed photo bytes, cascade, size constraint, browser grants (runtime grants if provisioned)' as evidence;
rollback;
