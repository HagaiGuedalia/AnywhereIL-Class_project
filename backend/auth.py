"""Sprint 1 identity adapter. Never connect synthetic users to Supabase."""
import os
from dataclasses import dataclass
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import Depends, HTTPException, Request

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
    """Replace this resolver with verified Supabase JWT identity in Sprint 2."""
    denied = HTTPException(status_code=401, detail="Authentication required")
    if not _isolated(request) or "authorization" in request.headers:
        raise denied
    ids = request.headers.getlist("x-dev-user-id")
    roles = request.headers.getlist("x-dev-role")
    user = USERS.get(ids[0]) if len(ids) == 1 else None
    if user is None or roles != [user.role or "applicant"]:
        raise denied
    return user


def require_role(role: Role):
    def check(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role != role:
            raise HTTPException(status_code=403, detail="Permission denied")
        return user

    return check
