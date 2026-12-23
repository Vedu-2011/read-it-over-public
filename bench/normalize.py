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
    text = re.sub(r"\b(one|two|three|four|five|six|seven|eight|nine|ten)\s+"
                  r"(half|halves|thirds|fourths|fifths|sixths|sevenths|eighths|ninths|tenths)\b",
                  lambda m: m[1] + " over " + {
                      "half": "two", "halves": "two", "thirds": "three", "fourths": "four",
                      "fifths": "five", "sixths": "six", "sevenths": "seven", "eighths": "eight",
                      "ninths": "nine", "tenths": "ten",
                  }[m[2]], text)
    return " ".join(text.split())
