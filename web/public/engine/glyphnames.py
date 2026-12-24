"""Glyph names -> Unicode (a subset of the Adobe Glyph List) and the standard simple-font encodings.

Only standard names are mapped. Made-up names such as /g12 return None: the engine never guesses.
"""
from __future__ import annotations

import re
import string

_DIGITS = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]

_NAMED = {
    "space": " ", "exclam": "!", "quotedbl": '"', "numbersign": "#", "dollar": "$", "percent": "%",
    "ampersand": "&", "quotesingle": "'", "quoteright": "\u2019", "quoteleft": "\u2018",
    "parenleft": "(", "parenright": ")", "asterisk": "*", "plus": "+", "comma": ",", "hyphen": "-",
    "period": ".", "slash": "/", "colon": ":", "semicolon": ";", "less": "<", "equal": "=", "greater": ">",
    "question": "?", "at": "@", "bracketleft": "[", "backslash": "\\", "bracketright": "]",
    "asciicircum": "^", "underscore": "_", "grave": "`", "braceleft": "{", "bar": "|", "braceright": "}",
    "asciitilde": "~", "minus": "\u2212", "multiply": "\u00d7", "divide": "\u00f7", "plusminus": "\u00b1",
    "fraction": "\u2044", "radical": "\u221a", "degree": "\u00b0", "periodcentered": "\u00b7",
    "bullet": "\u2022", "endash": "\u2013", "emdash": "\u2014", "quotedblleft": "\u201c",
    "quotedblright": "\u201d", "onehalf": "\u00bd", "onequarter": "\u00bc", "threequarters": "\u00be",
    "onesuperior": "\u00b9", "twosuperior": "\u00b2", "threesuperior": "\u00b3", "infinity": "\u221e",
    "notequal": "\u2260", "lessequal": "\u2264", "greaterequal": "\u2265", "approxequal": "\u2248",
    "pi": "\u03c0", "mu": "\u03bc", "Delta": "\u2206", "Omega": "\u2126", "summation": "\u2211",
    "integral": "\u222b", "partialdiff": "\u2202", "angle": "\u2220", "logicalnot": "\u00ac",
    "cent": "\u00a2", "sterling": "\u00a3", "section": "\u00a7", "paragraph": "\u00b6",
    "ellipsis": "\u2026", "dagger": "\u2020", "daggerdbl": "\u2021", "nbspace": "\u00a0",
    "uni00A0": "\u00a0", "copyright": "\u00a9", "registered": "\u00ae", "trademark": "\u2122",
    "arrowright": "\u2192", "arrowleft": "\u2190", "arrowup": "\u2191", "arrowdown": "\u2193",
    # Greek and the names TeX's math fonts use (Adobe Glyph List)
    "alpha": "\u03b1", "beta": "\u03b2", "gamma": "\u03b3", "delta": "\u03b4", "epsilon": "\u03b5", "zeta": "\u03b6",
    "eta": "\u03b7", "theta": "\u03b8", "iota": "\u03b9", "kappa": "\u03ba", "lambda": "\u03bb", "nu": "\u03bd",
    "xi": "\u03be", "rho": "\u03c1", "sigma": "\u03c3", "tau": "\u03c4", "upsilon": "\u03c5", "phi": "\u03c6",
    "chi": "\u03c7", "psi": "\u03c8", "omega": "\u03c9", "Gamma": "\u0393", "Theta": "\u0398", "Lambda": "\u039b",
    "Xi": "\u039e", "Pi": "\u03a0", "Sigma": "\u03a3", "Phi": "\u03a6", "Psi": "\u03a8", "lscript": "l",
    "element": "\u2208", "union": "\u222a", "intersection": "\u2229", "emptyset": "\u2205", "similar": "\u223c",
    "congruent": "\u2245", "perpendicular": "\u22a5", "asteriskmath": "\u2217", "minusplus": "\u2213",
    "arrowdblright": "\u21d2", "arrowboth": "\u2194", "proportional": "\u221d", "equivalence": "\u2261",
    "openbullet": "\u25e6", "minute": "\u2032", "second": "\u2033",
    "dotlessi": "\u0131", "fi": "fi", "fl": "fl", "ff": "ff", "ffi": "ffi", "ffl": "ffl",
}


# Name endings that move or shrink the glyph: "two.sups" is a small raised 2, so reading it as a plain 2 is wrong.
RAISED_OR_LOWERED = frozenset({"sups", "sup", "superior", "sinf", "subs", "sub", "inferior", "numr", "numerator",
                               "numer", "dnom", "denominator", "denom", "ordn", "superscript", "subscript",
                               "superiors", "inferiors", "inf", "supr", "subr", "sup2", "raised", "lowered", "small",
                               "smcp", "smallcap", "frac"})


def raised_or_lowered(name: str) -> bool:
    return name not in _NAMED and any(part.lower() in RAISED_OR_LOWERED for part in re.split(r"[._]", name)[1:])


def glyph_unicode(name: str) -> str | None:
    """Unicode for a glyph name, or None if the name is not a standard one (or names a raised or lowered form)."""
    if raised_or_lowered(name):
        return None
    base = name if name in _NAMED else name.split(".")[0]
    if base in _NAMED:
        return _NAMED[base]
    if base in _DIGITS:
        return str(_DIGITS.index(base))
    if len(base) == 1 and base in string.ascii_letters:
        return base
    if base.startswith("uni") and len(base) == 7:
        try:
            return chr(int(base[3:], 16))
        except ValueError:
            return None
    if base.startswith("u") and 5 <= len(base) <= 7:
        try:
            return chr(int(base[1:], 16))
        except ValueError:
            return None
    return None


class _NameLookup(dict):
    def get(self, key, default=None):  # type: ignore[override]
        value = glyph_unicode(key)
        return default if value is None else value


GLYPH_NAMES = _NameLookup()


def _codec_encoding(codec: str) -> dict[int, str]:
    table: dict[int, str] = {}
    for code in range(32, 256):
        try:
            ch = bytes([code]).decode(codec)
        except UnicodeDecodeError:
            continue
        if ch.isprintable() or ch == " ":
            table[code] = f"uni{ord(ch):04X}"
    return table


def _standard_encoding() -> dict[int, str]:
    table = {code: f"uni{code:04X}" for code in range(32, 127)}
    table[39] = "quoteright"
    table[96] = "quoteleft"
    return table


def _symbol_encoding() -> dict[int, str]:
    """The Symbol font's own encoding (p is \u03c0, q is \u03b8), from pypdf's copy of Adobe's Symbol.afm."""
    try:
        from pypdf._codecs import _symbol_encoding as table
    except ImportError:          # pypdf moved it: say nothing rather than read p as p
        return {}
    return {code: f"uni{ord(ch):04X}" for code, ch in enumerate(table) if ch != "\u0000" and code >= 32}


SYMBOL_ENCODING = _symbol_encoding()

STANDARD_ENCODINGS: dict[str, dict[int, str]] = {
    "WinAnsiEncoding": _codec_encoding("cp1252"),
    "MacRomanEncoding": _codec_encoding("mac_roman"),
    "StandardEncoding": _standard_encoding(),
}
