import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from supabase import Client, create_client
from fastapi.exceptions import RequestValidationError
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.responses import JSONResponse
from guests import create_guest_router

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")

app = FastAPI(title="Anywhere in Israel API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_supabase() -> Client:
    if not SUPABASE_URL or not SUPABASE_KEY:
        raise HTTPException(
            status_code=500,
            detail="Missing SUPABASE_URL or SUPABASE_KEY in .env",
        )
    return create_client(SUPABASE_URL, SUPABASE_KEY)


app.include_router(create_guest_router(get_supabase))


@app.exception_handler(RequestValidationError)
async def safe_profile_validation(request, exc):
    if request.url.path == "/guests/profile":
        # Avoid reflecting private profile values in validation error bodies.
        return JSONResponse(status_code=422, content={
            "detail": "Invalid profile fields",
            "fields": [str(error["loc"][-1]) for error in exc.errors()],
        })
    return await request_validation_exception_handler(request, exc)


class CheckItem(BaseModel):
    member_name: str
    note: str = "Stage C1 check"


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "anywhere-in-israel-backend"}


@app.get("/checks")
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


@app.post("/checks")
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


@app.get("/checks/count")
def count_checks():
    client = get_supabase()
    try:
        result = client.table("infra_checks").select("id", count="exact", head=True).execute()
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Database count failed") from exc
    if result.count is None:
        raise HTTPException(status_code=500, detail="Database count unavailable")
    return {"count": result.count}
