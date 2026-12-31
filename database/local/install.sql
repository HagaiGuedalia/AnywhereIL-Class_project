-- Only run via Docker's first-start hook on this project's own fresh volume.
\set ON_ERROR_STOP on
CREATE SCHEMA preview;
CREATE TABLE preview.installation (ready boolean NOT NULL);
SET ROLE postgres;
\i /project-db/001_guests.sql
\i /project-db/002_hosts.sql
\i /project-db/003_requests.sql
\i /project-db/004_matching.sql
\i /project-db/005_support.sql
\i /project-db/007_host_integrity.sql
\i /project-db/008_redeem_invitation.sql
RESET ROLE;
\i /project-db/local/seed.sql
INSERT INTO preview.installation VALUES (true);
