import unittest
from types import SimpleNamespace
from forms import field_value

class FieldTests(unittest.TestCase):
    def test_mapping(self):
        args = SimpleNamespace(email='test@example.com', phone='2025550142', zip='60601')
        for label, expected in [('First Name','Test'),('Last Name','Lead'),('Full Name','Test Lead'),('email',args.email),('telephone',args.phone),('postal code',args.zip),('password',None)]:
            with self.subTest(label=label):
                self.assertEqual(field_value(label,args),expected)
