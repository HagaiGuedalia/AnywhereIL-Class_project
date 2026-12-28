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
