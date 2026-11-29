import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from base62 import decode, encode


class Base62Tests(unittest.TestCase):
    def test_encode_zero_and_alphabet_boundaries(self):
        self.assertEqual(encode(0), "0")
        self.assertEqual(encode(9), "9")
        self.assertEqual(encode(10), "a")
        self.assertEqual(encode(35), "z")
        self.assertEqual(encode(36), "A")
        self.assertEqual(encode(61), "Z")
        self.assertEqual(encode(62), "10")

    def test_decode_alphabet_boundaries(self):
        self.assertEqual(decode("0"), 0)
        self.assertEqual(decode("9"), 9)
        self.assertEqual(decode("a"), 10)
        self.assertEqual(decode("z"), 35)
        self.assertEqual(decode("A"), 36)
        self.assertEqual(decode("Z"), 61)
        self.assertEqual(decode("10"), 62)

    def test_round_trip_large_integers(self):
        for value in (0, 1, 61, 62, 123456789, 2**256):
            with self.subTest(value=value):
                self.assertEqual(decode(encode(value)), value)

    def test_rejects_negative_integer(self):
        with self.assertRaises(ValueError):
            encode(-1)

    def test_rejects_empty_or_invalid_string(self):
        for value in ("", "abc!"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    decode(value)


if __name__ == "__main__":
    unittest.main()
