-- #4-6: Use a separate guest and four independent request groups.
insert into auth.users(id) values ('00000000-0000-4000-8000-000000000012');
insert into user_roles(user_id,role) values ('00000000-0000-4000-8000-000000000012','guest');
insert into guest_profiles(user_id,full_name,phone,institution_id)
values ('00000000-0000-4000-8000-000000000012','Booking guest','0500000012',:school);

-- A distant session time zone must not affect the Israeli business date.
set time zone 'Pacific/Honolulu';
insert into requests(guest_id,hosting_date,cities,guests_count,meals,notes)
select '00000000-0000-4000-8000-000000000012',
       (statement_timestamp() at time zone 'Asia/Jerusalem')::date + delta,
       '{Haifa}',1,'{friday_dinner}',label
from (values (-1,'prior'),(0,'first'),(0,'alternate'),(1,'future')) as cases(delta,label);
insert into matches(request_id,host_id)
select id,:host from requests where guest_id='00000000-0000-4000-8000-000000000012';
update requests set status='accepted',host_id=:host
where guest_id='00000000-0000-4000-8000-000000000012' and notes<>'alternate';
-- fails 23505
update requests set status='accepted',host_id=:host where notes='alternate';
-- next
update requests set status='cancelled',host_id=null where notes='first';
update requests set status='accepted',host_id=:host where notes='alternate';
update requests set status='completed' where notes in ('prior','alternate');
select 1/(count(*)-1) from requests
where guest_id='00000000-0000-4000-8000-000000000012' and status='completed';
-- fails 23505
update requests set status='accepted',host_id=:host where notes='first';
-- fails 23514
update requests set hosting_date=hosting_date+10 where notes='prior';
-- fails 23514
update requests set status='completed' where notes='future';
-- fails 23514
update requests set status='completed',hosting_date=hosting_date-10 where notes='future';
-- fails 23514
insert into feedback(request_id,author_id,rating) select id,:host,5 from requests where notes='future';
-- next
reset time zone;
update host_profiles set city='Acre' where user_id=:host;
update requests set notes='revised',cities=cities where notes='future';
select 1/count(*) from requests where notes='revised' and status='accepted';
-- fails 23514
update requests set guests_count=2 where notes='revised';
-- fails 23514
update requests set cities='{Tel Aviv}' where notes='revised';
-- next
update requests set cities='{Acre}' where notes='revised';
update host_profiles set city='Haifa' where user_id=:host;
delete from requests where guest_id='00000000-0000-4000-8000-000000000012';
delete from auth.users where id='00000000-0000-4000-8000-000000000012';

-- Existing attribution remains after an administrator loses the role, while
-- a new attribution still requires an administrator at the time of the write.
delete from user_roles where user_id=:admin;
select 1/count(*) from host_profiles where user_id=:host and approved_by=:admin;
select 1/count(*) from host_invitations where created_by=:admin and used_by=:host;
-- fails 42501
insert into host_invitations(token_hash,created_by,expires_at)
values (decode(repeat('22',32),'hex'),:admin,now()+interval '1 day');
-- next
insert into user_roles(user_id,role) values (:admin,'admin');

insert into auth.users(id,email) values
('00000000-0000-4000-8000-000000000013','invited@example.invalid');
set role authenticated;
-- fails 42501
select public.approve_host(:admin,'00000000-0000-4000-8000-000000000013');
-- next
reset role;
set role service_role;
-- fails 42501
select public.create_invited_host(:guest,'00000000-0000-4000-8000-000000000013',
 'invited@example.invalid','Invited','0500000013','Haifa',2::smallint,
 '{friday_dinner}'::public.meal[],false,'kosher'::public.kashrut);
-- fails 23514
select public.create_invited_host(:admin,'00000000-0000-4000-8000-000000000013',
 'wrong@example.invalid','Invited','0500000013','Haifa',2::smallint,
 '{friday_dinner}'::public.meal[],false,'kosher'::public.kashrut);
-- next
select public.create_invited_host(:admin,'00000000-0000-4000-8000-000000000013',
 'invited@example.invalid','Invited','0500000013','Haifa',2::smallint,
 '{friday_dinner}'::public.meal[],false,'kosher'::public.kashrut);
select public.approve_host(:admin,'00000000-0000-4000-8000-000000000013');
select public.suspend_host(:admin,'00000000-0000-4000-8000-000000000013');
-- fails 23514
insert into user_roles(user_id,role)
values ('00000000-0000-4000-8000-000000000013','guest');
-- next
select public.restore_host(:admin,'00000000-0000-4000-8000-000000000013');
reset role;
select 1/count(*) from user_roles
where user_id='00000000-0000-4000-8000-000000000013' and role='host';

insert into requests(guest_id,hosting_date,cities,guests_count,meals,notes)
values (:guest,(statement_timestamp() at time zone 'Asia/Jerusalem')::date+20,
 '{Haifa}',1,'{friday_dinner}','suspension fixture');
insert into matches(request_id,host_id)
select id,:host from requests where notes='suspension fixture';
update requests set status='accepted',host_id=:host where notes='suspension fixture';
-- fails 23514
update host_profiles set application_status='suspended' where user_id=:host;
-- next
set role service_role;
-- fails 23514
select public.suspend_host(:admin,:host);
-- next
reset role;
select 1/count(*) from host_profiles where user_id=:host and application_status='approved';
select 1/count(*) from user_roles where user_id=:host and role='host';
select 1/count(*) from requests where notes='suspension fixture'
 and status='accepted' and host_id=:host;
set role service_role;
select public.suspend_host(:admin,:host,true);
reset role;
select 1/count(*) from requests where notes='suspension fixture'
 and status='open' and host_id is null;
select 1/count(*) from host_profiles where user_id=:host and application_status='suspended';
select 1/(1-count(*)) from user_roles where user_id=:host;
set role service_role;
select public.restore_host(:admin,:host);
reset role;
select 1/count(*) from user_roles where user_id=:host and role='host';
