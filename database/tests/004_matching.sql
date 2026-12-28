-- fails 23503
update requests set host_id=:host,status='accepted';
-- next
insert into matches(request_id,host_id) values (:req,:host);
update requests set cities='{Acre}';
-- fails 23514
update requests set host_id=:host,status='accepted';
-- next
update requests set cities='{Haifa,Acre}';
update requests set host_id=:host,status='accepted' where status='open';
select 1/count(*) from requests where status='accepted';
select 1/(1-count(*)) from requests where status='open' and 'Acre'=any(cities);
-- fails 23514
insert into feedback values (:req,:guest,5);
-- next
update requests set status='completed';
-- fails 23514
insert into feedback values (:req,:admin,5);
-- next
insert into feedback values (:req,:guest,5),(:req,:host,4);
-- fails 23505
insert into feedback values (:req,:guest,5);
-- next
set role authenticated;
select 1/count(*) from feedback;
reset role;
-- fails 23503
delete from auth.users where id=:guest;
-- fails 23514
update requests set status='cancelled',host_id=null;
-- next
-- Exercise the history purge order without changing later fixtures.
begin;
delete from requests where id=:req;
select 1/(1-count(*)) from matches;
select 1/(1-count(*)) from feedback;
delete from auth.users where id=:guest;
rollback;
