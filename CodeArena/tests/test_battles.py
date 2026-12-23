import unittest
from services.battle_service import room_code

class BattleBasicsTests(unittest.TestCase):
    def test_room_codes_are_eight_uppercase_alphanumeric_characters(self):
        for _ in range(20):
            code=room_code()
            self.assertEqual(len(code),8)
            self.assertTrue(code.isupper())
            self.assertTrue(code.isalnum())

