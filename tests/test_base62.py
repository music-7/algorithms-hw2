import unittest

from src.base62 import decode, encode


class Base62Tests(unittest.TestCase):
    def test_zero_encodes_as_zero(self):
        self.assertEqual(encode(0), "0")

    def test_values_round_trip_across_digit_boundaries(self):
        for value in (1, 9, 10, 35, 36, 61, 62, 3844, 2**64):
            with self.subTest(value=value):
                self.assertEqual(decode(encode(value)), value)

    def test_decode_uses_documented_alphabet(self):
        self.assertEqual(encode(61), "Z")
        self.assertEqual(decode("Z"), 61)

    def test_encode_rejects_negative_and_non_integer_values(self):
        for value, error in ((-1, ValueError), ("1", TypeError), (True, TypeError)):
            with self.subTest(value=value):
                with self.assertRaises(error):
                    encode(value)

    def test_decode_rejects_empty_and_invalid_codes(self):
        for code in ("", "!", "a "):
            with self.subTest(code=code):
                with self.assertRaises(ValueError):
                    decode(code)

    def test_decode_rejects_non_string_values(self):
        with self.assertRaises(TypeError):
            decode(1)


if __name__ == "__main__":
    unittest.main()
