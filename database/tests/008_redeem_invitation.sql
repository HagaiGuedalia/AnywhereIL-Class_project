insert into auth.users(id,email) values
('00000000-0000-4000-8000-000000000021','first@example.invalid'),
('00000000-0000-4000-8000-000000000022','second@example.invalid');
insert into host_invitations(token_hash,created_by,expires_at)
values (decode(repeat('a1',32),'hex'),:admin,now()+interval '1 day'),
       (decode(repeat('a2',32),'hex'),:admin,now()+interval '1 day');
insert into host_invitations(token_hash,created_by,created_at,expires_at)
values (decode(repeat('a3',32),'hex'),:admin,now()-interval '2 days',now()-interval '1 day');
create function pg_temp.redeem(p_digest text,p_user uuid,p_capacity int default 2) returns text language sql as $$
 select public.redeem_host_invitation(decode(repeat(p_digest,32),'hex'),p_user,'Family','0500000021','חיפה',
  p_capacity::smallint,'{friday_dinner}'::public.meal[],false,'kosher'::public.kashrut);
$$;
set role authenticated;
-- fails 42501
select public.redeem_host_invitation(decode(repeat('a1',32),'hex'),'00000000-0000-4000-8000-000000000021',
 'Family','0500000021','חיפה',2::smallint,'{friday_dinner}'::public.meal[],false,'kosher'::public.kashrut);
-- next
reset role;
-- fails 23514
select pg_temp.redeem('a1','00000000-0000-4000-8000-000000000021',0);
-- next
select 1/count(*) from host_invitations where token_hash=decode(repeat('a1',32),'hex') and used_by is null;
select 1/(pg_temp.redeem('ff','00000000-0000-4000-8000-000000000021')='unknown')::int;
select 1/(pg_temp.redeem('a3','00000000-0000-4000-8000-000000000021')='expired')::int;
select 1/(1-count(*)) from host_profiles where user_id='00000000-0000-4000-8000-000000000021';
set role service_role;
select 1/(public.redeem_host_invitation(decode(repeat('a1',32),'hex'),'00000000-0000-4000-8000-000000000021',
 'Family','0500000021','חיפה',2::smallint,'{friday_dinner}'::public.meal[],false,'kosher'::public.kashrut)='saved')::int;
reset role;
select 1/count(*) from host_profiles where user_id='00000000-0000-4000-8000-000000000021'
 and application_status='pending' and approved_by is null;
select 1/(1-count(*)) from user_roles where user_id='00000000-0000-4000-8000-000000000021';
select 1/count(*) from host_invitations where token_hash=decode(repeat('a1',32),'hex')
 and used_by='00000000-0000-4000-8000-000000000021' and used_at is not null;
select 1/(pg_temp.redeem('a1','00000000-0000-4000-8000-000000000022')='used')::int;
select 1/(1-count(*)) from host_profiles where user_id='00000000-0000-4000-8000-000000000022';
-- fails 23505
select pg_temp.redeem('a2','00000000-0000-4000-8000-000000000021');
-- next
select 1/count(*) from host_invitations where token_hash=decode(repeat('a2',32),'hex') and used_by is null;
