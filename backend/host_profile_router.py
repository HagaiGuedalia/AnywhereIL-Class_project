"""Let a host read and update their own family profile (AB#276)."""

from typing import Callable

from fastapi import APIRouter, Body, Depends, HTTPException
from pydantic import ValidationError

from auth import CurrentUser, require_role
from host_applications import HOST_COLUMNS, HostApplication, field_error_response, host_details


def create_host_profile_router(get_supabase_dep: Callable) -> APIRouter:
    router = APIRouter(prefix="/host-profile", tags=["host profile"])

    def own_profile(query, user: CurrentUser, failure: str) -> dict:
        """Run the query on the signed-in host's approved profile only."""
        try:
            rows = query.eq("user_id", str(user.id)).eq("application_status", "approved").execute().data
        except Exception:
            raise HTTPException(status_code=500, detail=failure) from None
        if not rows:
            raise HTTPException(status_code=404, detail="Host profile not found")
        return host_details(rows[0])

    @router.get("")
    def read_profile(
        user: CurrentUser = Depends(require_role("host")),
        supabase=Depends(get_supabase_dep),
    ):
        return own_profile(supabase.table("host_profiles").select(HOST_COLUMNS), user, "Database read failed")

    @router.put("")
    def update_profile(
        payload: dict = Body(),
        user: CurrentUser = Depends(require_role("host")),
        supabase=Depends(get_supabase_dep),
    ):
        try:
            details = HostApplication.model_validate(payload)
        except ValidationError as error:
            return field_error_response(error)
        return own_profile(
            supabase.table("host_profiles").update(details.model_dump()), user, "Database write failed"
        )

    return router
