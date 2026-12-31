"""Validation rules for a family's application to become hosts (AB#221)."""

import re
from typing import Annotated, Literal

from fastapi.responses import JSONResponse
from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    StrictInt,
    ValidationError,
    ValidationInfo,
    field_validator,
)
from pydantic_core import PydanticCustomError

from localities import LOCALITIES

Meal = Literal["friday_dinner", "saturday_lunch", "seuda_shlishit"]
Kashrut = Literal["any", "kosher", "mehadrin"]


def _without_separators(value):
    return re.sub(r"[\s()-]", "", value) if isinstance(value, str) else value


def _optional_text(max_length):
    """The table refuses empty text, so a field that was left empty is saved as null."""
    return Annotated[str | None, Field(max_length=max_length), AfterValidator(lambda text: text or None)]


class HostApplication(BaseModel):
    """Field names and choices match public.host_profiles (AB#283)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=120)
    phone: Annotated[str, Field(min_length=1, pattern=r"^\+?[0-9]{7,15}$"), BeforeValidator(_without_separators)]
    city: str = Field(min_length=1)
    neighborhood: _optional_text(120) = None
    address: _optional_text(300) = None
    capacity: StrictInt = Field(ge=1, le=20)
    kashrut_level: Kashrut
    # Stays before allowed_meals, whose rule depends on it.
    sleeping: StrictBool
    allowed_meals: list[Meal]
    about_family: _optional_text(2000) = None

    @field_validator("city")
    @classmethod
    def _official_locality(cls, city: str) -> str:
        if city not in LOCALITIES:
            raise PydanticCustomError("unknown_locality", "City is not in the official list")
        return city

    @field_validator("allowed_meals")
    @classmethod
    def _meals_or_sleeping(cls, meals: list[Meal], info: ValidationInfo) -> list[Meal]:
        if not meals and not info.data.get("sleeping"):
            raise PydanticCustomError("no_meals", "Choose a meal or offer a sleeping place")
        return list(dict.fromkeys(meals))


HOST_COLUMNS = ",".join(["user_id", "application_status", *HostApplication.model_fields])


def host_details(row: dict) -> dict:
    """The saved family details as the screens show them."""
    return {"id": row["user_id"], "application_status": row["application_status"],
            **{name: row[name] for name in HostApplication.model_fields}}


_MESSAGES = {
    "missing": "שדה חובה",
    "string_too_short": "שדה חובה",
    "string_too_long": "אפשר להזין עד {max_length} תווים",
    "string_pattern_mismatch": "יש להזין מספר טלפון תקין",
    "literal_error": "יש לבחור ערך מהרשימה",
    "unknown_locality": "יש לבחור עיר או יישוב מהרשימה",
    "no_meals": "יש לבחור לפחות סעודה אחת, אלא אם יש מקום לינה",
    "extra_forbidden": "שדה לא מוכר",
}
# For these fields every invalid value has the same explanation.
_FIELD_MESSAGES = {
    "email": "יש להזין כתובת אימייל תקינה",
    "capacity": "יש להזין מספר שלם בין 1 ל-20",
    "sleeping": "יש לבחור כן או לא",
}


def field_errors(error: ValidationError) -> dict[str, str]:
    """Return one Hebrew message per invalid field, without the submitted value."""
    messages: dict[str, str] = {}
    for item in error.errors(include_input=False, include_url=False):
        field = str(item["loc"][0]) if item["loc"] else "application"
        if field in _FIELD_MESSAGES and item["type"] != "missing":
            message = _FIELD_MESSAGES[field]
        else:
            message = _MESSAGES.get(item["type"], "ערך לא תקין").format(**item.get("ctx", {}))
        messages.setdefault(field, message)
    return messages


def field_error_response(error: ValidationError) -> JSONResponse:
    return JSONResponse({"detail": "Invalid request", "errors": field_errors(error)}, status_code=422)
