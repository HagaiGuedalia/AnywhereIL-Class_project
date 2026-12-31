"""Mounted only in the isolated Docker preview, outside the production image."""
from typing import Literal
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException
from postgrest import SyncPostgrestClient
from postgrest.exceptions import APIError

from auth import CurrentUser, get_current_user, require_role
from main import app, get_supabase


def preview_db(user: CurrentUser = Depends(get_current_user)):
    # No URL, key, DNS, redirects, proxy or TCP fallback. Only this project's
    # private PostgREST socket can be reached, even for absolute request URLs.
    transport = httpx.HTTPTransport(uds="/private-rest/api.sock", trust_env=False)
    with httpx.Client(base_url="http://preview", transport=transport, trust_env=False) as http:
        db = SyncPostgrestClient("http://preview", http_client=http)
        roles = db.table("user_roles").select("role").eq("user_id", str(user.id)).execute()
        # An applicant has no role yet, so no row is expected.
        if roles.data != ([{"role": user.role}] if user.role else []):
            raise HTTPException(403, "Preview role unavailable")
        yield db


# Reuse the actual /requests router. No changes to the deployment entry point.
app.dependency_overrides[get_supabase] = preview_db


@app.get("/local/hosts")
def list_fixture_hosts(
    admin: CurrentUser = Depends(require_role("admin")),
    db=Depends(preview_db),
):
    return db.table("host_profiles").select("user_id,full_name,application_status").execute().data


@app.post("/local/hosts/{host}/{operation}")
def exercise_host_rpc(
    host: UUID,
    operation: Literal["approve", "suspend", "restore"],
    admin: CurrentUser = Depends(require_role("admin")),
    db=Depends(preview_db),
):
    try:
        return db.rpc(operation + "_host", {
            "p_admin": str(admin.id), "p_host": str(host)
        }).execute().data
    except APIError as exc:
        raise HTTPException(409, "Preview transition rejected") from exc
