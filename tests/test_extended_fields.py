import unittest
from types import SimpleNamespace
from forms import field_value


class ExtendedFieldsTests(unittest.TestCase):
    def setUp(self):
        self.args = SimpleNamespace(
            first_name="Test",
            last_name="Lead",
            email="test@example.com",
            phone="2025550147",
            zip="60607",
            address="100 Test Street",
            city="Chicago",
            state="IL",
            country="United States",
            subject="Vehicle availability"
        )

    def test_aliases(self):
        cases = {
            "first_name": "Test",
            "last-name": "Lead",
            "full_name": "Test Lead",
            "mobile_phone": "2025550147",
            "postal_code": "60607",
            "street_address": "100 Test Street",
            "city": "Chicago",
            "state": "IL",
            "country": "United States",
            "subject": "Vehicle availability"
        }
        for field, expected in cases.items():
            with self.subTest(field=field):
                self.assertEqual(
                    field_value(field, self.args), expected
                )

    def test_sensitive_fields(self):
        for field in [
            "password", "credit card", "captcha",
            "signature", "marketing consent", "ssn"
        ]:
            with self.subTest(field=field):
                self.assertIsNone(field_value(field, self.args))

    def test_missing_optional_values(self):
        self.assertIsNone(field_value("company", self.args))
        self.assertIsNone(field_value("middle name", self.args))
