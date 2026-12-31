"""Submit and review applications to become hosts (AB#271, AB#272, AB#273, AB#275)."""

from typing import Callable
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, status
from postgrest.exceptions import APIError
from pydantic import ValidationError

from auth import CurrentUser, get_current_user, require_role
from host_admin import host_transition
from host_applications import HOST_COLUMNS, HostApplication, field_error_response, host_details

UNIQUE_VIOLATION = "23505"


def require_applicant(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """An applicant is signed in but has no role until an admin approves the application."""
    if user.role is not None:
        raise HTTPException(status_code=403, detail="Permission denied")
    return user


def create_host_applications_router(get_supabase_dep: Callable) -> APIRouter:
    router = APIRouter(tags=["host applications"])

    @router.post("/host-applications", status_code=status.HTTP_201_CREATED)
    def submit_host_application(
        # Validated below, because the shared error handler hides which field is wrong.
        payload: dict = Body(),
        user: CurrentUser = Depends(require_applicant),
        supabase=Depends(get_supabase_dep),
    ):
        try:
            application = HostApplication.model_validate(payload)
        except ValidationError as error:
            return field_error_response(error)

        record = {**application.model_dump(), "user_id": str(user.id), "application_status": "pending"}
        try:
            supabase.table("host_profiles").insert(record).execute()
        except Exception as error:
            # user_id is the primary key, so a second application is a duplicate.
            if isinstance(error, APIError) and error.code == UNIQUE_VIOLATION:
                raise HTTPException(status_code=409, detail="Application already exists") from None
            raise HTTPException(status_code=500, detail="Database write failed") from None
        return {"application_status": "pending"}

    @router.get("/host-applications")
    def list_pending_applications(
        admin: CurrentUser = Depends(require_role("admin")),
        supabase=Depends(get_supabase_dep),
    ):
        try:
            query = supabase.table("host_profiles").select(HOST_COLUMNS).eq("application_status", "pending")
            rows = query.order("created_at").execute().data
        except Exception:
            raise HTTPException(status_code=500, detail="Database read failed") from None
        return {"applications": [host_details(row) for row in rows]}

    @router.get("/host-applications/mine")
    def get_my_application_status(
        user: CurrentUser = Depends(get_current_user),
        supabase=Depends(get_supabase_dep),
    ):
        # A family has no role while it waits and becomes a host after approval.
        if user.role not in (None, "host"):
            raise HTTPException(status_code=403, detail="Permission denied")
        try:
            query = supabase.table("host_profiles").select("application_status")
            rows = query.eq("user_id", str(user.id)).execute().data
        except Exception:
            raise HTTPException(status_code=500, detail="Database read failed") from None
        return {"application_status": rows[0]["application_status"] if rows else None}

    @router.get("/host-applications/pending-count")
    def count_pending_applications(
        admin: CurrentUser = Depends(require_role("admin")),
        supabase=Depends(get_supabase_dep),
    ):
        try:
            # Only the number is read, because the notice shows no family details.
            query = supabase.table("host_profiles").select("user_id", count="exact", head=True)
            count = query.eq("application_status", "pending").execute().count
        except Exception:
            raise HTTPException(status_code=500, detail="Database read failed") from None
        return {"count": count}

    @router.post("/host-applications/{user_id}/approve")
    def approve_application(
        user_id: UUID,
        admin: CurrentUser = Depends(require_role("admin")),
        supabase=Depends(get_supabase_dep),
    ):
        host_transition(supabase, "approve_host", admin.id, user_id)
        return {"id": str(user_id), "application_status": "approved"}

    @router.post("/host-applications/{user_id}/reject")
    def reject_application(
        user_id: UUID,
        admin: CurrentUser = Depends(require_role("admin")),
        supabase=Depends(get_supabase_dep),
    ):
        try:
            # The status filter is part of the update, so a decided application never changes.
            query = supabase.table("host_profiles").update({"application_status": "rejected"})
            rows = query.eq("user_id", str(user_id)).eq("application_status", "pending").execute().data
        except Exception:
            raise HTTPException(status_code=500, detail="Database write failed") from None
        if not rows:
            raise HTTPException(status_code=409, detail="Application is not pending")
        return {"id": str(user_id), "application_status": "rejected"}

    return router
