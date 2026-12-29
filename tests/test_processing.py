"""Smoke tests for the pure processing helpers (no DB, no Kindle).

Run from the project root:  python -m pytest tests/ -q
(or plain unittest:         python -m unittest discover tests)
"""
import unittest

from importer.processing.author_normalizer import normalize_author
from importer.processing.highlight_validation import is_fragment_quote, is_valid_highlight
from importer.processing.notes import extract_rating_from_note, get_type_and_note


class TestNotes(unittest.TestCase):
    def test_rating_note(self):
        self.assertEqual(get_type_and_note("nota 4.5")[0], -1)

    def test_color_types(self):
        self.assertEqual(get_type_and_note("vermelho importante"), (1, "importante"))
        self.assertEqual(get_type_and_note("amarelo"), (2, ""))
        self.assertEqual(get_type_and_note("azul hahaha"), (4, "hahaha"))
        self.assertEqual(get_type_and_note("azul serio"), (6, "serio"))

    def test_unknown_note(self):
        self.assertEqual(get_type_and_note("qualquer coisa"), (0, ""))

    def test_extract_rating(self):
        self.assertEqual(extract_rating_from_note("nota 4.5"), 4.5)
        self.assertIsNone(extract_rating_from_note("sem numero"))
        self.assertIsNone(extract_rating_from_note("nota 9"))


class TestAuthorNormalizer(unittest.TestCase):
    def test_aliases(self):
        self.assertEqual(normalize_author("Fiódor Dostoiévski"), "Fyodor Dostoevsky")
        self.assertEqual(normalize_author("tolstoy"), "Leo Tolstoy")


class TestHighlightValidation(unittest.TestCase):
    def test_fragment(self):
        self.assertTrue(is_fragment_quote("and then he left"))
        self.assertTrue(is_fragment_quote("curta"))
        self.assertFalse(is_fragment_quote("Uma frase completa e longa o bastante."))

    def test_valid_highlight(self):
        self.assertFalse(is_valid_highlight("   ", 2))
        self.assertTrue(is_valid_highlight("Uma frase completa e longa o bastante.", 2))


if __name__ == "__main__":
    unittest.main()
