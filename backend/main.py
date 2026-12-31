import os
from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from supabase import Client, create_client

from api_logging import configure_logging, invalid_input, log_request
from auth import CurrentUser, dev_requested, get_current_user, require_role
from host_admin import create_host_admin_router
from host_applications_router import create_host_applications_router
from host_invitations_router import create_host_invitations_router
from host_management_router import create_host_management_router
from host_profile_router import create_host_profile_router
from requests_router import create_requests_router

load_dotenv()

configure_logging()

app = FastAPI(title="Anywhere in Israel API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.add_exception_handler(RequestValidationError, invalid_input)
app.middleware("http")(log_request)


def get_supabase() -> Client:
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY")
    if dev_requested() or not url or not key:
        raise HTTPException(status_code=503, detail="Database unavailable")
    return create_client(url, key)


class CheckItem(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    member_name: str = Field(min_length=1, max_length=120)
    note: str = Field(default="Stage C1 check", min_length=1, max_length=1000)


@app.get("/auth/me")
def identity(user: CurrentUser = Depends(get_current_user)):
    return user


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "anywhere-in-israel-backend"}


def reject_preview_headers(request: Request):
    if "x-dev-role" in request.headers or "x-dev-user-id" in request.headers:
        raise HTTPException(status_code=403, detail="Preview identities cannot use the database")


checks = APIRouter(
    prefix="/checks",
    dependencies=[Depends(reject_preview_headers), Depends(require_role("admin"))],
)


@checks.get("")
def list_checks():
    try:
        supabase = get_supabase()
        res = (
            supabase.table("infra_checks")
            .select("*")
            .order("id", desc=True)
            .limit(20)
            .execute()
        )
        return {"rows": res.data}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Database read failed")


@checks.post("")
def create_check(item: CheckItem):
    try:
        supabase = get_supabase()
        res = (
            supabase.table("infra_checks")
            .insert({"member_name": item.member_name, "note": item.note})
            .execute()
        )
        return {"inserted": res.data}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=500, detail="Database write failed")


@checks.get("/count")
def count_checks():
    client = get_supabase()
    try:
        result = client.table("infra_checks").select("id", count="exact", head=True).execute()
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Database count failed") from exc
    if result.count is None:
        raise HTTPException(status_code=500, detail="Database count unavailable")
    return {"count": result.count}


app.include_router(checks)
app.include_router(create_requests_router(get_supabase))
app.include_router(create_host_admin_router(get_supabase))
app.include_router(create_host_applications_router(get_supabase))
app.include_router(create_host_profile_router(get_supabase))
app.include_router(create_host_management_router(get_supabase))
app.include_router(create_host_invitations_router(get_supabase))
