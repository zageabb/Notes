import unittest

from notes_app.inline_math import INLINE_RE


class InlineMathSyntaxTests(unittest.TestCase):
    def test_explicit_delimiters_and_escaped_tex(self):
        value = r"Prose \(\frac{V}{I}=R\) and \(P=VI\)."
        self.assertEqual([m.group("tex") for m in INLINE_RE.finditer(value)], [r"\frac{V}{I}=R", "P=VI"])
        self.assertEqual(INLINE_RE.search(r"\(a\\b\)").group("tex"), r"a\\b")

    def test_currency_unclosed_multiline_and_escaped_opening(self):
        for value in ("$12 and $30", r"\(unclosed", "\\(a\nb\\)", r"\\(literal\)", r"\(\)", r"\(a\\)"):
            with self.subTest(value=value):
                self.assertIsNone(INLINE_RE.search(value))

    def test_bounded_source(self):
        self.assertIsNotNone(INLINE_RE.fullmatch(r"\(" + "x" * 10_000 + r"\)"))
        self.assertIsNone(INLINE_RE.fullmatch(r"\(" + "x" * 10_001 + r"\)"))
