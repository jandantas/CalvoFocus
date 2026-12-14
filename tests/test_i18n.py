"""Unit tests for 5-language i18n completeness and fallback."""

from __future__ import annotations

import unittest

from src.core.i18n import SUPPORTED_LANGUAGES, TRANSLATIONS, normalize_language, tr


class TestI18n(unittest.TestCase):
    def test_all_languages_have_identical_non_empty_keys(self) -> None:
        self.assertEqual(set(SUPPORTED_LANGUAGES.keys()), {"pt", "en", "es", "zh", "hi"})
        base_keys = set(TRANSLATIONS["pt"].keys())
        self.assertGreater(len(base_keys), 40)

        for lang in SUPPORTED_LANGUAGES:
            lang_table = TRANSLATIONS[lang]
            self.assertEqual(
                set(lang_table.keys()),
                base_keys,
                f"Language '{lang}' key mismatch",
            )
            for key, value in lang_table.items():
                self.assertTrue(
                    isinstance(value, str) and value.strip() != "",
                    f"Empty translation for {lang}.{key}",
                )

    def test_normalize_and_fallback(self) -> None:
        self.assertEqual(normalize_language("unknown"), "pt")
        self.assertEqual(normalize_language("zh"), "zh")
        self.assertEqual(tr("hi", "tab_monitor"), TRANSLATIONS["hi"]["tab_monitor"])
        self.assertEqual(tr("xx", "tab_monitor"), TRANSLATIONS["pt"]["tab_monitor"])
