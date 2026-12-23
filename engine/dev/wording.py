"""A wording-tolerant comparison on top of bench.normalize (benchmark and training only, never the product).

bench.normalize is the official scorer (fh3's). It treats a few pairs of phrases that mean the same thing as
different. This layer adds ONLY these equivalences, applied the same way to labels and to every method:
  "left/right parenthesis" = "open/close parenthesis"
  "seven and one over two" = "seven one over two"        (the word "and" is dropped; it only joins mixed numbers)
  any ordinal fraction ("three twelfths", "one hundredth") = "<top> over <bottom>"
  "is less than" = "less than" (same for greater than, and "or equal to")
  "x to power of two end power" = "x to power of two"    (only when the exponent is ONE word)
  "f of x" = "f open parenthesis x close parenthesis"    (only for f, g, h followed by one word)
  "dot" = "multiplied by"                                (the raised dot between two numbers or fractions)
  "... to power of one over three end power" = the same without the last "end power" (nothing follows it)
It never drops "end root" or an "end power" with words after it, since those change which marks belong together.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

from engine.speech import ORDINAL_WORDS, number_words

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bench.normalize import normalize_speech  # noqa: E402

_ORD = re.compile(r"\b(" + "|".join(sorted(ORDINAL_WORDS, key=len, reverse=True)) + r")\b")


def tolerant(speech: str) -> str:
    text = normalize_speech(speech)
    text = re.sub(r"\bleft parenthesis\b", "open parenthesis", text)
    text = re.sub(r"\bright parenthesis\b", "close parenthesis", text)
    text = re.sub(r"\band\b", " ", text)
    text = re.sub(r"\bis (less|greater) than\b", r"\1 than", text)
    text = re.sub(r"\bto power of (\w+) end power\b", r"to power of \1", text)
    text = re.sub(r"\b([fgh]) open parenthesis (\w+) close parenthesis\b", r"\1 of \2", text)
    text = re.sub(r"\bdot\b", "times", text)
    text = _ORD.sub(lambda m: "over " + number_words(str(ORDINAL_WORDS[m[1]][0])), text)
    return re.sub(r"\bto power of (\w+) over (\w+) end power$", r"to power of \1 over \2", " ".join(text.split()))
