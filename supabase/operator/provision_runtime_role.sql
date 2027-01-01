-- Operator approval required for role and application-table permissions. No login password.
create role scrapintel_runtime nologin nosuperuser nocreatedb nocreaterole noinherit noreplication nobypassrls;
grant usage on schema scrapintel_app to scrapintel_runtime;
grant select on table scrapintel_app.alembic_version to scrapintel_runtime;
create policy runtime_schema_version on scrapintel_app.alembic_version for select to scrapintel_runtime using (true);
do $$
declare t record;
begin
 for t in select tablename from pg_tables where schemaname='scrapintel_app' and tablename <> 'alembic_version' loop
   execute format('grant select,insert,update,delete on table scrapintel_app.%I to scrapintel_runtime', t.tablename);
   execute format('create policy runtime_access on scrapintel_app.%I for all to scrapintel_runtime using (true) with check (true)', t.tablename);
 end loop;
end $$;
grant usage,select on all sequences in schema scrapintel_app to scrapintel_runtime;
