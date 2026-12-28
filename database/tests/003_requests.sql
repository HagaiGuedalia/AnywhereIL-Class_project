insert into requests(id,guest_id,hosting_date,cities,guests_count,meals,kashrut_level)
values (:req,:guest,current_date,'{Haifa}',2,'{friday_dinner}','kosher');
insert into hidden_requests values (:host,:req);
-- fails 23514
update requests set status='completed';
-- fails 22P02
update requests set kashrut_level='invalid';
-- next
set role authenticated;
select 1 / (1-count(*)) from hidden_requests;
reset role;
delete from hidden_requests;
update requests set meals='{}', sleeping=true;
-- fails 23514
update requests set sleeping=false;
-- fails 23514
update requests set meals='{friday_dinner,saturday_lunch,friday_dinner}';
-- fails 23514
update requests set meals='{NULL}';
-- next
update requests set meals='{friday_dinner}', sleeping=false, cities='{Haifa,Acre}';
-- fails 23505
insert into requests(request_group_id,guest_id,hosting_date,cities,guests_count,meals)
select request_group_id,guest_id,hosting_date,'{Acre}',1,meals from requests;
