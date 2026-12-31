"""Let an admin search and edit hosts (AB#278). Adding a host is in host_admin.py."""

import re
from typing import Callable
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import ValidationError

from auth import CurrentUser, require_role
from host_applications import HOST_COLUMNS, HostApplication, field_error_response, host_details

HOST_STATUSES = ["approved", "suspended"]
PAGE_SIZE = 1000


def _all_hosts(supabase) -> list[dict]:
    """Supabase returns a limited number of rows at a time, so read page after page."""
    rows = []
    while True:
        query = supabase.table("host_profiles").select(HOST_COLUMNS).in_("application_status", HOST_STATUSES)
        query = query.order("full_name").order("user_id")
        page = query.range(len(rows), len(rows) + PAGE_SIZE - 1).execute().data
        rows += page
        if len(page) < PAGE_SIZE:
            return rows


def _matches(row: dict, search: str) -> bool:
    text = search.strip().lower()
    phone = re.sub(r"[\s()-]", "", text)
    return text in row["full_name"].lower() or text in row["city"].lower() or (phone != "" and phone in row["phone"])


def create_host_management_router(get_supabase_dep: Callable) -> APIRouter:
    router = APIRouter(prefix="/hosts", tags=["host management"])

    # Filtered here and not in the query, so characters such as % and , are plain text.
    @router.get("")
    def search_hosts(
        search: str = Query(default="", max_length=120),
        admin: CurrentUser = Depends(require_role("admin")),
        supabase=Depends(get_supabase_dep),
    ):
        try:
            rows = _all_hosts(supabase)
        except Exception:
            raise HTTPException(status_code=500, detail="Database read failed") from None
        return {"hosts": [host_details(row) for row in rows if _matches(row, search)]}

    @router.put("/{user_id}")
    def edit_host(
        user_id: UUID,
        payload: dict = Body(),
        admin: CurrentUser = Depends(require_role("admin")),
        supabase=Depends(get_supabase_dep),
    ):
        try:
            details = HostApplication.model_validate(payload)
        except ValidationError as error:
            return field_error_response(error)
        try:
            query = supabase.table("host_profiles").update(details.model_dump())
            rows = query.eq("user_id", str(user_id)).in_("application_status", HOST_STATUSES).execute().data
        except Exception:
            raise HTTPException(status_code=500, detail="Database write failed") from None
        if not rows:
            raise HTTPException(status_code=404, detail="Host not found")
        return host_details(rows[0])

    return router
