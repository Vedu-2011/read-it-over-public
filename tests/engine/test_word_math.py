"""Fonts the way Word writes its equations (Cambria Math).

1. Word cuts the font down and keeps its Macintosh table, but the drawings that table leads to are emptied; the
   Unicode table leads to the real ones. Viewers draw through the Unicode table, so "(", ")", "=" and "+" are read.
2. Word's text map gives each slanted math letter twice ("𝑝𝑝"), and the pair is not always the drawn letter (one file
   says "𝑎𝑎" for the b of "2ab"). Such a code has no reading: never "two a a" marked sure.
"""
import pytest
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

from engine.fontfile import _tables
from engine.wordmath import FINGERPRINT_DIGITS, KNOWN, fingerprint, unchecked

from .pdfmaker import _stream, cmap, make_pdf
from .test_adversary_ink import speeches
from .test_adversary_r7 import truetype, tt

SIGNS = "0123456789+=() "
UNI = {ord(c): k + 1 for k, c in enumerate(SIGNS)}                   # the Unicode table: every sign has a real drawing
# the Macintosh table: the digits' own drawings, and a second set for the signs
MAC = {ord(c): UNI[ord(c)] if c in "0123456789 " else len(SIGNS) + 1 + k for k, c in enumerate(SIGNS)}
COUNT = 2 * len(SIGNS) + 2


def _assemble(tables: dict[bytes, bytes]) -> bytes:
    out, at, data = b"\0\1\0\0" + len(tables).to_bytes(2, "big") + bytes(6), 12 + 16 * len(tables), b""
    for tag, d in tables.items():
        out += tag + bytes(4) + (at + len(data)).to_bytes(4, "big") + len(d).to_bytes(4, "big")
        data += d
    return out + data


def outlined(maps, painted: set[int]) -> bytes:
    """A TrueType file whose painted drawings have an outline and whose others are empty."""
    tables = dict(_tables(truetype(maps)))
    head = bytearray(54)
    head[50:52] = (1).to_bytes(2, "big")                              # long offsets
    offsets, glyf = [], b""
    for g in range(COUNT):
        offsets.append(len(glyf))
        glyf += bytes(12) if g in painted else b""
    offsets.append(len(glyf))
    tables.update({b"head": bytes(head), b"loca": b"".join(o.to_bytes(4, "big") for o in offsets), b"glyf": glyf})
    return _assemble(tables)


def read(words: str, data: bytes, flags: int = 32) -> list[str]:
    build = tt(data, flags=flags, to_unicode={ord(c): c for c in SIGNS})
    content = f"BT /F1 12 Tf 72 700 Td ({words}) Tj ET".encode("latin-1")
    return [s for status, s in speeches(make_pdf(content, {"/F1": build})) if status == "ok"]


WORDS = "(1 + 2) = 3"
SAID = "open parenthesis one plus two close parenthesis equals three"


def test_a_word_font_whose_mac_drawings_are_empty_is_read():
    data = outlined({(1, 0): MAC, (3, 1): UNI}, set(UNI.values()))
    assert read(WORDS, data) == [SAID]


def test_two_painted_drawings_are_still_two():
    data = outlined({(1, 0): MAC, (3, 1): UNI}, set(UNI.values()) | set(MAC.values()))
    assert read(WORDS, data) == []


def test_an_empty_unicode_drawing_is_not_read():
    data = outlined({(1, 0): MAC, (3, 1): UNI}, set(MAC.values()))
    assert read(WORDS, data) == []


@pytest.mark.parametrize("unicode_table", [(3, 0), (0, 3)])
def test_without_a_windows_unicode_table_the_empty_mac_drawing_is_what_shows(unicode_table):
    data = outlined({(1, 0): MAC, unicode_table: UNI}, set(UNI.values()))
    assert read(WORDS, data) == []


def test_a_symbol_font_is_drawn_by_its_codes_so_it_stays_unread():
    data = outlined({(1, 0): MAC, (3, 1): UNI}, set(UNI.values()))
    assert read(WORDS, data, flags=4) == []


LETTERS = "0123456789+=() xyabhkmnogi/r-"
DRAWN = {c: k + 1 for k, c in enumerate(LETTERS)}


def ranges_cmap(codes: dict[int, str]) -> bytes:
    """The same text map written as one-code ranges instead of single entries."""
    lines = [b"/CIDInit /ProcSet findresource begin 12 dict begin begincmap",
             b"1 begincodespacerange <0000> <FFFF> endcodespacerange", f"{len(codes)} beginbfrange".encode()]
    lines += [f"<{c:04X}> <{c:04X}> <{t.encode('utf-16-be').hex().upper()}>".encode() for c, t in codes.items()]
    lines += [b"endbfrange", b"endcmap CMapName currentdict /CMap defineresource pop end end"]
    return b"\n".join(lines)


def word_equation(draws: str, says: list[str], ranges: bool = False, data: bytes | None = None,
                  name: str = "/ABCDEF+CambriaMath") -> list[str]:
    """A Type0 font of Word's kind: codes are drawing numbers; says[k] is the text map's entry for draws[k]."""
    data = data or truetype({(3, 1): {ord(c): g for c, g in DRAWN.items()}})

    def build(w):
        d = DictionaryObject({NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/Flags"): NumberObject(32),
                              NameObject("/FontFile2"): _stream(w, data)})
        inner = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType2"),
                                  NameObject("/BaseFont"): NameObject(name), NameObject("/DW"): NumberObject(500),
                                  NameObject("/FontDescriptor"): w._add_object(d), NameObject("/CIDToGIDMap"): NameObject("/Identity")})
        codes = {DRAWN[c]: s for c, s in zip(draws, says)}
        f = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"),
                              NameObject("/BaseFont"): NameObject(name), NameObject("/Encoding"): NameObject("/Identity-H"),
                              NameObject("/DescendantFonts"): ArrayObject([w._add_object(inner)]),
                              NameObject("/ToUnicode"): _stream(w, ranges_cmap(codes) if ranges else
                                                                         cmap(codes, one_byte=False))})
        return w._add_object(f)
    content = f"BT /F1 14 Tf 72 640 Td <{''.join('%04X' % DRAWN[c] for c in draws)}> Tj ET".encode()
    return [s for status, s in speeches(make_pdf(content, {"/F1": build})) if status == "ok"]


def test_a_math_letter_given_once_is_read():
    assert word_equation("2x + 3 = 9", list("2\U0001d465 + 3 = 9")) == ["two x plus three equals nine"]


@pytest.mark.parametrize("draws,says", [
    ("6x + 2x = 8x", ["6", "\U0001d465" * 2, " ", "+", " ", "2", "\U0001d465" * 2, " ", "=", " ", "8", "\U0001d465" * 2]),
    # the drawn b says "𝑎𝑎": Word's map for a letter it doubles is not even always that letter
    ("2ab", ["2", "\U0001d44e" * 2, "\U0001d44e" * 2]),
    ("(y + 2)", ["(", "\U0001d466" * 2, " ", "+", " ", "2", ")"]),
])
def test_a_math_letter_given_twice_is_never_sure(draws, says):
    assert word_equation(draws, says) == []


def test_word_italic_h_given_twice_is_never_sure():
    """Word's math italic h is U+210E, outside the math letter block; given twice it is still doubled."""
    assert word_equation("2h + 3 = 9", ["2", "\u210e" * 2, " ", "+", " ", "3", " ", "=", " ", "9"]) == []


def test_a_letter_given_twice_in_a_range_entry_is_never_sure():
    x = "\U0001d465" * 2
    assert word_equation("6x + 2x = 8x", ["6", x, " ", "+", " ", "2", x, " ", "=", " ", "8", x], ranges=True) == []


def test_a_range_entry_given_once_is_read():
    assert word_equation("2x + 3 = 9", list("2\U0001d465 + 3 = 9"), ranges=True) == ["two x plus three equals nine"]


@pytest.mark.parametrize("entry", ["\U0001d465" * 3, "\U0001d465\U0001d466"])
def test_a_map_entry_of_several_math_letters_is_never_sure(entry):
    assert word_equation("2x + 3 = 9", ["2", entry, " ", "+", " ", "3", " ", "=", " ", "9"]) == []


# Word's map can lie, so a Cambria Math glyph is read by its own drawing when its number AND its exact drawing bytes match
# a glyph in engine/wordmath.py's KNOWN table (checked by eye). These tests put made-up drawings into that table.

def drawings(changed: dict[int, bytes] | None = None) -> bytes:
    """Word's kind of font file: a Unicode table plus a real drawing (one contour) for every glyph."""
    tables = dict(_tables(truetype({(3, 1): {ord(c): g for c, g in DRAWN.items()}})))
    head = bytearray(54)
    head[50:52] = (1).to_bytes(2, "big")                              # long offsets
    offsets, glyf = [], b""
    for g in range(len(LETTERS) + 2):
        offsets.append(len(glyf))
        glyf += (changed or {}).get(g, glyph(g))
    offsets.append(len(glyf))
    tables.update({b"head": bytes(head), b"loca": b"".join(o.to_bytes(4, "big") for o in offsets), b"glyf": glyf})
    return _assemble(tables)


def glyph(g: int, contours: int = 1) -> bytes:
    return contours.to_bytes(2, "big", signed=True) + bytes(8) + bytes([g]) * 6


@pytest.fixture
def known(monkeypatch):
    """Put the made-up drawings of the given letters in the table of known glyphs."""
    def add(letters: dict[str, str]):
        for drawn_letter, char in letters.items():
            g = DRAWN[drawn_letter]
            monkeypatch.setitem(KNOWN, g, (char, frozenset([fingerprint(glyph(g))])))
    return add


X, A, B = "\U0001d465", "\U0001d44e", "\U0001d44f"
DOUBLED = ["6", X * 2, " ", "+", " ", "2", X * 2, " ", "=", " ", "8", X * 2]


def test_a_doubled_letter_is_read_by_its_drawing(known):
    known({"x": X})
    assert word_equation("6x + 2x = 8x", DOUBLED, data=drawings()) == ["six x plus two x equals eight x"]


def test_a_letter_mapped_to_the_wrong_letter_is_read_by_its_drawing(known):
    known({"a": A, "b": B})
    says = ["2", A * 2, A * 2, " ", "=", " ", "8"]
    assert word_equation("2ab = 8", says) == []
    assert word_equation("2ab = 8", says, data=drawings()) == ["two a b equals eight"]


def test_a_digit_mapped_to_the_wrong_digit_is_read_by_its_drawing(known):
    """Word wrote "2" for a drawn bold 5 in one practice file, and the page's sum was read wrong but marked sure."""
    says = ["1", " ", "+", " ", "2", " ", "=", " ", "6"]
    known({"5": "5"})
    assert word_equation("1 + 5 = 6", says, data=drawings()) == ["one plus five equals six"]


def test_a_known_number_with_a_different_drawing_stays_unread(known):
    known({"x": X})
    data = drawings({DRAWN["x"]: glyph(DRAWN["x"])[:-1] + b"\x7f"})
    assert word_equation("6x + 2x = 8x", DOUBLED, data=data) == []


def test_a_drawing_made_of_other_drawings_is_never_trusted(known, monkeypatch):
    g = DRAWN["x"]
    monkeypatch.setitem(KNOWN, g, (X, frozenset([fingerprint(glyph(g, contours=-1))])))
    assert word_equation("6x + 2x = 8x", DOUBLED, data=drawings({g: glyph(g, contours=-1)})) == []


def test_the_same_drawing_under_another_glyph_number_stays_unread(monkeypatch):
    """The table is keyed by glyph number: a known drawing found at another number is not that character."""
    monkeypatch.setitem(KNOWN, DRAWN["y"], (X, frozenset([fingerprint(glyph(DRAWN["x"]))])))
    assert word_equation("6x + 2x = 8x", DOUBLED, data=drawings()) == []


@pytest.mark.parametrize("name", ["/ABCDEF+Cambria", "/ABCDEF+TimesNewRoman", "/CambriaMathX+Arial"])
def test_only_cambria_math_is_read_by_drawing(known, name):
    known({"x": X})
    assert word_equation("6x + 2x = 8x", DOUBLED, data=drawings(), name=name) == []


def test_every_known_glyph_is_one_character_with_fingerprints():
    assert len(KNOWN) > 100
    for number, (char, prints) in KNOWN.items():
        assert len(char) == 1 and prints, hex(number)
        assert all(len(p) == FINGERPRINT_DIGITS and int(p, 16) >= 0 for p in prints), hex(number)


# A math-style letter (𝑛, 𝑜) is a variable. Two of them after a number and before a sign ("5𝑛𝑜 + 6") were taken as an
# unknown unit and said "five no plus six", marked sure. Found by the job 060 reviewer on made-up Word pages.
N, O, K, M = "\U0001d45b", "\U0001d45c", "\U0001d458", "\U0001d45a"


@pytest.mark.parametrize("draws,says", [("5no + 6", ["5", N, O, " ", "+", " ", "6"]),
                                        ("5no + 6 = 9", ["5", N, O, " ", "+", " ", "6", " ", "=", " ", "9"])])
def test_math_letters_after_a_number_are_never_a_unit(draws, says):
    assert not [s for s in word_equation(draws, says) if "no" in s.split()]


def test_math_letters_after_a_number_are_said_one_by_one():
    assert word_equation("2ab = 8", ["2", A, B, " ", "=", " ", "8"]) == ["two a b equals eight"]


def test_math_letters_that_spell_a_unit_are_said_one_by_one_when_no_number_comes_first():
    said = word_equation("m + km + 8", [M, " ", "+", " ", K, M, " ", "+", " ", "8"])
    assert said == ["m plus k m plus eight"]


def test_plain_letters_after_a_number_keep_their_old_reading():
    """Only letters the file marks as math letters change; plain letters keep what they did before job 060."""
    assert word_equation("5no + 6", list("5no + 6")) == word_equation("5no + 6", list("5no + 6"), name="/ABCDEF+Calibri")


# Job 060 final reviewer: a KNOWN unit typed in math letters after a number ("5𝑘𝑚 + 3𝑘𝑚") was said "kilometers", marked sure,
# while the same letters elsewhere are variables. Both readings are possible, so it is never sure.
G, I = "\U0001d454", "\U0001d456"


@pytest.mark.parametrize("draws,says", [
    ("5km + 3km", ["5", K, M, " ", "+", " ", "3", K, M]),
    ("3kg + 2kg = 5kg", ["3", K, G, " ", "+", " ", "2", K, G, " ", "=", " ", "5", K, G]),
    ("2mi = 3", ["2", M, I, " ", "=", " ", "3"]),
    # a later reviewer: one plain letter, or a "/" in the unit, got past a check that wanted every glyph a math letter
    ("5km + 3km", ["5", K, "m", " ", "+", " ", "3", K, "m"]),
    ("5km + 3km", ["5", "k", M, " ", "+", " ", "3", "k", M]),
    ("5mi/hr = 1", ["5", M, I, "/", "\u210e", "\U0001d45f", " ", "=", " ", "1"]),
])
def test_a_unit_typed_in_math_letters_is_never_sure(draws, says):
    assert word_equation(draws, says) == []


def test_a_unit_typed_in_plain_letters_is_still_read():
    assert word_equation("5km + 3km", list("5km + 3km"), name="/ABCDEF+Calibri") == ["five kilometers plus three kilometers"]


# Job 060 final reviewer: Word's own cut-down Cambria Math has no character table, so for a glyph missing from KNOWN the
# lying text map was the only source ("2" for a drawn 5 gave "one plus two equals six", marked sure). Such a glyph is
# now unread; a glyph the file's own table or KNOWN confirms is read as before.

def word_font_without_a_table() -> bytes:
    tables = dict(_tables(drawings()))
    tables.pop(b"cmap")
    return _assemble(tables)


def test_a_word_glyph_only_the_map_names_is_never_sure(known):
    known({"1": "1", "+": "+", "=": "=", "6": "6", " ": " "})
    says = ["1", " ", "+", " ", "2", " ", "=", " ", "6"]
    assert word_equation("1 + 5 = 6", says, data=word_font_without_a_table()) == []


def test_a_word_glyph_known_by_its_drawing_is_read_without_a_table(known):
    known({c: c for c in "1+=56 "})
    says = ["1", " ", "+", " ", "2", " ", "=", " ", "6"]
    assert word_equation("1 + 5 = 6", says, data=word_font_without_a_table()) == ["one plus five equals six"]


# A later reviewer: the check above only ran when the font had no character table at all. A table that leaves out the
# drawn glyph, or a Mac table alone, said nothing about it, and the lying map was trusted again.

def word_font_with_table(maps) -> bytes:
    tables = dict(_tables(drawings()))
    tables[b"cmap"] = dict(_tables(truetype(maps)))[b"cmap"]
    return _assemble(tables)


EVERY = {ord(c): g for c, g in DRAWN.items()}
LYING = ["1", " ", "+", " ", "2", " ", "=", " ", "6"]


@pytest.mark.parametrize("maps", [
    {(3, 1): {c: g for c, g in EVERY.items() if c != ord("5")}},
    {(1, 0): {c: g for c, g in EVERY.items() if c != ord("5")}},
    {(3, 1): {ord(" "): DRAWN[" "]}},
])
def test_a_word_glyph_no_table_leads_to_is_never_sure(maps):
    assert word_equation("1 + 5 = 6", LYING, data=word_font_with_table(maps)) == []


def test_a_word_glyph_its_unicode_table_leads_to_is_read():
    data = word_font_with_table({(3, 1): EVERY})
    assert word_equation("1 + 5 = 6", list("1 + 5 = 6"), data=data) == ["one plus five equals six"]
    assert word_equation("1 + 5 = 6", LYING, data=data) == []


def test_a_word_glyph_its_table_reaches_from_the_same_sign_is_read():
    """The table leads from the minus sign (U+2212) to the drawing; the map says "-": the same sign, so it is read."""
    maps = {(3, 1): {**{c: g for c, g in EVERY.items() if c != ord("-")}, 0x2212: DRAWN["-"]}}
    said = word_equation("9 - 3 = 6", list("9 - 3 = 6"), data=word_font_with_table(maps))
    assert said == ["nine minus three equals six"]


# A third reviewer: the map said plain k and m, but the file's own names say the drawings are math letters 𝑘 𝑚; the
# letters were never marked as variables, so "5km + 3km" was said "five kilometers ...". A Cambria Math font that is not
# in the file as TrueType skipped every check, and an all-capitals name skipped them too.

def test_letters_the_file_names_as_math_letters_are_never_a_unit():
    tables = dict(_tables(drawings()))
    tables.update(_tables(truetype({(3, 1): {c: g for c, g in EVERY.items() if chr(c) not in "km"}},
                                   names={DRAWN["k"]: "u1D458", DRAWN["m"]: "u1D45A"})))
    said = word_equation("5km + 3km", list("5km + 3km"), data=_assemble(tables))
    assert not [s for s in said if "kilometer" in s]


def test_a_cambria_math_font_not_in_the_file_agrees_with_nothing():
    descendant = DictionaryObject({NameObject("/Subtype"): NameObject("/CIDFontType2")})
    same = lambda a, b: a == b  # noqa: E731
    assert unchecked("/ABCDEF+CambriaMath", descendant, {1: "1", 2: " "}, set(), same) == (frozenset({1}), frozenset())
    assert unchecked("/ABCDEF+Calibri", descendant, {1: "1"}, set(), same) == (frozenset(), frozenset())


def test_the_cambria_math_name_is_found_in_any_case():
    assert word_equation("1 + 5 = 6", LYING, data=word_font_without_a_table(), name="/ABCDEF+CAMBRIAMATH") == []
