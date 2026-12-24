import unittest

from website.controllers.helpers.id_helpers import parse_int_id, parse_cursor_id


OVERFLOW_ID = "99999999999999999999999"


class IdHelpersTests(unittest.TestCase):
    def test_parse_int_id_valid(self):
        self.assertEqual(parse_int_id("42"), 42)
        self.assertEqual(parse_int_id("0"), 0)

    def test_parse_int_id_rejects_non_numeric(self):
        self.assertIsNone(parse_int_id("nope"))
        self.assertIsNone(parse_int_id(None))
        self.assertIsNone(parse_int_id("12.3"))

    def test_parse_int_id_rejects_overflow(self):
        self.assertIsNone(parse_int_id(OVERFLOW_ID))

    def test_parse_cursor_id_valid(self):
        self.assertEqual(parse_cursor_id("7"), 7)

    def test_parse_cursor_id_rejects_non_numeric(self):
        with self.assertRaises(ValueError):
            parse_cursor_id("abc")
