"""Validation rules for a family's application to become hosts (AB#221)."""

from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StrictBool, StrictInt, ValidationError

Observance = Literal["dati_leumi", "modern_orthodox", "traditional", "charedi", "chabad", "secular"]
EnglishLevel = Literal["native", "fluent", "conversational", "basic"]
Meal = Literal["friday_dinner", "shabbat_lunch", "seuda_shelishit"]


class HostApplication(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    family_name: str = Field(min_length=1, max_length=100)
    city: str = Field(min_length=1, max_length=100)
    neighborhood: str = Field(default="", max_length=100)
    children_count: StrictInt = Field(ge=0, le=20)
    observance: Observance
    english_level: EnglishLevel
    max_guests: StrictInt = Field(ge=1, le=20)
    meals_offered: Annotated[
        list[Meal],
        Field(min_length=1),
        AfterValidator(lambda meals: list(dict.fromkeys(meals))),
    ]
    can_sleep: StrictBool
    about: str = Field(default="", max_length=1000)


_MESSAGES = {
    "missing": "שדה חובה",
    "string_too_short": "שדה חובה",
    "string_too_long": "אפשר להזין עד {max_length} תווים",
    "literal_error": "יש לבחור ערך מהרשימה",
    "too_short": "יש לבחור לפחות סעודה אחת",
    "extra_forbidden": "שדה לא מוכר",
}
# For these fields every invalid value has the same explanation.
_FIELD_MESSAGES = {
    "children_count": "יש להזין מספר שלם בין 0 ל-20",
    "max_guests": "יש להזין מספר שלם בין 1 ל-20",
    "can_sleep": "יש לבחור כן או לא",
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
