"""Run before and after API restart in a dedicated test Compose project."""
import datetime
import sys
import uuid
from pathlib import Path

import httpx

host = "00000000-0000-4000-8000-000000000002"
applicant = "00000000-0000-4000-8000-000000000005"
marker = Path("/tmp/preview-check")
api = httpx.Client(base_url="http://localhost:8000", trust_env=False)


def call(method, path, role, status=200, **kwargs):
    headers = {"X-Dev-Role": role, "X-Dev-User-Id": "dev_" + role} if role else {}
    response = api.request(method, path, headers=headers, **kwargs)
    assert response.status_code == status, (path, response.status_code)
    return response.json()


def host_state():
    rows = call("GET", "/local/hosts", "admin")
    return next(r["application_status"] for r in rows if r["user_id"] == host)


if sys.argv[1] == "before":
    call("GET", "/local/hosts", None, 401)
    call("GET", "/local/hosts", "guest", 403)
    call("POST", f"/local/hosts/{host}/suspend", "host", 403)
    assert host_state() == "approved"
    applicant_identity = call("GET", "/auth/me", "applicant")
    assert applicant_identity == {"id": applicant, "role": None}
    hosts = call("GET", "/local/hosts", "admin")
    assert any(r["user_id"] == applicant and r["application_status"] == "pending" for r in hosts)
    call("GET", "/requests", "applicant", 403)
    # The seed already holds this applicant's application.
    application = {"full_name": "Local applicant", "phone": "0500000005", "city": "חיפה", "capacity": 2,
                   "allowed_meals": ["friday_dinner"], "sleeping": True, "kashrut_level": "kosher"}
    call("POST", "/host-applications", "applicant", 409, json=application)
    call("POST", "/host-applications", "guest", 403, json=application)
    payload = {
        "cities": ["חיפה"], "sleeping": True,
        "hosting_date": str(datetime.date.today() + datetime.timedelta(days=10)),
        "notes": "preview-" + str(uuid.uuid4()),
    }
    result = call("POST", "/requests", "guest", 201, json=payload)
    marker.write_text(result["request"]["id"])
    host_requests = call("GET", "/requests?city=%D7%97%D7%99%D7%A4%D7%94", "host")["requests"]
    assert any(r["id"] == result["request"]["id"] for r in host_requests)
    call("POST", f"/local/hosts/{host}/suspend", "admin")
    assert host_state() == "suspended"
    call("GET", "/requests", "host", 403)
    print("Guest write, role isolation and admin suspension passed.")
elif sys.argv[1] == "after":
    assert host_state() == "suspended"
    rows = call("GET", "/requests", "guest")["requests"]
    assert marker.read_text() in [r["id"] for r in rows]
    call("POST", f"/local/hosts/{host}/restore", "admin")
    assert host_state() == "approved"
    call("GET", "/requests", "host")
    print("Persisted request and suspension verified. Admin restored the host.")
else:
    raise SystemExit("Expected before or after.")
