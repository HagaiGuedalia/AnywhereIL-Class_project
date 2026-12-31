"""Single-use invitation links for families that want to host (AB#280)."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, status
from postgrest.exceptions import APIError
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from auth import CurrentUser, require_role
from host_applications import HostApplication, field_error_response
from host_applications_router import UNIQUE_VIOLATION, require_applicant

LIFETIME = timedelta(days=14)


class InvitationToken(BaseModel):
    model_config = ConfigDict(extra="forbid")

    token: str = Field(min_length=1, max_length=200)


class Redemption(InvitationToken):
    # Validated in the endpoint, to answer with a message for each field.
    application: dict


def _digest(token: str) -> str:
    """Only the digest is stored, so a database reader cannot use a link."""
    return "\\x" + hashlib.sha256(token.encode()).hexdigest()


def _status(row: dict) -> str:
    if row["used_at"]:
        return "used"
    return "valid" if datetime.fromisoformat(row["expires_at"]) > datetime.now(timezone.utc) else "expired"


def create_host_invitations_router(get_supabase_dep: Callable) -> APIRouter:
    router = APIRouter(prefix="/host-invitations", tags=["host invitations"])

    @router.post("", status_code=status.HTTP_201_CREATED)
    def create_invitation(
        admin: CurrentUser = Depends(require_role("admin")),
        supabase=Depends(get_supabase_dep),
    ):
        token = secrets.token_urlsafe(32)
        expires_at = (datetime.now(timezone.utc) + LIFETIME).isoformat()
        record = {"token_hash": _digest(token), "created_by": str(admin.id), "expires_at": expires_at}
        try:
            supabase.table("host_invitations").insert(record).execute()
        except Exception:
            raise HTTPException(status_code=500, detail="Database write failed") from None
        # The only time the token is available.
        return {"token": token, "expires_at": expires_at}

    @router.get("")
    def list_invitations(
        admin: CurrentUser = Depends(require_role("admin")),
        supabase=Depends(get_supabase_dep),
    ):
        try:
            query = supabase.table("host_invitations").select("id,created_at,expires_at,used_at,used_by")
            rows = query.order("created_at", desc=True).execute().data
            users = [row["used_by"] for row in rows if row["used_by"]]
            families = supabase.table("host_profiles").select("user_id,full_name").in_("user_id", users).execute().data
        except Exception:
            raise HTTPException(status_code=500, detail="Database read failed") from None
        names = {family["user_id"]: family["full_name"] for family in families}
        return {"invitations": [{**row, "status": _status(row), "used_by": names.get(row["used_by"])} for row in rows]}

    # The token is sent in the body, because addresses can be kept in logs.
    @router.post("/check")
    def check_invitation(item: InvitationToken, supabase=Depends(get_supabase_dep)):
        try:
            query = supabase.table("host_invitations").select("expires_at,used_at")
            rows = query.eq("token_hash", _digest(item.token)).execute().data
        except Exception:
            raise HTTPException(status_code=500, detail="Database read failed") from None
        return {"status": _status(rows[0]) if rows else "unknown"}

    @router.post("/redeem", status_code=status.HTTP_201_CREATED)
    def redeem_invitation(
        item: Redemption,
        user: CurrentUser = Depends(require_applicant),
        supabase=Depends(get_supabase_dep),
    ):
        try:
            family = HostApplication.model_validate(item.application)
        except ValidationError as error:
            return field_error_response(error)
        params = {
            "p_token_hash": _digest(item.token), "p_user": str(user.id), "p_full_name": family.full_name,
            "p_phone": family.phone, "p_city": family.city, "p_capacity": family.capacity,
            "p_meals": family.allowed_meals, "p_sleeping": family.sleeping, "p_kashrut": family.kashrut_level,
            "p_address": family.address, "p_neighborhood": family.neighborhood, "p_about_family": family.about_family,
        }
        try:
            result = supabase.rpc("redeem_host_invitation", params).execute().data
        except Exception as error:
            if isinstance(error, APIError) and error.code == UNIQUE_VIOLATION:
                raise HTTPException(status_code=409, detail="Application already exists") from None
            raise HTTPException(status_code=500, detail="Database write failed") from None
        if result == "unknown":
            raise HTTPException(status_code=404, detail="Invitation unknown")
        if result in ("used", "expired"):
            raise HTTPException(status_code=410, detail=f"Invitation {result}")
        if result != "saved":
            raise HTTPException(status_code=500, detail="Database write failed")
        return {"application_status": "pending"}

    return router
