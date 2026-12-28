insert into user_roles values (:guest,'guest'),(:admin,'admin');
insert into institutions(id,name) values (:school,'Test college');
insert into guest_profiles(user_id,full_name,phone,institution_id)
values (:guest,'dev_guest','0500000000',:school);
-- fails 23503
insert into guest_profiles(user_id,full_name,phone,institution_id) values (:host,'Wrong role','0500000000',:school);
-- next
update institutions set active=false;
-- fails 23514
update guest_profiles set institution_id=:school;
-- next
update institutions set active=true;
set role authenticated;
select 1 / count(*) from guest_profiles;
-- fails 42501
update user_roles set role='admin';
-- next
reset role;
update guest_profiles set profile_photo_path=user_id::text || '/portrait.jpg';
-- fails 23514
update guest_profiles set profile_photo_path='https://example.invalid/photo';
-- next
update guest_profiles set profile_photo_path=null;
