import unittest

from pydantic import ValidationError

from host_applications import HostApplication, field_errors

VALID = {
    "family_name": "משפחת לוי",
    "city": "בית שמש",
    "neighborhood": "שיינפלד",
    "children_count": 4,
    "observance": "dati_leumi",
    "english_level": "fluent",
    "max_guests": 3,
    "meals_offered": ["friday_dinner", "shabbat_lunch"],
    "can_sleep": True,
    "about": "אוהבים לארח סטודנטים ועולים חדשים.",
}
OPTIONAL = {"neighborhood", "about"}


def errors_for(**changes):
    """Return the field errors for a valid application with some values changed."""
    try:
        HostApplication.model_validate({**VALID, **changes})
    except ValidationError as error:
        return field_errors(error)
    return {}


class HostApplicationTests(unittest.TestCase):
    def test_valid_application_keeps_all_details(self):
        self.assertEqual(HostApplication.model_validate(VALID).model_dump(), VALID)

    def test_each_required_field_is_reported_when_missing(self):
        for field in VALID.keys() - OPTIONAL:
            with self.subTest(field=field):
                data = {key: value for key, value in VALID.items() if key != field}
                with self.assertRaises(ValidationError) as caught:
                    HostApplication.model_validate(data)
                self.assertEqual(field_errors(caught.exception), {field: "שדה חובה"})

    def test_optional_fields_default_to_empty_text(self):
        data = {key: value for key, value in VALID.items() if key not in OPTIONAL}
        application = HostApplication.model_validate(data).model_dump()
        self.assertEqual({key: application.get(key) for key in OPTIONAL}, {"neighborhood": "", "about": ""})

    def test_blank_required_text_is_reported_as_missing(self):
        for field in ("family_name", "city"):
            for value in ("", "   "):
                with self.subTest(field=field, value=value):
                    self.assertEqual(errors_for(**{field: value}), {field: "שדה חובה"})

    def test_surrounding_spaces_are_removed(self):
        application = HostApplication.model_validate({**VALID, "family_name": "  משפחת לוי  "})
        self.assertEqual(application.model_dump().get("family_name"), "משפחת לוי")

    def test_text_length_limits(self):
        for field, limit in {"family_name": 100, "city": 100, "neighborhood": 100, "about": 1000}.items():
            with self.subTest(field=field):
                self.assertEqual(errors_for(**{field: "א" * limit}), {})
                self.assertEqual(errors_for(**{field: "א" * (limit + 1)}), {field: f"אפשר להזין עד {limit} תווים"})

    def test_number_limits(self):
        for field, low, high in (("children_count", 0, 20), ("max_guests", 1, 20)):
            message = f"יש להזין מספר שלם בין {low} ל-{high}"
            for value in (low, high):
                with self.subTest(field=field, value=value):
                    self.assertEqual(errors_for(**{field: value}), {})
            for value in (low - 1, high + 1, 2.5, "הרבה", True, None):
                with self.subTest(field=field, value=value):
                    self.assertEqual(errors_for(**{field: value}), {field: message})

    def test_choices_outside_the_list_are_rejected(self):
        for field, value in (("observance", "other"), ("english_level", "expert"), ("meals_offered", ["breakfast"])):
            with self.subTest(field=field):
                self.assertEqual(errors_for(**{field: value}), {field: "יש לבחור ערך מהרשימה"})

    def test_at_least_one_meal_is_required(self):
        self.assertEqual(errors_for(meals_offered=[]), {"meals_offered": "יש לבחור לפחות סעודה אחת"})

    def test_repeated_meal_is_kept_once(self):
        application = HostApplication.model_validate({**VALID, "meals_offered": ["shabbat_lunch", "shabbat_lunch"]})
        self.assertEqual(application.model_dump().get("meals_offered"), ["shabbat_lunch"])

    def test_sleeping_place_must_be_yes_or_no(self):
        for value in ("maybe", 1, None):
            with self.subTest(value=value):
                self.assertEqual(errors_for(can_sleep=value), {"can_sleep": "יש לבחור כן או לא"})

    def test_applicant_cannot_set_fields_that_are_not_in_the_form(self):
        for field, value in (("status", "approved"), ("role", "host")):
            with self.subTest(field=field):
                self.assertEqual(errors_for(**{field: value}), {field: "שדה לא מוכר"})

    def test_all_invalid_fields_are_reported_together(self):
        self.assertEqual(errors_for(city="", max_guests=0).keys(), {"city", "max_guests"})

    def test_messages_do_not_repeat_what_was_typed(self):
        errors = errors_for(observance="private text")
        self.assertIn("observance", errors)
        self.assertNotIn("private text", str(errors))


if __name__ == "__main__":
    unittest.main()
