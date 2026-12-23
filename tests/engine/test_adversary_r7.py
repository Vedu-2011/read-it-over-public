"""Job 050 step 7, reviewer round 7: an unknown word beside a sum may carry part of the math ("60 = 6 tens" is not "sixty
equals six"), and a font may draw something else than its text map says. Every page here once gave a wrong ok."""
import pytest
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

from .pdfmaker import _stream, cmap, make_pdf
from .test_adversary_ink import speeches
from .test_adversary_r6 import bar, line, ok, t, width
from .test_fontfile import compact, font, old


def spread(*parts, x: float = 72) -> str:
    """Text and gaps (in points) on one line."""
    out = ""
    for p in parts:
        if isinstance(p, str):
            out += t(p, x)
            x += width(p)
        else:
            x += p
    return out


@pytest.mark.parametrize("words", [
    "60 = 6 tens", "0.7 = 7 tenths", "1,000 = 10 hundreds", "50 = 100 percent", "7 - 2 dozen",
    "83 oz = 5 lb 3 oz", "90 min = 1 hour and 30 min", "$1.25 = 1 dollar and 25 cents",
    "17 / 5 = 3, remainder 2", "17 / 5 = 3 (remainder 2)", "17 / 5 = 3 R. 2", "17 / 5 = 3 with 2 left over",
    "7 1/2% x 200 = 15", "3 1/2 ft + 2 ft", "2 1/2x = 5",
    "y = 2 times x", "y = 3 more than x", "x = y over 2", "9 = 3 to the second power", "y = x increased by 3", "8 = 4 doubled",
    "x = 3 or -3", "x = 2, -2", "x = 0, 1, 2", "x = 3, 4, or 5", "x = 1/2, 3",
    "30% off $20 = $14", "4 goes into 12 = 3", "3 bags, 4 each = 12", "two 5s = 10", "Not 3 + 4 = 8", "opposite -3 = 3",
    "3 + 4 -> 7", "m<ABC = 90", "3 . 4 x 5 = 60",
])
def test_words_and_lists_beside_a_sum_are_not_dropped(words):
    assert ok(t(words)) == []


@pytest.mark.parametrize("content", [
    spread("3 +", 18, "4 = 7"), spread("3 +", 48, "4 = 7"), spread("12 -", 12, "4 = 8"),
    spread("7 x", 17, "8 = 56"), spread("2x -", 18, "5 = 3x + 4"), spread("3 + 4", 16, "= 7"), spread("x <", 18, "5 + 2"),
], ids=range(7))
def test_a_sign_far_from_its_number_still_belongs_to_it(content):
    assert ok(content) == []


def test_a_sum_spread_out_evenly_is_read_whole():
    assert ok(spread("12", 14, "-", 14, "4", 14, "=", 14, "8")) == ["twelve minus four equals eight"]


def test_two_measures_added_are_not_read_from_the_second_one():
    assert ok(line(("frac", "1", "2"), " cup + ", ("frac", "1", "4"), " cup")) == []


@pytest.mark.parametrize("content", [
    line(("blank", 8), "4 + 3 = 45"), line("15 + 3", ("blank", 8), " = 47"), line("10 ", ("blank", 14), " 3 = 7"), line(("blank", 14), "x = 6"),
], ids=range(4))
def test_a_short_line_for_a_missing_digit_or_sign_is_a_blank(content):
    assert ok(content) == []


@pytest.mark.parametrize("above,below", [
    ("What is 5 less than", "12 + 3?"), ("x is equal to 3 times", "y + 2 = 14"), ("3 times", "4 + 5 = 27"), ("y = 5", "more than x"),
])
def test_a_sentence_that_goes_on_from_the_line_above(above, below):
    assert ok(t(above, 72, 640) + t(below, 72, 626)) == []


@pytest.mark.parametrize("words,speech", [
    ("The cost is 220 = 11 x 20 times the normal annual cost.", "two hundred twenty equals eleven multiplied by twenty"),
    ("3 + 4 = 7 (True)", "three plus four equals seven"), ("Solve 3x + 7 = 22 for x.", "three x plus seven equals twenty two"),
    ("If 3x + 7 = 22, find x.", "three x plus seven equals twenty two"), ("a. 3 + 4 = 7", "three plus four equals seven"),
])
def test_plain_sentences_are_still_read(words, speech):
    assert speech in ok(t(words))


# Fonts. The page prints one thing and the file's text map or code table says another.
PLAIN = {ord(c): n for c, n in zip("0123456789+=x ", "zero one two three four five six seven eight nine plus equal x space".split())}
SAYS = {c: chr(c) for c in PLAIN}


def page(words: str, build) -> list[str]:
    content = f"BT /F1 12 Tf 72 700 Td ({words}) Tj ET".encode("latin-1")
    return [s for status, s in speeches(make_pdf(content, {"/F1": build})) if status == "ok"]


def test_the_plain_font_is_read():
    assert page("5 + 3 = 8", font(compact(PLAIN), to_unicode=SAYS)) == ["five plus three equals eight"]


@pytest.mark.parametrize("name", ["two.sups", "two.superior", "two.superscript", "two.sinf", "two.inf", "two_sup"])
@pytest.mark.parametrize("mapped", ["2", None])
def test_a_small_raised_digit_is_not_a_plain_one(name, mapped):
    build = font(compact({**PLAIN, ord("a"): name}), to_unicode={**SAYS, ord("a"): mapped} if mapped else None)
    assert page("5a = 25", build) == []


@pytest.mark.parametrize("name,words,mapped", [
    ("uni0338", "x =a 5", " "), ("notequal", "x a 5", " "), ("notequal", "x a 5", "="), ("radical", "a9 = 3", " "), ("exclam", "5a = 120", " "),
    ("bar", "axa = 6", " "), ("pi", "2ax = 6", "p"), ("degree", "90a + 5a = 95a", "o"), ("y", "2a = 6", "x"), ("lessequal", "x a 5", " "),
])
def test_a_text_map_that_hides_or_swaps_a_sign(name, words, mapped):
    assert page(words, font(compact({**PLAIN, ord("a"): name}), to_unicode={**SAYS, ord("a"): mapped})) == []


SHIFTED = {ord("1"): "three", ord("2"): "seven", ord("+"): "plus", ord("="): "equal", ord("4"): "one", ord("5"): "two", ord(" "): "space"}


def flagged(build, flags: int):
    def made(w):
        ref = build(w)
        ref.get_object()["/FontDescriptor"].get_object()[NameObject("/Flags")] = NumberObject(flags)
        return ref
    return made


@pytest.mark.parametrize("form", ["compact", "old"])
def test_a_plain_text_font_with_its_own_shifted_table(form):
    # LaTeX marks its fonts as symbols (4): every viewer draws by the table inside. Marked as plain text, viewers differ.
    build = font(compact(SHIFTED) if form == "compact" else old(SHIFTED), form == "compact")
    assert page("1 + 2 = 45", flagged(build, 4)) == ["three plus seven equals twelve"]
    assert page("1 + 2 = 45", flagged(build, 32)) == page("1 + 2 = 45", flagged(build, 34)) == []


def truetype(maps: dict[tuple[int, int], dict[int, int]], names: dict[int, str] | None = None) -> bytes:
    """A TrueType file with only the tables from code to drawing, and the drawings' names."""
    cm, body = len(maps).to_bytes(2, "big"), b""
    for (platform, form), m in maps.items():
        if platform == 1:
            sub = b"\0\0\1\6\0\0" + bytes(m.get(c, 0) for c in range(256))
        else:
            rows = [(c, c, (g - c) & 0xFFFF) for c, g in sorted(m.items())] + [(0xFFFF, 0xFFFF, 1)]
            col = lambda k: b"".join(r[k].to_bytes(2, "big") for r in rows)  # noqa: E731
            sub = (2 * len(rows)).to_bytes(2, "big") + bytes(6) + col(1) + b"\0\0" + col(0) + col(2) + bytes(2 * len(rows))
            sub = b"\0\4" + (len(sub) + 6).to_bytes(2, "big") + b"\0\0" + sub
        cm += platform.to_bytes(2, "big") + form.to_bytes(2, "big") + (4 + 8 * len(maps) + len(body)).to_bytes(4, "big")
        body += sub
    tables = {b"cmap": b"\0\0" + cm + body}
    if names:
        count = max(names) + 1
        tables[b"post"] = (b"\0\2\0\0" + bytes(28) + count.to_bytes(2, "big") + b"".join((258 + k).to_bytes(2, "big") for k in range(count))
                           + b"".join(bytes([len(n := names.get(k, "blob").encode())]) + n for k in range(count)))
    out, at, data = b"\0\1\0\0" + len(tables).to_bytes(2, "big") + bytes(6), 12 + 16 * len(tables), b""
    for tag, d in tables.items():
        out += tag + bytes(4) + (at + len(data)).to_bytes(4, "big") + len(d).to_bytes(4, "big")
        data += d
    return out + data


def tt(data: bytes, flags: int = 32, encoding: str | None = "/WinAnsiEncoding", to_unicode=None):
    def build(w):
        d = DictionaryObject({NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/Flags"): NumberObject(flags),
                              NameObject("/FontFile2"): _stream(w, data)})
        f = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/TrueType"),
                              NameObject("/BaseFont"): NameObject("/ABCDEF+Made"), NameObject("/FirstChar"): NumberObject(0),
                              NameObject("/LastChar"): NumberObject(255), NameObject("/Widths"): ArrayObject([NumberObject(500)] * 256),
                              NameObject("/FontDescriptor"): w._add_object(d)})
        if encoding:
            f[NameObject("/Encoding")] = NameObject(encoding)
        if to_unicode:
            f[NameObject("/ToUnicode")] = _stream(w, cmap(to_unicode, one_byte=True))
        return w._add_object(f)
    return build


GLYPH = {c: k + 1 for k, c in enumerate(b"1234567+= ")}           # each character's drawing
DRAWN = dict(zip(b"1234+=5 ", b"3751+=2 "))                       # code -> the character it really draws
CODED = {c: GLYPH[ch] for c, ch in DRAWN.items()}
NAMES = {g: PLAIN[c] for c, g in GLYPH.items()}


def test_a_truetype_font_that_says_what_it_draws_is_read():
    for data, enc in ((truetype({(3, 1): GLYPH}), "/WinAnsiEncoding"), (truetype({(1, 0): GLYPH}, NAMES), "/MacRomanEncoding"),
                      (truetype({(3, 1): GLYPH, (1, 0): GLYPH}), "/WinAnsiEncoding"),
                      (truetype({(1, 0): {c: c - 29 for c in GLYPH}}), "/WinAnsiEncoding")):
        assert page("1 + 2 = 3", tt(data, encoding=enc)) == ["one plus two equals three"]


@pytest.mark.parametrize("data,flags,encoding", [
    (truetype({(3, 0): {0xF000 + c: g for c, g in CODED.items()}}, NAMES), 4, "/WinAnsiEncoding"),
    (truetype({(3, 0): {0xF000 + c: g for c, g in CODED.items()}}), 4, "/WinAnsiEncoding"),
    (truetype({(1, 0): CODED}), 4, "/WinAnsiEncoding"), (truetype({(1, 0): CODED}), 32, "/WinAnsiEncoding"),
    (truetype({(1, 0): CODED}, NAMES), 32, "/MacRomanEncoding"), (truetype({(1, 0): CODED}), 32, None),
    (truetype({(3, 0): {0xF000 + c: g for c, g in CODED.items()}}), 4, None), (truetype({(3, 1): GLYPH, (1, 0): CODED}), 32, "/WinAnsiEncoding"),
], ids=range(8))
def test_a_truetype_font_with_a_shifted_table(data, flags, encoding):
    # The page prints 3 + 7 = 12; the codes in the PDF are "1 + 2 = 45".
    assert page("1 + 2 = 45", tt(data, flags, encoding)) == []


def test_a_broken_truetype_font_without_a_text_map_is_not_trusted():
    assert page("1 + 2 = 3", tt(b"\0\1\0\0\0\1junk")) == []
    assert page("1 + 2 = 3", tt(b"\0\1\0\0\0\1junk", to_unicode=SAYS)) == ["one plus two equals three"]


def test_words_on_the_line_below_that_start_a_new_sentence_change_nothing():
    assert ok(t("3x + 7 = 22", 72, 640) + t("Find the value of x.", 72, 626)) == ["three x plus seven equals twenty two"]
    assert ok(t("3x + 7 = 22", 72, 640) + bar(72, 600, 200)) == ["three x plus seven equals twenty two"]


def test_letters_of_no_size_do_not_stop_the_reader():
    # Found by the random pages (engine.dev.fuzz): a word, then math at font size 0.
    content = b"BT /F1 12 Tf 72 700 Td (x ) Tj /F1 0 Tf (3 + 4 = 7) Tj ET"
    assert [s for status, s in speeches(make_pdf(content, {"/F1": font(compact(PLAIN), to_unicode=SAYS)})) if status == "ok"] == []
