"""Tests for translations and mixed Hebrew/English text order."""

import re
import unittest

from core.i18n import STRINGS, get_language, set_language, visual


class VisualOrderTest(unittest.TestCase):
    def setUp(self) -> None:
        self.addCleanup(set_language, get_language())

    def test_hebrew_name_in_english_line(self):
        set_language("en")
        self.assertEqual(visual("CONTINUE: דנה כהן · LEVEL 3"), "CONTINUE: ןהכ הנד · LEVEL 3")

    def test_hebrew_line_unchanged(self):
        set_language("he")
        self.assertEqual(visual("שלב 3"), "3 בלש")

    def test_same_keys_and_placeholders_in_both_languages(self):
        self.assertEqual(STRINGS["en"].keys(), STRINGS["he"].keys())
        for key, text in STRINGS["en"].items():
            with self.subTest(key=key):
                self.assertEqual(set(re.findall(r"{\w+}", text)), set(re.findall(r"{\w+}", STRINGS["he"][key])))

    def test_hebrew_name_with_geresh_or_number_in_english_line(self):
        set_language("en")
        self.assertEqual(visual("ג'ורג' · Level 3"), "'גרו'ג · Level 3")
        self.assertEqual(visual("דנה 12 · Level 3"), "12 הנד · Level 3")

    def test_english_name_with_apostrophe_in_hebrew_line(self):
        set_language("he")
        self.assertEqual(visual("O'Brien · שלב 3"), "3 בלש · O'Brien")


if __name__ == "__main__":
    unittest.main()
