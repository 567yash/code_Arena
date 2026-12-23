import unittest
from services.auth_service import validate_registration

class RegistrationValidationTests(unittest.TestCase):
    def test_valid_account(self):
        self.assertEqual(validate_registration('Ada Lovelace','ada_1','ada@example.com','a-long-pass-123','a-long-pass-123'),{})
    def test_invalid_fields_are_reported(self):
        errors=validate_registration('A','bad username','no-at','short','different')
        self.assertEqual(set(errors),{'full_name','username','email','password','confirm_password'})

