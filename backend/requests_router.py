import datetime
import os
import uuid
from typing import Callable, List, Literal, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from auth import CurrentUser, dev_requested, get_current_user, require_role
from localities import LOCALITIES

# Aligned with database/002_hosts.sql and database/003_requests.sql (AB#179)
MEAL_LABELS = {
    "friday_dinner": "סעודת ליל שבת",
    "saturday_lunch": "סעודת שבת בצהריים",
    "seuda_shlishit": "סעודה שלישית",
}

KASHRUT_LABELS = {
    "any": "ללא העדפה / גמיש",
    "kosher": "כשרות רגילה",
    "mehadrin": "מהדרין",
}

GUEST_TYPE_LABELS = {
    "student": "סטודנט/ית",
    "oleh": "עולה חדש/ה",
    "lone_soldier": "חייל/ת בודד/ה",
    "visitor": "מבקר/ת",
}

MealCode = Literal["friday_dinner", "saturday_lunch", "seuda_shlishit"]
KashrutCode = Literal["any", "kosher", "mehadrin"]
GuestTypeCode = Literal["student", "oleh", "lone_soldier", "visitor"]


class HostingRequestCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cities: List[str] = Field(..., min_length=1)
    hosting_date: datetime.date
    guests_count: int = Field(default=1, ge=1, le=10)
    meals: List[MealCode] = Field(default_factory=list, max_length=3)
    sleeping: bool = False
    kashrut_level: KashrutCode = "any"
    notes: str = Field(default="", max_length=2000)
    request_group_id: Optional[uuid.UUID] = None

    @field_validator("cities")
    @classmethod
    def clean_cities(cls, values: List[str]) -> List[str]:
        cleaned = []
        for city in values:
            c = city.strip()
            if c not in LOCALITIES:
                raise ValueError("City is not in the official list")
            if c not in cleaned:
                cleaned.append(c)
        if not cleaned:
            raise ValueError("At least one city is required")
        return cleaned

    @field_validator("hosting_date")
    @classmethod
    def validate_not_past(cls, value: datetime.date) -> datetime.date:
        if value < datetime.date.today():
            raise ValueError("Past date is not allowed")
        return value

    @field_validator("meals")
    @classmethod
    def deduplicate_meals(cls, value: List[MealCode]) -> List[MealCode]:
        seen: List[MealCode] = []
        for meal in value:
            if meal not in seen:
                seen.append(meal)
        return seen

    @field_validator("notes")
    @classmethod
    def strip_notes(cls, value: str) -> str:
        return value.strip()

    @model_validator(mode="after")
    def validate_meals_or_sleeping(self) -> "HostingRequestCreate":
        # Matches public.valid_meals(meals, sleeping) in database/002_hosts.sql & 003_requests.sql
        if not self.sleeping and not self.meals:
            raise ValueError("Select at least one meal or sleeping")
        return self


class AiBioDraftRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    guest_name: str = Field(default="", max_length=120)
    guest_type: GuestTypeCode = "student"
    cities: List[str] = Field(default_factory=list)
    hosting_date: Optional[str] = Field(default=None, max_length=20)
    meals: List[MealCode] = Field(default_factory=list)
    sleeping: bool = False
    allergies_notes: str = Field(default="", max_length=300)
    rough_notes: str = Field(default="", max_length=400)


def format_host_card(row: dict) -> dict:
    meals = row.get("meals") or []
    cities = row.get("cities") or []
    sleeping = bool(row.get("sleeping"))
    kashrut = row.get("kashrut_level") or "any"
    return {
        "id": str(row.get("id")) if row.get("id") is not None else None,
        "request_group_id": (
            str(row.get("request_group_id"))
            if row.get("request_group_id") is not None
            else None
        ),
        "guest_id": str(row.get("guest_id")) if row.get("guest_id") is not None else None,
        "cities": cities,
        "cities_label": ", ".join(cities),
        "hosting_date": str(row.get("hosting_date", "")),
        "guests_count": row.get("guests_count", 1),
        "meals": meals,
        "meals_labels": [MEAL_LABELS.get(m, m) for m in meals],
        "sleeping": sleeping,
        "sleeping_label": "נדרש מקום לינה" if sleeping else "ללא צורך בלינה",
        "kashrut_level": kashrut,
        "kashrut_label": KASHRUT_LABELS.get(kashrut, kashrut),
        "notes": row.get("notes") or "",
        "status": row.get("status") or "open",
    }


def build_fallback_bio(payload: AiBioDraftRequest) -> str:
    name = payload.guest_name.strip() or "אורח/ת"
    role_label = GUEST_TYPE_LABELS.get(payload.guest_type, "אורח/ת")
    cities_text = ", ".join(c.strip() for c in payload.cities if c.strip())
    meals_text = ", ".join(MEAL_LABELS[m] for m in payload.meals if m in MEAL_LABELS)

    parts = [f"שלום רב! שמי {name}, {role_label}."]
    if cities_text:
        parts.append(f"אשמח מאוד להתארח אצלכם ב{cities_text} לשבת או לחג הקרוב.")
    else:
        parts.append("אשמח מאוד להתארח אצלכם לשבת או לחג הקרוב ולהכיר את המשפחה.")

    needs_bits = []
    if meals_text:
        needs_bits.append(f"ארוחות: {meals_text}")
    if payload.sleeping:
        needs_bits.append("כולל מקום לינה")
    if needs_bits:
        parts.append(f"מבחינת אירוח ({', '.join(needs_bits)}).")

    if payload.allergies_notes.strip():
        parts.append(f"הערה תזונתית: {payload.allergies_notes.strip()}.")
    if payload.rough_notes.strip():
        parts.append(payload.rough_notes.strip())

    parts.append("תודה מראש על הכנסת האורחים החמה!")
    return " ".join(parts)


def try_gemini_bio_draft(payload: AiBioDraftRequest) -> Optional[str]:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash").strip() or "gemini-2.0-flash"
    cities_text = ", ".join(c.strip() for c in payload.cities if c.strip()) or "לא צוינה"
    prompt = (
        "כתוב הצגה עצמית קצרה, מכבדת וחמה בעברית (3-4 משפטים, ללא כוכביות או Markdown) "
        "עבור אורח שמבקש להתארח אצל משפחה לשבת/חג דרך Anywhere in Israel.\n"
        f"שם: {payload.guest_name or 'אורח/ת'}\n"
        f"סוג אורח: {GUEST_TYPE_LABELS.get(payload.guest_type, payload.guest_type)}\n"
        f"עיר: {cities_text}\n"
        f"ארוחות: {', '.join(MEAL_LABELS[m] for m in payload.meals if m in MEAL_LABELS) or 'לא צוינו'}\n"
        f"צורך בלינה: {'כן' if payload.sleeping else 'לא'}\n"
        f"אלרגיות/הערות תזונה: {payload.allergies_notes or 'אין'}\n"
        f"הערות חופשיות מהאורח: {payload.rough_notes or 'אין'}"
    )
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    try:
        resp = httpx.post(
            url,
            params={"key": api_key},
            json={"contents": [{"parts": [{"text": prompt}]}]},
            timeout=8.0,
        )
        if resp.status_code != 200:
            return None
        data = resp.json()
        text = (
            data.get("candidates", [{}])[0]
            .get("content", {})
            .get("parts", [{}])[0]
            .get("text", "")
            .strip()
        )
        return text or None
    except Exception:
        return None


def create_requests_router(get_supabase_dep: Callable) -> APIRouter:
    router = APIRouter(tags=["requests"])

    @router.post("/requests", status_code=status.HTTP_201_CREATED)
    def submit_hosting_request(
        item: HostingRequestCreate,
        user: CurrentUser = Depends(require_role("guest")),
        supabase=Depends(get_supabase_dep),
    ):
        record = {
            "guest_id": str(user.id),
            "hosting_date": item.hosting_date.isoformat(),
            "cities": list(item.cities),
            "guests_count": item.guests_count,
            "meals": list(item.meals),
            "sleeping": item.sleeping,
            "kashrut_level": item.kashrut_level,
            "notes": item.notes or None,
            "status": "open",
        }
        if item.request_group_id is not None:
            record["request_group_id"] = str(item.request_group_id)

        try:
            res = supabase.table("requests").insert(record).execute()
            rows = res.data or []
            saved = rows[0] if rows else record
            host_card = format_host_card(saved)
            req_id = saved.get("id")
            short_code = str(req_id).split("-")[0].upper() if req_id else "CONFIRMED"
            return {
                "status": "confirmed",
                "confirmation_code": f"AII-{short_code}",
                "request": saved,
                "host_card": host_card,
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=500, detail="Database write failed"
            )

    @router.get("/requests")
    def list_hosting_requests(
        city: Optional[str] = None,
        user: CurrentUser = Depends(get_current_user),
        supabase=Depends(get_supabase_dep),
    ):
        if user.role not in ("guest", "host"):
            raise HTTPException(status_code=403, detail="Permission denied")
        if user.role == "host" and not dev_requested():
            # Candidate eligibility and hiding are not yet enforced in production.
            raise HTTPException(status_code=503, detail="Host request discovery unavailable")
        try:
            host_city = None
            if user.role == "host":
                profiles = (
                    supabase.table("host_profiles").select("city")
                    .eq("user_id", str(user.id)).eq("application_status", "approved")
                    .execute().data
                )
                if len(profiles) != 1 or not profiles[0].get("city"):
                    raise HTTPException(status_code=403, detail="Permission denied")
                host_city = profiles[0]["city"]
                if city and city.strip() != host_city:
                    return {"requests": [], "count": 0}
            query = (
                supabase.table("requests")
                .select("*")
                .order("created_at", desc=True)
                .limit(50)
            )
            if user.role == "guest":
                query = query.eq("guest_id", str(user.id))
            elif user.role == "host":
                query = query.eq("status", "open").contains("cities", [host_city])
            if user.role == "guest" and city and city.strip():
                query = query.contains("cities", [city.strip()])
            res = query.execute()
            rows = res.data or []
            return {
                "requests": [format_host_card(r) for r in rows],
                "count": len(rows),
            }
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(
                status_code=500, detail="Database read failed"
            )

    @router.post("/ai/draft-bio")
    def draft_guest_bio(payload: AiBioDraftRequest, user: CurrentUser = Depends(require_role("guest"))):
        ai_text = try_gemini_bio_draft(payload)
        if ai_text:
            return {"draft": ai_text, "source": "gemini"}
        return {"draft": build_fallback_bio(payload), "source": "fallback"}

    return router
