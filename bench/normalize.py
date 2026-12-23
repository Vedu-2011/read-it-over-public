"""Normalize spoken math for exact-match scoring."""

import re
import unicodedata

_SMALL = (
    "zero one two three four five six seven eight nine ten eleven twelve "
    "thirteen fourteen fifteen sixteen seventeen eighteen nineteen"
).split()
_TENS = "zero ten twenty thirty forty fifty sixty seventy eighty ninety".split()
_SCALES = ("", "thousand", "million", "billion", "trillion", "quadrillion", "quintillion")
_SIGNS = str.maketrans({
    "−": " minus ", "-": " minus ", "+": " plus ", "±": " plus or minus ",
    "×": " times ", "·": " times ", "*": " times ", "÷": " divided by ",
    "/": " over ", "⁄": " over ", "∕": " over ", "=": " equals ",
    "≠": " does not equal ", "<": " less than ", ">": " greater than ",
    "≤": " less than or equal to ", "≥": " greater than or equal to ",
    "%": " percent ", "√": " square root of ", "(": " open parenthesis ",
    ")": " close parenthesis ",
})
_NUMBER = re.compile(r"\d+(?:\.\d+)?|(?<!\w)\.\d+")
_SUPERSCRIPT = re.compile(r"[⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺]+")
_GROUPED = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{3})+(?!\d|,\d{3})")
_WORD = re.compile(r"[^\W_]+", re.UNICODE)


def _under_thousand(value: int) -> list[str]:
    words = []
    if value >= 100:
        hundreds, value = divmod(value, 100)
        words.extend((_SMALL[hundreds], "hundred"))
    if value >= 20:
        tens, value = divmod(value, 10)
        words.append(_TENS[tens])
    if value or not words:
        words.append(_SMALL[value])
    return words


def _number(match: re.Match[str]) -> str:
    whole, point, decimal = match[0].partition(".")
    digits = whole.lstrip("0") or "0"
    if (len(whole) > 1 and whole.startswith("0")) or len(digits) > 3 * len(_SCALES):
        words = [_SMALL[int(digit)] for digit in whole]
    else:
        value = int(digits)
        groups = []
        for scale in _SCALES:
            value, group = divmod(value, 1000)
            if group:
                groups.append(_under_thousand(group) + ([scale] if scale else []))
            if not value:
                break
        words = [word for group in reversed(groups) for word in group] or ["zero"]
    if point:
        words.extend(("point", *(_SMALL[int(digit)] for digit in decimal)))
    return " " + " ".join(words) + " "


_BOTTOMS = {
    "half": 2, "halves": 2, "third": 3, "thirds": 3, "fourth": 4, "fourths": 4,
    "quarter": 4, "quarters": 4, "fifth": 5, "fifths": 5, "sixth": 6, "sixths": 6,
    "seventh": 7, "sevenths": 7, "eighth": 8, "eighths": 8, "ninth": 9, "ninths": 9,
    "tenth": 10, "tenths": 10, "eleventh": 11, "elevenths": 11, "twelfth": 12,
    "twelfths": 12, "thirteenth": 13, "thirteenths": 13, "fourteenth": 14,
    "fourteenths": 14, "fifteenth": 15, "fifteenths": 15, "sixteenth": 16,
    "sixteenths": 16, "seventeenth": 17, "seventeenths": 17, "eighteenth": 18,
    "eighteenths": 18, "nineteenth": 19, "nineteenths": 19, "twentieth": 20,
    "twentieths": 20, "hundredth": 100, "hundredths": 100,
}
_DIGIT_WORDS = "one|two|three|four|five|six|seven|eight|nine"
_TOP_WORDS = (
    rf"(?:(?:{_DIGIT_WORDS}) hundred (?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)"
    rf"(?: (?:{_DIGIT_WORDS}))?|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen"
    rf"|eighteen|nineteen|(?:{_DIGIT_WORDS}))?"
    rf"|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?: (?:{_DIGIT_WORDS}))?"
    rf"|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen"
    rf"|{_DIGIT_WORDS})"
)
_ORDINAL_FRACTION = re.compile(
    rf"(?<![a-z])({_TOP_WORDS}) ({'|'.join(sorted(_BOTTOMS, key=len, reverse=True))})(?![a-z])")


def _ordinal_fraction(match: re.Match[str]) -> str:
    """Read 'five twelfths' as 'five over twelve'.

    Singular ordinals ("one third", "one half") only follow "one" and plural ones
    only follow other tops, so "the twenty fifth term" is never read as 20/5.
    """
    top, bottom = match[1], match[2]
    plural = bottom.endswith("s") or bottom == "halves"
    if plural == (top == "one"):
        return match[0]
    return f"{top} over {_number(_NUMBER.match(str(_BOTTOMS[bottom])))[1:-1]}"


def normalize_speech(speech: str) -> str:
    """Convert equivalent math speech to lowercase words without guessing layout."""
    text = _SUPERSCRIPT.sub(lambda m: "^" + unicodedata.normalize("NFKC", m[0]), speech)
    text = unicodedata.normalize("NFKC", text).casefold()
    text = _GROUPED.sub(lambda m: m[0].replace(",", ""), text)
    text = re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text)
    text = text.replace("^", " to the power of ").translate(_SIGNS)
    text = re.sub(r"\b(?:begin|end)\s+(?:the\s+)?fraction\b", " ", text)
    text = _NUMBER.sub(_number, text)
    text = " ".join(_WORD.findall(text))
    text = re.sub(r"\bthe\b", " ", text)
    text = re.sub(r"\bmultiplied\s+by\b", "times", text)
    text = re.sub(r"\b(?:raised\s+)?to\s+(?:the\s+)?power(?:\s+of)?\b", "to power of", text)
    text = re.sub(r"\b(?:raised\s+)?to\s+(?:the\s+)?(second|third)\s+power\b",
                  lambda m: "to power of " + {"second": "two", "third": "three"}[m[1]], text)
    text = re.sub(r"\b(squared|cubed)\b",
                  lambda m: "to power of " + ("three" if m[0] == "cubed" else "two"), text)
    text = _ORDINAL_FRACTION.sub(_ordinal_fraction, text)
    return " ".join(text.split())
