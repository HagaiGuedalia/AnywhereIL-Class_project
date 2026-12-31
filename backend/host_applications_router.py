"""Save a family's application to become hosts (AB#271)."""

from typing import Callable

from fastapi import APIRouter, Body, Depends, HTTPException, status
from fastapi.responses import JSONResponse
from postgrest.exceptions import APIError
from pydantic import ValidationError

from auth import CurrentUser, get_current_user
from host_applications import HostApplication, field_errors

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
            return JSONResponse({"detail": "Invalid request", "errors": field_errors(error)}, status_code=422)

        record = {**application.model_dump(), "user_id": str(user.id), "application_status": "pending"}
        try:
            supabase.table("host_profiles").insert(record).execute()
        except Exception as error:
            # user_id is the primary key, so a second application is a duplicate.
            if isinstance(error, APIError) and error.code == UNIQUE_VIOLATION:
                raise HTTPException(status_code=409, detail="Application already exists") from None
            raise HTTPException(status_code=500, detail="Database write failed") from None
        return {"application_status": "pending"}

    return router
