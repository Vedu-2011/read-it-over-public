import unittest

from bench.normalize import normalize_speech


class NormalizeSpeechTests(unittest.TestCase):
    def test_fraction(self):
        self.assertEqual(normalize_speech("The Begin Fraction, 7/4, End Fraction!"),
                         "seven over four")
        self.assertEqual(normalize_speech("one-half"), "one over two")
        self.assertEqual(normalize_speech("two thirds"), "two over three")

    def test_equation(self):
        self.assertEqual(normalize_speech("48 divided by 6 equals N"),
                         "forty eight divided by six equals n")
        self.assertEqual(normalize_speech("4 × x = 8"), normalize_speech("4 multiplied by x equals 8"))

    def test_powers(self):
        for left, right in (("x²", "x squared"), ("x^3", "x cubed"),
                            ("x raised to the third power", "x to the power of 3")):
            with self.subTest(left=left):
                self.assertEqual(normalize_speech(left), normalize_speech(right))
        self.assertNotEqual(normalize_speech("x squared"), normalize_speech("x cubed"))

    def test_numbers_and_punctuation(self):
        self.assertEqual(normalize_speech("1,204 + .05"), "one thousand two hundred four plus zero point zero five")
        self.assertEqual(normalize_speech("4,5"), "four five")
        self.assertEqual(normalize_speech("5.0 − 03"), "five point zero minus zero three")
        self.assertEqual(normalize_speech("1,000.02"), "one thousand point zero two")

    def test_spoken_style_ordinals(self):
        pairs = [("five twelfths", "5/12"), ("four fourths", "four over four"),
                 ("one half", "1/2"), ("two halves", "2/2"), ("three fourths", "3/4"),
                 ("seven twentieths", "7/20"), ("one eighth", "one over eight"),
                 ("twenty one hundredths", "21/100"), ("one hundredth", "1/100"),
                 ("two and three fourths", "2 and 3/4"),
                 ("one hundred twelve fifths", "112/5"), ("three quarters", "3/4")]
        for spoken, plain in pairs:
            with self.subTest(spoken=spoken):
                self.assertEqual(normalize_speech(spoken), normalize_speech(plain))

    def test_ordinals_never_join_different_values(self):
        for left, right in (("five twelfths", "five twentieths"), ("three fourths", "four thirds"),
                            ("one half", "one third"), ("two and three fourths", "three and two fourths"),
                            ("twenty one hundredths", "twelve hundredths"),
                            ("two over one", "two halves"), ("x over four", "x fourths")):
            with self.subTest(left=left):
                self.assertNotEqual(normalize_speech(left), normalize_speech(right))

    def test_ordinal_words_outside_fractions_are_left_alone(self):
        self.assertEqual(normalize_speech("the twenty fifth term"), "twenty fifth term")
        self.assertEqual(normalize_speech("one second"), "one second")
        self.assertEqual(normalize_speech("one halves"), "one halves")

    def test_idempotence(self):
        canonical = normalize_speech("2 and 1/3, the square root of 4, x²")
        self.assertEqual(normalize_speech(canonical), canonical)
        self.assertEqual(normalize_speech(""), "")

    def test_order_and_signs_remain_significant(self):
        self.assertNotEqual(normalize_speech("2/3"), normalize_speech("3/2"))
        self.assertNotEqual(normalize_speech("−4"), normalize_speech("4"))
        self.assertNotEqual(normalize_speech("4 < 5"), normalize_speech("4 ≤ 5"))
