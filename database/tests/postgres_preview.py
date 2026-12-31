"""Exercise the preview against only the dedicated disposable PostgreSQL container."""
import subprocess
import time
import uuid

from postgres_upgrade import BOOTSTRAP, DB, Database, docker


CONTAINER = "anywhereil-293-postgres-test"


def main():
    identity = docker("inspect", CONTAINER, "--format", "{{.Name}} {{.Config.Image}} {{.State.Running}}")
    if identity != "/anywhereil-293-postgres-test postgres:16-alpine true":
        raise RuntimeError(f"Unexpected test container: {identity}")
    suffix = uuid.uuid4().hex
    database = "ab293_preview_" + suffix
    role = "ab293_rest_" + suffix
    volume = "ab293_socket_" + suffix
    rest = "ab293-rest-" + suffix
    api = "ab293-api-" + suffix
    control = Database(CONTAINER)
    made_db = made_role = made_volume = False
    started = []
    try:
        control.sql(f'CREATE ROLE "{role}" LOGIN')
        made_role = True
        control.sql(f'GRANT service_role TO "{role}"')
        control.sql(f'CREATE DATABASE "{database}"')
        made_db = True
        db = Database(CONTAINER, database)
        db.sql(BOOTSTRAP)
        for file in sorted(DB.glob("00[1-5]_*.sql")):
            db.sql(file.read_text(encoding="utf-8"))
        db.sql((DB / "007_host_integrity.sql").read_text(encoding="utf-8"))
        db.sql((DB / "008_redeem_invitation.sql").read_text(encoding="utf-8"))
        db.sql("CREATE SCHEMA preview; CREATE TABLE preview.installation (ready boolean NOT NULL)")
        db.sql((DB / "local" / "seed.sql").read_text(encoding="utf-8"))

        docker("volume", "create", volume)
        made_volume = True
        docker("run", "--rm", "--network", "none", "--user", "0:0",
               "-v", f"{volume}:/private-rest", "--entrypoint", "sh",
               "anywhereil-preview-api:latest", "-ec",
               "chown 1000:65534 /private-rest; chmod 2750 /private-rest")
        docker("run", "-d", "--name", rest, "--network", f"container:{CONTAINER}",
               "-v", f"{volume}:/private-rest",
               "-e", f"PGRST_DB_URI=postgresql://{role}@127.0.0.1:5432/{database}",
               "-e", "PGRST_DB_ANON_ROLE=service_role",
               "-e", "PGRST_SERVER_UNIX_SOCKET=/private-rest/api.sock",
               "-e", "PGRST_SERVER_UNIX_SOCKET_MODE=660",
               "postgrest/postgrest:v14.12")
        started.append(rest)
        preview = str((DB / "local" / "preview.py").resolve())
        verify = str((DB / "local" / "verify.py").resolve())
        docker("run", "-d", "--name", api, "--network", "none",
               "-e", "APP_ENV=local", "-e", "DEV_AUTH_MODE=true",
               "-v", f"{volume}:/private-rest:ro",
               "--mount", f"type=bind,src={preview},dst=/app/preview.py,readonly",
               "--mount", f"type=bind,src={verify},dst=/app/verify.py,readonly",
               "anywhereil-preview-api:latest", "uvicorn", "preview:app",
               "--host", "127.0.0.1", "--port", "8000", "--no-access-log")
        started.append(api)
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            result = subprocess.run(
                ["docker", "exec", api, "python", "-c",
                 "import httpx; r=httpx.get('http://127.0.0.1:8000/local/hosts', "
                 "headers={'X-Dev-Role':'admin','X-Dev-User-Id':'dev_admin'}); "
                 "assert r.status_code == 200"],
                capture_output=True, text=True,
            )
            if result.returncode == 0:
                break
            time.sleep(1)
        else:
            raise RuntimeError("Preview did not become ready: " + result.stderr)
        print(docker("exec", api, "python", "/app/verify.py", "before"))
        docker("restart", api)
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            result = subprocess.run(
                ["docker", "exec", api, "python", "/app/verify.py", "after"],
                capture_output=True, text=True,
            )
            if result.returncode == 0:
                print(result.stdout.strip())
                break
            time.sleep(1)
        else:
            raise RuntimeError("Preview persistence check failed: " + result.stderr)
    finally:
        for name in reversed(started):
            docker("stop", name)
            docker("rm", name)
        if made_volume:
            docker("volume", "rm", volume)
        if made_db:
            control.sql(f'DROP DATABASE "{database}"')
        if made_role:
            control.sql(f'DROP ROLE "{role}"')


if __name__ == "__main__":
    main()
