"""Authenticated guest registration. No automatic migrations or cloud seeds."""
import os
import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from postgrest.exceptions import APIError
from pydantic import BaseModel, ConfigDict, Field, field_validator
from supabase_auth.errors import AuthApiError


class GuestProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    full_name: str = Field(min_length=1, max_length=120)
    phone: str = Field(min_length=7, max_length=40)
    institution_id: UUID
    gender: str | None = Field(default=None, max_length=80)
    religious_observance: str | None = Field(default=None, max_length=200)
    allergies: str | None = Field(default=None, max_length=1000)
    about_me: str | None = Field(default=None, max_length=2000)

    @field_validator("phone")
    @classmethod
    def normalize_phone(cls, value):
        value = re.sub(r"[ ()-]", "", value)
        if not re.fullmatch(r"\+?[0-9]{7,15}", value):
            raise ValueError("Invalid phone number")
        return value


def create_guest_router(get_client):
    router = APIRouter()
    bearer = HTTPBearer(auto_error=False)

    def authenticate(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    ):
        if credentials is None:
            raise HTTPException(401, "Authentication required", headers={"WWW-Authenticate": "Bearer"})
        client = get_client()
        try:
            # Remote verification by Supabase Auth; never trust a decoded JWT or submitted ID.
            result = client.auth.get_user(credentials.credentials)
            if result.user is None:
                raise HTTPException(401, "Invalid session")
            user_id = str(UUID(str(result.user.id)))
        except HTTPException:
            raise
        except AuthApiError as exc:
            if exc.status in (400, 401, 403):
                raise HTTPException(401, "Invalid session") from None
            raise HTTPException(503, "Authentication unavailable") from None
        except Exception:
            raise HTTPException(503, "Authentication unavailable") from None
        return client, user_id

    @router.get("/auth/config")
    def auth_config():
        # This separate PUBLIC setting is never derived from the server secret.
        url = os.getenv("SUPABASE_URL", "")
        public_key = os.getenv("SUPABASE_PUBLISHABLE_KEY", "")
        if not public_key.startswith("sb_publishable_") or not url.startswith("https://"):
            return {"enabled": False}
        return {"enabled": True, "url": url, "publishable_key": public_key}

    @router.get("/institutions")
    def institutions(
        auth=Depends(authenticate),
        offset: int = Query(default=0, ge=0),
        limit: int = Query(default=100, ge=1, le=100),
    ):
        client, _ = auth
        try:
            result = (
                client.table("institutions").select("id,name").eq("active", True)
                .order("name").order("id").range(offset, offset + limit - 1).execute()
            )
            return {"institutions": result.data, "has_more": len(result.data) == limit}
        except Exception:
            raise HTTPException(503, "Institutions unavailable") from None

    @router.get("/guests/profile")
    def profile_status(auth=Depends(authenticate)):
        client, user_id = auth
        try:
            result = client.table("guest_profiles").select("user_id").eq("user_id", user_id).limit(1).execute()
            return {"registered": bool(result.data)}
        except Exception:
            raise HTTPException(503, "Profile unavailable") from None

    @router.post("/guests/profile", status_code=201)
    def register_profile(profile: GuestProfile, auth=Depends(authenticate)):
        client, user_id = auth
        try:
            institution = (
                client.table("institutions").select("id").eq("id", str(profile.institution_id))
                .eq("active", True).limit(1).execute()
            )
            if not institution.data:
                raise HTTPException(422, "Institution unavailable")
            payload = profile.model_dump(mode="json")
            payload["user_id"] = user_id
            client.table("guest_profiles").insert(payload).execute()
            return {"registered": True}
        except HTTPException:
            raise
        except APIError as exc:
            if exc.code == "23505":
                raise HTTPException(409, "Profile already exists") from None
            if exc.code in ("23503", "23514"):
                raise HTTPException(422, "Profile data unavailable or invalid") from None
            raise HTTPException(503, "Registration unavailable") from None
        except Exception:
            raise HTTPException(503, "Registration unavailable") from None

    return router
