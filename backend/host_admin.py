"""Opt-in production host administration using verified Auth identities."""

import os
from typing import Callable, Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from postgrest.exceptions import APIError
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator
from supabase_auth.errors import AuthApiError, AuthError

from auth import dev_requested

Meal = Literal["friday_dinner", "saturday_lunch", "seuda_shlishit"]
Kashrut = Literal["any", "kosher", "mehadrin"]


class InvitedHost(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    email: str = Field(min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    full_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(pattern=r"^\+?[0-9]{7,15}$")
    city: str = Field(min_length=1, max_length=100)
    capacity: StrictInt = Field(ge=1, le=32767)
    meals: list[Meal] = Field(max_length=3)
    sleeping: StrictBool
    kashrut: Kashrut
    address: str | None = Field(default=None, min_length=1, max_length=300)
    neighborhood: str | None = Field(default=None, min_length=1, max_length=120)
    about_family: str | None = Field(default=None, min_length=1, max_length=2000)

    @model_validator(mode="after")
    def valid_meals(self):
        if len(set(self.meals)) != len(self.meals) or (not self.sleeping and not self.meals):
            raise ValueError("Invalid meals")
        return self


class Suspension(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reopen_future: StrictBool = False


def _enabled():
    if dev_requested() or os.getenv("HOST_ADMIN_API_ENABLED", "").lower() != "true":
        raise HTTPException(404, "Not found")


def _bearer(request: Request) -> str:
    if "x-dev-role" in request.headers or "x-dev-user-id" in request.headers:
        raise HTTPException(401, "Authentication required")
    values = request.headers.getlist("authorization")
    if len(values) != 1:
        raise HTTPException(401, "Authentication required")
    parts = values[0].split()
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(401, "Authentication required")
    return parts[1]


def create_host_admin_router(get_supabase: Callable) -> APIRouter:
    router = APIRouter(prefix="/admin/hosts", tags=["host administration"],
                       dependencies=[Depends(_enabled)])

    def administrator(token: str = Depends(_bearer), db=Depends(get_supabase)) -> UUID:
        try:
            response = db.auth.get_user(token)
        except AuthApiError as exc:
            if exc.status in (400, 401, 403):
                raise HTTPException(401, "Authentication required") from None
            raise HTTPException(503, "Authentication unavailable") from None
        except (AuthError, httpx.HTTPError):
            raise HTTPException(503, "Authentication unavailable") from None
        try:
            user_id = UUID(str(response.user.id))
        except (AttributeError, TypeError, ValueError):
            raise HTTPException(401, "Authentication required") from None
        try:
            roles = db.table("user_roles").select("role").eq("user_id", str(user_id)).execute().data
        except (APIError, httpx.HTTPError):
            raise HTTPException(503, "Authorization unavailable") from None
        if roles != [{"role": "admin"}]:
            raise HTTPException(403, "Permission denied")
        return user_id

    @router.post("", status_code=201)
    def create_host(item: InvitedHost, admin: UUID = Depends(administrator),
                    db=Depends(get_supabase)):
        # Auth's invite endpoint can reuse an existing unconfirmed identity.
        # Create first: Auth rejects duplicate email addresses instead.
        try:
            created = db.auth.admin.create_user({"email": item.email, "email_confirm": False})
        except AuthApiError as exc:
            if exc.status in (400, 409, 422):
                raise HTTPException(409, "Identity could not be created") from None
            raise HTTPException(503, "Identity creation outcome uncertain; reconcile before retry") from None
        except (AuthError, httpx.HTTPError):
            raise HTTPException(503, "Identity creation outcome uncertain; reconcile before retry") from None
        try:
            user_id = UUID(str(created.user.id))
            email = created.user.email
            confirmed = created.user.email_confirmed_at
        except (AttributeError, TypeError, ValueError):
            raise HTTPException(502, "Identity creation outcome uncertain; reconcile before retry") from None
        if not email or email.lower() != item.email.lower() or confirmed is not None:
            raise HTTPException(502, "Identity creation outcome uncertain; reconcile before retry")
        params = {
            "p_admin": str(admin), "p_user": str(user_id), "p_email": item.email,
            "p_full_name": item.full_name, "p_phone": item.phone, "p_city": item.city,
            "p_capacity": item.capacity, "p_meals": item.meals, "p_sleeping": item.sleeping,
            "p_kashrut": item.kashrut, "p_address": item.address,
            "p_neighborhood": item.neighborhood, "p_about_family": item.about_family,
        }
        try:
            result = db.rpc("create_invited_host", params).execute()
        except (APIError, httpx.HTTPError):
            raise HTTPException(503, "Profile creation outcome uncertain; reconcile before retry") from None
        if str(result.data) != str(user_id):
            raise HTTPException(502, "Profile creation outcome uncertain; reconcile before retry")
        try:
            invited = db.auth.admin.invite_user_by_email(item.email)
            invited_id = UUID(str(invited.user.id))
        except (AuthError, httpx.HTTPError, AttributeError, TypeError, ValueError):
            raise HTTPException(503, "Invitation outcome uncertain; reconcile before retry") from None
        if invited_id != user_id:
            raise HTTPException(502, "Invitation outcome uncertain; reconcile before retry")
        return {"user_id": str(user_id), "application_status": "pending"}

    @router.post("/{host_id}/approve")
    def approve(host_id: UUID, admin: UUID = Depends(administrator), db=Depends(get_supabase)):
        return host_transition(db, "approve_host", admin, host_id)

    @router.post("/{host_id}/suspend")
    def suspend(host_id: UUID, item: Suspension, admin: UUID = Depends(administrator),
                db=Depends(get_supabase)):
        return host_transition(db, "suspend_host", admin, host_id, item.reopen_future)

    @router.post("/{host_id}/restore")
    def restore(host_id: UUID, admin: UUID = Depends(administrator), db=Depends(get_supabase)):
        return host_transition(db, "restore_host", admin, host_id)

    return router


def host_transition(db, name: str, admin: UUID, host: UUID, reopen: bool | None = None):
    params = {"p_admin": str(admin), "p_host": str(host)}
    if reopen is not None:
        params["p_reopen_future"] = reopen
    try:
        result = db.rpc(name, params).execute().data
    except APIError as exc:
        if exc.code in ("23514", "23505", "23503", "42501"):
            raise HTTPException(409, "Host transition rejected") from None
        raise HTTPException(503, "Host transition unavailable") from None
    except httpx.HTTPError:
        raise HTTPException(503, "Host transition outcome uncertain; reconcile before retry") from None
    expected_status = "suspended" if name == "suspend_host" else "approved"
    if not isinstance(result, dict) or result.get("user_id") != str(host) \
            or result.get("application_status") != expected_status:
        raise HTTPException(502, "Host transition outcome uncertain; reconcile before retry")
    return result
