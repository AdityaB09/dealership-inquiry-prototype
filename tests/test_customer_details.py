import unittest
from types import SimpleNamespace
from forms import field_value


class CustomerDetailsTests(unittest.TestCase):
    def setUp(self):
        self.args = SimpleNamespace(
            first_name="Sample",
            last_name="Customer",
            email="sample@example.com",
            phone="2025550199",
            zip="60601",
            message="Fixture inquiry"
        )

    def test_first_name(self):
        self.assertEqual(
            field_value("first name", self.args), "Sample"
        )

    def test_last_name(self):
        self.assertEqual(
            field_value("last name", self.args), "Customer"
        )

    def test_full_name(self):
        self.assertEqual(
            field_value("full name", self.args), "Sample Customer"
        )

    def test_email(self):
        self.assertEqual(
            field_value("email", self.args), self.args.email
        )

    def test_phone(self):
        self.assertEqual(
            field_value("telephone", self.args), self.args.phone
        )

    def test_message(self):
        self.assertEqual(
            field_value("message", self.args), self.args.message
        )
