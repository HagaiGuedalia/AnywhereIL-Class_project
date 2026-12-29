import unittest

from pydantic import ValidationError

from host_applications import HostApplication, field_errors

VALID = {
    "full_name": "משפחת לוי",
    "phone": "0501234567",
    "city": "בית שמש",
    "neighborhood": "שיינפלד",
    "address": "רחוב הדוגמה 5",
    "capacity": 3,
    "allowed_meals": ["friday_dinner", "saturday_lunch"],
    "kashrut_level": "kosher",
    "sleeping": True,
    "about_family": "אוהבים לארח סטודנטים ועולים חדשים.",
}
OPTIONAL = {"neighborhood", "address", "about_family"}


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

    def test_optional_fields_left_empty_are_saved_as_null(self):
        required = {key: value for key, value in VALID.items() if key not in OPTIONAL}
        self.assertEqual(HostApplication.model_validate(required).model_dump(), {**required, **dict.fromkeys(OPTIONAL)})
        for value in ("", "   ", None):
            with self.subTest(value=value):
                application = HostApplication.model_validate({**required, **dict.fromkeys(OPTIONAL, value)})
                self.assertEqual(application.model_dump(), {**required, **dict.fromkeys(OPTIONAL)})

    def test_blank_required_text_is_reported_as_missing(self):
        for field in ("full_name", "phone", "city"):
            for value in ("", "   "):
                with self.subTest(field=field, value=value):
                    self.assertEqual(errors_for(**{field: value}), {field: "שדה חובה"})

    def test_surrounding_spaces_are_removed(self):
        application = HostApplication.model_validate({**VALID, "full_name": "  משפחת לוי  "})
        self.assertEqual(application.model_dump().get("full_name"), "משפחת לוי")

    def test_text_length_limits(self):
        for field, limit in {"full_name": 120, "neighborhood": 120, "address": 300, "about_family": 2000}.items():
            with self.subTest(field=field):
                self.assertEqual(errors_for(**{field: "א" * limit}), {})
                self.assertEqual(errors_for(**{field: "א" * (limit + 1)}), {field: f"אפשר להזין עד {limit} תווים"})

    def test_city_must_be_an_official_locality(self):
        for value in ("תל אביב - יפו", " ירושלים "):
            with self.subTest(value=value):
                self.assertEqual(errors_for(city=value), {})
        for value in ("עיר שלא קיימת", "תל אביב", "א" * 101):
            with self.subTest(value=value):
                self.assertEqual(errors_for(city=value), {"city": "יש לבחור עיר או יישוב מהרשימה"})

    def test_number_limits(self):
        for value in (1, 20):
            with self.subTest(value=value):
                self.assertEqual(errors_for(capacity=value), {})
        for value in (0, 21, 2.5, "הרבה", True, None):
            with self.subTest(value=value):
                self.assertEqual(errors_for(capacity=value), {"capacity": "יש להזין מספר שלם בין 1 ל-20"})

    def test_phone_is_saved_without_separators(self):
        for typed, saved in (("050-123 4567", "0501234567"), ("+972 (50) 123-4567", "+972501234567")):
            with self.subTest(typed=typed):
                self.assertEqual(HostApplication.model_validate({**VALID, "phone": typed}).phone, saved)

    def test_invalid_phone_is_rejected(self):
        for value in ("123456", "1" * 16, "050-abc-4567", "050+1234567"):
            with self.subTest(value=value):
                self.assertEqual(errors_for(phone=value), {"phone": "יש להזין מספר טלפון תקין"})

    def test_choices_outside_the_list_are_rejected(self):
        for field, value in (("kashrut_level", "vegan"), ("allowed_meals", ["breakfast"])):
            with self.subTest(field=field):
                self.assertEqual(errors_for(**{field: value}), {field: "יש לבחור ערך מהרשימה"})

    def test_meals_can_be_empty_only_with_a_sleeping_place(self):
        message = "יש לבחור לפחות סעודה אחת, אלא אם יש מקום לינה"
        self.assertEqual(errors_for(allowed_meals=[], sleeping=True), {})
        self.assertEqual(errors_for(allowed_meals=[], sleeping=False), {"allowed_meals": message})
        self.assertEqual(
            errors_for(allowed_meals=[], sleeping=None, city=""),
            {"allowed_meals": message, "sleeping": "יש לבחור כן או לא", "city": "שדה חובה"},
        )

    def test_repeated_meal_is_kept_once(self):
        application = HostApplication.model_validate({**VALID, "allowed_meals": ["saturday_lunch", "saturday_lunch"]})
        self.assertEqual(application.model_dump().get("allowed_meals"), ["saturday_lunch"])

    def test_sleeping_place_must_be_yes_or_no(self):
        for value in ("maybe", 1, None):
            with self.subTest(value=value):
                self.assertEqual(errors_for(sleeping=value), {"sleeping": "יש לבחור כן או לא"})

    def test_applicant_cannot_set_fields_that_are_not_in_the_form(self):
        for field, value in (("status", "approved"), ("role", "host"), ("observance", "dati_leumi"), ("children_count", 4), ("english_level", "fluent")):
            with self.subTest(field=field):
                self.assertEqual(errors_for(**{field: value}), {field: "שדה לא מוכר"})

    def test_all_invalid_fields_are_reported_together(self):
        self.assertEqual(errors_for(city="", capacity=0).keys(), {"city", "capacity"})

    def test_messages_do_not_repeat_what_was_typed(self):
        errors = errors_for(kashrut_level="private text")
        self.assertIn("kashrut_level", errors)
        self.assertNotIn("private text", str(errors))


if __name__ == "__main__":
    unittest.main()
