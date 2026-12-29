insert into host_profiles(user_id,full_name,phone,city,capacity,allowed_meals,kashrut_level)
values (:host,'dev_host','0500000001','Haifa',4,'{friday_dinner}','kosher');
insert into host_invitations(token_hash,created_by,created_at,expires_at)
values (decode(repeat('00',32),'hex'),:admin,now()-interval '2 days',now()-interval '1 day');
-- fails 23514
update host_invitations set used_by=:host, used_at=now()-interval '36 hours';
-- next
insert into host_invitations(token_hash,created_by,expires_at,used_by)
values (decode(repeat('11',32),'hex'),:admin,now()+interval '1 day',:host);
-- fails 23514
update host_invitations set used_by=null where used_by is not null;
-- next
update host_profiles set address='1 Test St', neighborhood='North', about_family='Family';
set role authenticated;
select 1/(1-count(*)) from host_profiles;
reset role;
-- fails 23503
insert into user_roles(user_id,role) values (:host,'host');
-- fails 23514
update host_profiles set application_status='approved';
-- fails 42501
update host_profiles set application_status='approved', approved_by=:guest;
-- fails 23514
update host_profiles set allowed_meals='{friday_dinner,friday_dinner}';
-- next
update host_profiles set application_status='approved', approved_by=:admin;
insert into user_roles(user_id,role) values (:host,'host');
-- fails 23503
update host_profiles set application_status='suspended';
-- next
delete from user_roles where user_id=:host;
update host_profiles set application_status='suspended';
-- fails 23503
insert into user_roles(user_id,role) values (:host,'host');
-- next
update host_profiles set application_status='approved';
insert into user_roles(user_id,role) values (:host,'host');
