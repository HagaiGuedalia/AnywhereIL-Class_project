"""Validation rules for a family's application to become hosts (AB#221)."""

from pydantic import BaseModel, ValidationError


class HostApplication(BaseModel):
    pass


def field_errors(error: ValidationError) -> dict[str, str]:
    return {}
