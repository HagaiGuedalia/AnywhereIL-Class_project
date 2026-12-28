import datetime
import os
from typing import Callable, List, Literal, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, field_validator, model_validator

MEAL_LABELS = {
    "friday_dinner": "סעודת ליל שבת",
    "shabbat_lunch": "סעודת שבת בצהריים",
    "seudah_shlishit": "סעודה שלישית",
}

KASHRUT_LABELS = {
    "kosher": "כשרות רגילה",
    "mehadrin": "מהדרין",
    "traditional": "מסורתי",
    "flexible": "גמיש",
}

GUEST_TYPE_LABELS = {
    "student": "סטודנט/ית",
    "oleh": "עולה חדש/ה",
    "lone_soldier": "חייל/ת בודד/ה",
    "visitor": "מבקר/ת",
}

MealCode = Literal["friday_dinner", "shabbat_lunch", "seudah_shlishit"]
KashrutCode = Literal["kosher", "mehadrin", "traditional", "flexible"]
GuestTypeCode = Literal["student", "oleh", "lone_soldier", "visitor"]


class HostingRequestCreate(BaseModel):
    guest_name: str = Field(..., min_length=2, max_length=100)
    guest_type: GuestTypeCode = "student"
    city: str = Field(..., min_length=2, max_length=80)
    hosting_date: datetime.date
    guests_count: int = Field(default=1, ge=1, le=10)
    meals: List[MealCode] = Field(default_factory=list)
    needs_sleeping: bool = False
    kashrut_level: KashrutCode = "kosher"
    allergies_notes: str = Field(default="", max_length=300)
    bio_notes: str = Field(default="", max_length=600)

    @field_validator("guest_name", "city", "allergies_notes", "bio_notes")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("guest_name")
    @classmethod
    def validate_guest_name(cls, value: str) -> str:
        if len(value) < 2:
            raise ValueError("יש להזין שם מלא (לפחות 2 תווים).")
        return value

    @field_validator("city")
    @classmethod
    def validate_city(cls, value: str) -> str:
        if len(value) < 2:
            raise ValueError("יש לבחור עיר לאירוח.")
        return value

    @field_validator("hosting_date")
    @classmethod
    def validate_not_past(cls, value: datetime.date) -> datetime.date:
        if value < datetime.date.today():
            raise ValueError("לא ניתן להגיש בקשה לתאריך שכבר עבר.")
        return value

    @field_validator("meals")
    @classmethod
    def deduplicate_meals(cls, value: List[MealCode]) -> List[MealCode]:
        seen = []
        for meal in value:
            if meal not in seen:
                seen.append(meal)
        return seen

    @model_validator(mode="after")
    def validate_meals_or_sleeping(self) -> "HostingRequestCreate":
        if not self.meals and not self.needs_sleeping:
            raise ValueError("יש לבחור לפחות ארוחה אחת או לסמן צורך בלינה.")
        return self


class AiBioDraftRequest(BaseModel):
    guest_name: str = Field(default="", max_length=100)
    guest_type: GuestTypeCode = "student"
    city: str = Field(default="", max_length=80)
    hosting_date: Optional[str] = Field(default=None, max_length=20)
    meals: List[MealCode] = Field(default_factory=list)
    needs_sleeping: bool = False
    allergies_notes: str = Field(default="", max_length=300)
    rough_notes: str = Field(default="", max_length=400)


def format_host_card(row: dict) -> dict:
    meals = row.get("meals") or []
    needs_sleeping = bool(row.get("needs_sleeping"))
    kashrut = row.get("kashrut_level") or "kosher"
    guest_type = row.get("guest_type") or "student"
    return {
        "id": row.get("id"),
        "guest_name": row.get("guest_name", ""),
        "guest_type": guest_type,
        "guest_type_label": GUEST_TYPE_LABELS.get(guest_type, guest_type),
        "city": row.get("city", ""),
        "hosting_date": str(row.get("hosting_date", "")),
        "guests_count": row.get("guests_count", 1),
        "meals": meals,
        "meals_labels": [MEAL_LABELS.get(m, m) for m in meals],
        "needs_sleeping": needs_sleeping,
        "sleeping_label": "נדרש מקום לינה" if needs_sleeping else "ללא צורך בלינה",
        "kashrut_level": kashrut,
        "kashrut_label": KASHRUT_LABELS.get(kashrut, kashrut),
        "allergies_notes": row.get("allergies_notes") or "",
        "bio_notes": row.get("bio_notes") or "",
        "status": row.get("status") or "open",
    }


def build_fallback_bio(payload: AiBioDraftRequest) -> str:
    name = payload.guest_name.strip() or "אורח/ת"
    role_label = GUEST_TYPE_LABELS.get(payload.guest_type, "אורח/ת")
    city = payload.city.strip()
    meals_text = ", ".join(MEAL_LABELS[m] for m in payload.meals if m in MEAL_LABELS)

    parts = [f"שלום רב! שמי {name}, {role_label}."]
    if city:
        parts.append(f"אשמח מאוד להתארח אצלכם ב{city} לשבת או לחג הקרוב.")
    else:
        parts.append("אשמח מאוד להתארח אצלכם לשבת או לחג הקרוב ולהכיר את המשפחה.")

    needs_bits = []
    if meals_text:
        needs_bits.append(f"ארוחות: {meals_text}")
    if payload.needs_sleeping:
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
    prompt = (
        "כתוב הצגה עצמית קצרה, מכבדת וחמה בעברית (3-4 משפטים, ללא כוכביות או Markdown) "
        "עבור אורח שמבקש להתארח אצל משפחה לשבת/חג דרך Anywhere in Israel.\n"
        f"שם: {payload.guest_name or 'אורח/ת'}\n"
        f"סוג אורח: {GUEST_TYPE_LABELS.get(payload.guest_type, payload.guest_type)}\n"
        f"עיר: {payload.city or 'לא צוינה'}\n"
        f"ארוחות: {', '.join(MEAL_LABELS[m] for m in payload.meals if m in MEAL_LABELS) or 'לא צוינו'}\n"
        f"צורך בלינה: {'כן' if payload.needs_sleeping else 'לא'}\n"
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
    router = APIRouter(tags=["hosting-requests"])

    @router.post("/requests", status_code=status.HTTP_201_CREATED)
    def submit_hosting_request(
        item: HostingRequestCreate,
        supabase=Depends(get_supabase_dep),
    ):
        record = {
            "guest_name": item.guest_name,
            "guest_type": item.guest_type,
            "city": item.city,
            "hosting_date": item.hosting_date.isoformat(),
            "guests_count": item.guests_count,
            "meals": list(item.meals),
            "needs_sleeping": item.needs_sleeping,
            "kashrut_level": item.kashrut_level,
            "allergies_notes": item.allergies_notes,
            "bio_notes": item.bio_notes,
            "status": "open",
        }
        try:
            res = supabase.table("hosting_requests").insert(record).execute()
            rows = res.data or []
            saved = rows[0] if rows else record
            host_card = format_host_card(saved)
            req_id = saved.get("id")
            confirmation_code = f"AII-{req_id}" if req_id is not None else "AII-CONFIRMED"
            return {
                "status": "confirmed",
                "confirmation_code": confirmation_code,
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
        supabase=Depends(get_supabase_dep),
    ):
        try:
            query = (
                supabase.table("hosting_requests")
                .select("*")
                .order("created_at", desc=True)
                .limit(50)
            )
            if city and city.strip():
                query = query.eq("city", city.strip())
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
    def draft_guest_bio(payload: AiBioDraftRequest):
        ai_text = try_gemini_bio_draft(payload)
        if ai_text:
            return {"draft": ai_text, "source": "gemini"}
        return {"draft": build_fallback_bio(payload), "source": "fallback"}

    return router
