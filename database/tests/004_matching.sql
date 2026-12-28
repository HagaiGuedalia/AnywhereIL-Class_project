-- fails 23503
update requests set host_id=:host,status='accepted';
-- next
insert into matches(request_id,host_id) values (:req,:host);
update requests set host_id=:host,status='accepted';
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
