"""Verified Supabase identities and isolated development identities."""
import os
from dataclasses import dataclass
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException, Request
from postgrest.exceptions import APIError
from supabase import create_client
from supabase_auth.errors import AuthApiError, AuthError

Role = Literal["guest", "host", "admin"]


@dataclass(frozen=True)
class CurrentUser:
    id: UUID
    role: Role | None


# Keep these synthetic UUIDs aligned with database/local/seed.sql and database/tests/run.mjs.
USERS = {
    "dev_guest": CurrentUser(UUID("00000000-0000-4000-8000-000000000001"), "guest"),
    "dev_host": CurrentUser(UUID("00000000-0000-4000-8000-000000000002"), "host"),
    "dev_admin": CurrentUser(UUID("00000000-0000-4000-8000-000000000003"), "admin"),
    "dev_applicant": CurrentUser(UUID("00000000-0000-4000-8000-000000000005"), None),
}


def dev_requested() -> bool:
    return os.getenv("DEV_AUTH_MODE", "false").strip().lower() == "true"


def _isolated(request: Request) -> bool:
    if not dev_requested() or os.getenv("APP_ENV") != "local":
        return False
    if any(k.startswith("SUPABASE_") and v for k, v in os.environ.items()):
        return False
    if request.url.hostname not in {"127.0.0.1", "localhost", "::1"}:
        return False
    if any(k == "forwarded" or k.startswith("x-forwarded-") for k in request.headers):
        return False
    try:
        peer = ip_address(request.client.host) if request.client else None
    except ValueError:
        return False
    # Compose publishes only on loopback. Docker NAT presents a bridge peer.
    return bool(peer and (peer.is_loopback or
                          (Path("/.dockerenv").exists() and peer.is_private)))


def get_current_user(request: Request) -> CurrentUser:
    denied = HTTPException(status_code=401, detail="Authentication required")
    if dev_requested():
        if not _isolated(request) or "authorization" in request.headers:
            raise denied
        ids = request.headers.getlist("x-dev-user-id")
        roles = request.headers.getlist("x-dev-role")
        user = USERS.get(ids[0]) if len(ids) == 1 else None
        if user is None or roles != [user.role or "applicant"]:
            raise denied
        return user

    if "x-dev-user-id" in request.headers or "x-dev-role" in request.headers:
        raise denied
    values = request.headers.getlist("authorization")
    parts = values[0].split() if len(values) == 1 else []
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise denied

    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY")
    if os.getenv("VERIFIED_AUTH_ENABLED", "").strip().lower() != "true" or not url or not key:
        raise HTTPException(503, "Authentication unavailable")
    try:
        db = create_client(url, key)
        response = db.auth.get_user(parts[1])
    except AuthApiError as exc:
        if exc.status in (400, 401, 403, 422):
            raise denied from None
        raise HTTPException(503, "Authentication unavailable") from None
    except (AuthError, httpx.HTTPError, ValueError):
        raise HTTPException(503, "Authentication unavailable") from None
    try:
        user_id = UUID(str(response.user.id))
    except (AttributeError, TypeError, ValueError):
        raise denied from None
    try:
        roles = db.table("user_roles").select("role").eq("user_id", str(user_id)).execute().data
    except (APIError, httpx.HTTPError):
        raise HTTPException(503, "Authorization unavailable") from None
    if roles == []:
        return CurrentUser(user_id, None)
    if not isinstance(roles, list) or len(roles) != 1 or not isinstance(roles[0], dict):
        raise HTTPException(503, "Authorization unavailable")
    role = roles[0].get("role")
    if role not in ("guest", "host", "admin"):
        raise HTTPException(503, "Authorization unavailable")
    return CurrentUser(user_id, role)


def require_role(role: Role):
    def check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role != role:
            raise HTTPException(status_code=403, detail="Permission denied")
        return user

    return check
