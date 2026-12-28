"""Validation rules for a family's application to become hosts (AB#221)."""

import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, StrictBool, StrictInt, ValidationError

EnglishLevel = Literal["native", "fluent", "conversational", "basic"]
Meal = Literal["friday_dinner", "saturday_lunch", "seuda_shlishit"]
Kashrut = Literal["any", "kosher", "mehadrin"]


def _without_separators(value):
    return re.sub(r"[\s()-]", "", value) if isinstance(value, str) else value


class HostApplication(BaseModel):
    """Field names and choices match public.host_profiles (AB#283)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    full_name: str = Field(min_length=1, max_length=120)
    phone: Annotated[str, Field(min_length=1, pattern=r"^\+?[0-9]{7,15}$"), BeforeValidator(_without_separators)]
    city: str = Field(min_length=1, max_length=100)
    neighborhood: str = Field(default="", max_length=100)
    children_count: StrictInt = Field(ge=0, le=20)
    english_level: EnglishLevel
    capacity: StrictInt = Field(ge=1, le=20)
    allowed_meals: Annotated[
        list[Meal],
        Field(min_length=1),
        AfterValidator(lambda meals: list(dict.fromkeys(meals))),
    ]
    kashrut_level: Kashrut
    sleeping: StrictBool
    about: str = Field(default="", max_length=1000)


_MESSAGES = {
    "missing": "שדה חובה",
    "string_too_short": "שדה חובה",
    "string_too_long": "אפשר להזין עד {max_length} תווים",
    "string_pattern_mismatch": "יש להזין מספר טלפון תקין",
    "literal_error": "יש לבחור ערך מהרשימה",
    "too_short": "יש לבחור לפחות סעודה אחת",
    "extra_forbidden": "שדה לא מוכר",
}
# For these fields every invalid value has the same explanation.
_FIELD_MESSAGES = {
    "children_count": "יש להזין מספר שלם בין 0 ל-20",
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
