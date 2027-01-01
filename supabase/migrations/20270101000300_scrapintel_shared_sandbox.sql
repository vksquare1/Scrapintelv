-- Dedicated fictional sandbox only. Apply as project database operator, not runtime login.
-- No password/secret in migration; runtime role is disabled until authorized secure activation.
set local search_path = scrapintel_app, pg_catalog;
create table photo_blobs (
    photo_id varchar(36) not null,
    content bytea not null,
    constraint pk_photo_blobs primary key (photo_id),
    constraint ck_photo_blobs_content_size check (length(content) between 1 and 5000000),
    constraint fk_photo_blobs_photo_id foreign key (photo_id) references photos(id) on delete cascade
);
alter table photo_blobs enable row level security;
revoke all on table photo_blobs from public, anon, authenticated, service_role;
update alembic_version set version_num='0006' where version_num='0005';

