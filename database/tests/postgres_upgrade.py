"""Run python database/tests/postgres_upgrade.py with Docker (no DB URL or ports)."""
from pathlib import Path
import subprocess
import time
import uuid


DB = Path(__file__).resolve().parents[1]
GUEST, HOST, ADMIN, FIRST, SECOND = [
    f"'00000000-0000-4000-8000-{n:012}'" for n in range(1, 6)
]
ADD_GUEST = f"INSERT INTO user_roles(user_id,role) VALUES ({HOST},'guest');"
REMOVE_HOST = f"""
DELETE FROM user_roles WHERE user_id={HOST};
UPDATE host_profiles SET application_status='suspended' WHERE user_id={HOST};
"""
BOOTSTRAP = f"""
CREATE SCHEMA auth;
CREATE TABLE auth.users(id uuid PRIMARY KEY, email text, email_confirmed_at timestamptz);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS
    $$ SELECT current_setting('test.uid',true)::uuid $$;
GRANT USAGE ON SCHEMA auth TO authenticated;
INSERT INTO auth.users(id) VALUES ({GUEST}),({HOST}),({ADMIN});
"""
FIXTURES = f"""
INSERT INTO user_roles(user_id,role) VALUES ({ADMIN},'admin'),({GUEST},'guest');
INSERT INTO institutions(name) VALUES ('School');
INSERT INTO guest_profiles(user_id,full_name,phone,institution_id)
    SELECT {GUEST},'Guest','0500000000',id FROM institutions;
INSERT INTO host_profiles(user_id,full_name,phone,city,capacity,allowed_meals,
                          kashrut_level,application_status,approved_by)
    VALUES ({HOST},'Family','0500000001','חיפה',4,'{{friday_dinner}}','kosher','approved',{ADMIN});
INSERT INTO user_roles(user_id,role) VALUES ({HOST},'host');
INSERT INTO host_invitations(token_hash,created_by,expires_at)
    VALUES (decode(repeat('11',32),'hex'),{ADMIN},now()+interval '1 day');
INSERT INTO requests(id,guest_id,hosting_date,cities,guests_count,meals)
    SELECT id,{GUEST},current_date+7,'{{חיפה}}',1,'{{friday_dinner}}'
    FROM (VALUES ({FIRST}::uuid),({SECOND}::uuid)) AS dates(id);
INSERT INTO matches(request_id,host_id) SELECT id,{HOST} FROM requests;
"""


def accept(request):
    return f"UPDATE requests SET status='accepted', host_id={HOST} WHERE id={request};"


def docker(*args):
    return subprocess.run(["docker", *args], text=True, check=True, timeout=180,
                          stdout=subprocess.PIPE).stdout.strip()


class Database:
    def __init__(self, container, database="postgres"):
        self.psql = ["docker", "exec", "-i", container, "psql", "-XqAt", "-U", "postgres",
                     "-d", database, "-v", "ON_ERROR_STOP=1", "-v", "VERBOSITY=verbose"]

    def sql(self, query, error=None):
        p = subprocess.run(self.psql, input=query, text=True, encoding="utf-8",
                           capture_output=True, timeout=30)
        check(p.returncode, p.stderr, error)
        return p.stdout.strip()

    def expect(self, query, expected):
        actual = self.sql(query)
        if actual != expected:
            raise AssertionError(f"Expected {expected!r}, got {actual!r} for {query}")

    def wait_for(self, predicate):
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            if self.sql(f"SELECT EXISTS (SELECT FROM pg_stat_activity WHERE {predicate})") == "t":
                return
            time.sleep(0.05)
        raise TimeoutError(f"PostgreSQL did not report {predicate}")

    def race(self, winner, contender, error):
        # Keep the first transaction open until the server confirms lock contention.
        with subprocess.Popen(self.psql, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True) as first:
            first.stdin.write("SET application_name='first'; BEGIN;\n" + winner + "\n")
            first.stdin.flush()
            self.wait_for("application_name='first' AND state='idle in transaction'")
            with subprocess.Popen(self.psql, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True) as second:
                second.stdin.write("SET application_name='second'; SET lock_timeout='16s';\n"
                                   + contender + "\n")
                second.stdin.flush()
                self.wait_for("application_name='second' AND cardinality(pg_blocking_pids(pid))>0")
                _, stderr = first.communicate("COMMIT;\n", timeout=20)
                check(first.returncode, stderr, None)
                _, stderr = second.communicate(timeout=20)
                check(second.returncode, stderr, error)


def check(code, stderr, error):
    if error is None and code == 0:
        return
    if error and code and f"ERROR:  {error}:" in stderr:
        return
    raise AssertionError(f"Expected SQLSTATE {error or '00000'}, got {code}: {stderr}")


def reproduce(db):
    # Roll back every scenario to leave a valid populated database for the upgrade.
    db.sql(f"DELETE FROM user_roles WHERE user_id={ADMIN}", "23503")
    db.sql(f"""BEGIN; {REMOVE_HOST} {ADD_GUEST}
        INSERT INTO guest_profiles(user_id,full_name,phone,institution_id)
            SELECT {HOST},'Suspended','0500000002',id FROM institutions;
        INSERT INTO requests(guest_id,hosting_date,cities,guests_count,meals)
            VALUES ({HOST},current_date+2,'{{חיפה}}',1,'{{friday_dinner}}');
        UPDATE host_profiles SET application_status='approved';
        INSERT INTO user_roles(user_id,role) VALUES ({HOST},'host');""", "23505")
    db.sql("""BEGIN; UPDATE institutions SET active=false;
        UPDATE guest_profiles SET institution_id=institution_id;""", "23514")
    db.expect(f"""BEGIN; {accept(FIRST)} {accept(SECOND)}
        SELECT count(*) FROM requests WHERE status='accepted'; ROLLBACK;""", "2")
    db.sql(f"""BEGIN; {accept(FIRST)} UPDATE host_profiles SET city='עכו';
        UPDATE requests SET notes='Edited' WHERE id={FIRST};""", "23514")
    db.expect(f"""BEGIN; {accept(FIRST)}
        UPDATE requests SET status='completed' WHERE id={FIRST};
        SELECT status FROM requests WHERE id={FIRST}; ROLLBACK;""", "completed")
    db.expect(f"""BEGIN; {accept(FIRST)} {REMOVE_HOST}
        SELECT status FROM requests WHERE id={FIRST}; ROLLBACK;""", "accepted")
    print("Reproduced findings 1-7 on 001-005")


def verify(db):
    db.expect("SELECT count(*) FROM matches", "2")
    db.expect("SELECT count(*) FROM host_invitations", "1")
    db.race("SET ROLE service_role; " + accept(FIRST),
            "SET ROLE service_role; " + accept(SECOND), "23505")
    db.expect("SELECT count(*) FROM requests WHERE status='accepted'", "1")
    print("Same guest and date across concurrent groups: one booking committed")

    db.sql(f"UPDATE requests SET status='cancelled',host_id=NULL WHERE id={FIRST}")
    db.race(f"SET ROLE service_role; SELECT suspend_host({ADMIN},{HOST});", ADD_GUEST, "23514")
    db.expect(f"SELECT count(*) FROM user_roles WHERE user_id={HOST}", "0")
    db.sql(f"SET ROLE service_role; SELECT restore_host({ADMIN},{HOST});")
    db.expect(f"SELECT role FROM user_roles WHERE user_id={HOST}", "host")
    print("Concurrent registration blocked during suspension, restoration succeeded")
    db.race(f"SET ROLE service_role; SELECT suspend_host({ADMIN},{HOST});",
            "SET ROLE service_role; " + accept(FIRST), "23514")
    db.expect(f"SELECT application_status FROM host_profiles WHERE user_id={HOST}", "suspended")
    db.expect(f"SELECT status FROM requests WHERE id={FIRST}", "cancelled")
    print("Concurrent acceptance rejected after suspension")
    db.sql(f"SET ROLE service_role; SELECT restore_host({ADMIN},{HOST});")
    db.race("SET ROLE service_role; " + accept(FIRST),
            f"SET ROLE service_role; SELECT suspend_host({ADMIN},{HOST});", "23514")
    db.expect(f"SELECT application_status FROM host_profiles WHERE user_id={HOST}", "approved")
    db.expect(f"SELECT status FROM requests WHERE id={FIRST}", "accepted")
    print("Concurrent suspension rejected after future acceptance")


def main():
    container = "anywhereil-293-postgres-test"
    identity = docker("inspect", container, "--format", "{{.Name}} {{.Config.Image}} {{.State.Running}}")
    if identity != "/anywhereil-293-postgres-test postgres:16-alpine true":
        raise RuntimeError(f"Unexpected test container: {identity}")
    suffix = uuid.uuid4().hex
    names = [f"ab293_upgrade_{suffix}", f"ab293_rollback_{suffix}",
             f"ab293_fresh_{suffix}"]
    created = []
    try:
        control = Database(container)
        control.expect("SELECT count(*) FROM pg_roles WHERE rolname IN "
                       "('authenticated','anon','service_role')", "3")
        for name in names:
            control.sql(f'CREATE DATABASE "{name}"')
            created.append(name)
        db, rollback, fresh = (Database(container, name) for name in names)
        for target in (db, rollback, fresh):
            target.sql(BOOTSTRAP)
            for file in sorted(DB.glob("00[1-5]_*.sql")):
                target.sql(file.read_text(encoding="utf-8"))
        db.sql(FIXTURES)
        reproduce(db)
        migration = (DB / "007_host_integrity.sql").read_text(encoding="utf-8")
        rollback.sql(FIXTURES)
        rollback.sql(accept(FIRST) + accept(SECOND))
        rollback.sql(migration, "23505")
        rollback.expect("SELECT count(*) FROM requests WHERE status='accepted'", "2")
        rollback.expect("SELECT count(*) FROM pg_indexes WHERE schemaname='public' "
                        "AND indexname='guest_booked_date'", "0")
        rollback.expect("SELECT count(*) FROM pg_trigger WHERE tgname='guest_institution_active' "
                        "AND NOT tgisinternal", "1")
        rollback.sql(f"UPDATE requests SET status='open',host_id=NULL WHERE id={SECOND}")
        rollback.sql(migration)
        fresh.sql(migration)
        print("Duplicate-data upgrade rolled back; remediation and clean install passed")
        fresh.sql("CREATE SCHEMA preview; CREATE TABLE preview.installation (ready boolean NOT NULL)")
        seed = (DB / "local" / "seed.sql").read_text(encoding="utf-8")
        fresh.sql(seed)
        applicant = "'00000000-0000-4000-8000-000000000005'"
        fresh.expect(f"SELECT count(*) FROM auth.users WHERE id={applicant}", "1")
        fresh.expect(f"SELECT count(*) FROM host_profiles WHERE user_id={applicant} "
                     "AND application_status='pending' AND city='חיפה'", "1")
        fresh.expect(f"SELECT count(*) FROM user_roles WHERE user_id={applicant}", "0")
        fresh.expect("SELECT count(*) FROM user_roles", "3")
        fresh.sql(f"SELECT public.suspend_host({ADMIN},{HOST})")
        fresh.sql(seed)
        fresh.expect(f"SELECT application_status FROM host_profiles WHERE user_id={HOST}", "suspended")
        fresh.expect("SELECT count(*) FROM user_roles", "2")
        print("Synthetic local seed is repeatable and retains changed state across connections")
        db.sql(migration)
        verify(db)
    finally:
        for name in created:
            control.sql(f'DROP DATABASE "{name}"')


if __name__ == "__main__":
    main()
