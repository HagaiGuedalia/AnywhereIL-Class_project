insert into support_tickets(user_id,subject,message) values (:guest,'Help','Request');
insert into support_tickets(contact_email,subject,message) values ('test@example.invalid','Public','Question');
-- fails 23514
insert into support_tickets(subject,message) values ('No','Contact');
-- next
set role authenticated;
select 1/count(*) from support_tickets;
reset role;
