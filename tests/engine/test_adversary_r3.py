"""Job 040 step 7, reviewer round 3: fonts and colours that make the page show something other than what the file
names. Each page here was built by a reviewer whose only job was to get a wrong reading with status ok."""
import engine
import pytest
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, FloatObject, NameObject, NumberObject

from engine.fonts import UNFOLLOWED, _proc_ink
from engine.ink import calculator, run_function

from .pdfmaker import _stream, make_pdf
from .test_adversary import HELVETICA_WIDTHS, HF, text
from .test_adversary_ink import D, POST, PRE, WRONG, edit, never_ok_22, page, speeches

TWO = f"BT /F1 12 Tf {D} 600 Td (2) Tj ET\n"
ZERO_ONE = ArrayObject([FloatObject(0), FloatObject(1)])
FULL_PAGE = ArrayObject([NumberObject(v) for v in (0, 0, 612, 792)])


def never_ok(pdf: bytes, *wrong: str) -> list[tuple[str, str]]:
    got = speeches(pdf)
    for w in wrong:
        assert ("ok", w) not in got, got
    return got


# --- Type3 fonts -----------------------------------------------------------------------------------------------

def type3(writer, glyphs, fm=(0.001, 0, 0, 0.001, 0, 0)):
    """glyphs: code -> (name, CharProc bytes, width). The CharProcs may draw text in an inner Helvetica /H."""
    helv = writer._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"), NameObject("/Encoding"): NameObject("/WinAnsiEncoding")}))
    procs, diffs = DictionaryObject(), ArrayObject()
    for code, (name, data, _w) in sorted(glyphs.items()):
        procs[NameObject("/" + name)] = _stream(writer, data)
        diffs += [NumberObject(code), NameObject("/" + name)]
    lo, hi = min(glyphs), max(glyphs)
    return writer._add_object(DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type3"),
        NameObject("/FontBBox"): ArrayObject([NumberObject(v) for v in (0, -250, 1000, 1000)]),
        NameObject("/FontMatrix"): ArrayObject([FloatObject(v) for v in fm]),
        NameObject("/CharProcs"): procs,
        NameObject("/Encoding"): DictionaryObject({NameObject("/Differences"): diffs}),
        NameObject("/FirstChar"): NumberObject(lo), NameObject("/LastChar"): NumberObject(hi),
        NameObject("/Widths"): ArrayObject([NumberObject(glyphs[c][2] if c in glyphs else 0)
                                            for c in range(lo, hi + 1)]),
        NameObject("/Resources"): DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/H"): helv})}),
    }))


def path_glyph(ink, d1=None, w=556, pre=""):
    """A CharProc that paints a filled box over `ink`, claiming the box `d1` (the real ink box when not given)."""
    x0, y0, x1, y1 = ink
    a, b, c, d = d1 or ink
    return f"{w} 0 {a} {b} {c} {d} d1 {pre} {x0} {y0} {x1 - x0} {y1 - y0} re f".encode()


def text_glyph(ch, d1, w=556, pre=""):
    a, b, c, d = d1
    return f"{w} 0 {a} {b} {c} {d} d1 {pre} BT /H 1000 Tf 0 0 Td ({ch}) Tj ET".encode()


SOLVE_16 = text("Solve 3x + 7 = 1") + "BT /T3 12 Tf 158.7 600 Td (6) Tj ET\n" + text("for x.", 180)
SOLVE_82 = text("Solve 3x + 7 = ") + "BT /T3 12 Tf 152.0 600 Td (82) Tj ET\n" + text("for x.", 180)
IS_3_SQUARED = text("Is 3") + "BT /T3 12 Tf 92.03 600 Td (2) Tj ET\n" + "BT /F1 12 Tf 96.6 600 Td ( = 9 true?) Tj ET\n"
SIXTEEN = "three x plus seven equals sixteen"


def with_t3(content, glyphs, fm=(0.001, 0, 0, 0.001, 0, 0)):
    return page(content, dict(HF, **{"/T3": lambda w: type3(w, glyphs, fm)}))


def test_a_plain_type3_digit_drawn_as_a_path_still_reads_ok():
    assert ("ok", SIXTEEN) in speeches(with_t3(SOLVE_16, {54: ("six", path_glyph((40, 0, 516, 700)), 556)}))


def test_a_top_down_type3_font_like_the_new_york_files_still_reads_ok():
    six = path_glyph((40, -700, 516, 0))          # drawn top-down, flipped back by the FontMatrix
    assert ("ok", SIXTEEN) in speeches(with_t3(SOLVE_16, {54: ("six", six, 556)}, fm=(0.001, 0, 0, -0.001, 0, 0)))


@pytest.mark.parametrize("fm, width", [((-0.001, 0, 0, -0.001, 0.556, 0.70), -556),
                                       ((-0.001, 0, 0, 0.001, 0.556, 0), -556),
                                       ((0, 0.001, -0.001, 0, 0.7, 0), 556)],
                         ids=["turned upside down", "mirrored", "turned a quarter"])
def test_a_type3_font_matrix_that_turns_a_6_into_a_9_is_never_ok(fm, width):
    got = never_ok(with_t3(SOLVE_16, {54: ("six", path_glyph((40, 0, 516, 700), w=width), width)}, fm), SIXTEEN)
    assert got


def test_a_type3_glyph_that_draws_text_inside_is_never_ok():
    """The glyph named two draws an 8 with an inner font: the reader cannot follow it, so it cannot vouch for it."""
    glyphs = {50: ("two", text_glyph("8", (0, 0, 556, 700)), 556)}
    content = text("Solve 3x + 7 = 2") + f"BT /T3 12 Tf {D} 600 Td (2) Tj ET\n" + POST
    assert never_ok(with_t3(content, glyphs), WRONG)


def test_type3_boxes_come_from_the_ink_not_the_d1_promise():
    """d1 claims the 8 sits one width right and the 2 one width left; the paths are drawn in place: 82."""
    glyphs = {50: ("two", path_glyph((40, 0, 516, 700), d1=(-556, 0, 0, 700)), 556),
              56: ("eight", path_glyph((40, 0, 516, 700), d1=(556, 0, 1112, 700)), 556)}
    got = never_ok(with_t3(SOLVE_82, glyphs), "three x plus seven equals twenty eight")
    assert ("ok", "three x plus seven equals eighty two") in got


def test_a_type3_digit_drawn_small_and_raised_is_never_joined_into_a_number():
    raised = path_glyph((0, 0, 556, 700), d1=(0, 0, 556, 700), w=380, pre="0.6 0 0 0.6 20 420 cm")
    assert never_ok(with_t3(IS_3_SQUARED, {50: ("two", raised, 380)}), "thirty two equals nine")


def test_the_ink_walk_follows_paths_and_gives_up_on_text():
    proc = DecodedStreamObject()
    proc.set_data(b"556 0 0 0 556 700 d1 q 0.5 0 0 0.5 100 200 cm 0 0 m 100 0 l 100 100 l h f Q")
    assert _proc_ink(proc) == (100.0, 200.0, 150.0, 250.0)
    proc.set_data(b"556 0 0 0 556 700 d1 BT /H 1000 Tf (8) Tj ET")
    assert _proc_ink(proc) == UNFOLLOWED
    proc.set_data(b"1000 0 0 0 0.01 0.01 d1")
    assert _proc_ink(proc) is None


# --- fonts the viewer supplies ----------------------------------------------------------------------------------

def named_font(base, enc, flags=None, sub="/Type1"):
    def make(w):
        d = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject(sub),
            NameObject("/BaseFont"): NameObject(base), NameObject("/Encoding"): NameObject(enc),
            NameObject("/FirstChar"): NumberObject(32), NameObject("/LastChar"): NumberObject(126),
            NameObject("/Widths"): ArrayObject([NumberObject(556)] * 95)})
        if flags is not None:
            d[NameObject("/FontDescriptor")] = w._add_object(DictionaryObject({
                NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/FontName"): NameObject(base),
                NameObject("/Flags"): NumberObject(flags)}))
        return w._add_object(d)
    return make


SOLVE_X = text("Solve") + "BT /X 12 Tf 108 600 Td (3x + 7 = 22) Tj ET\n" + text("for x.", 200)


@pytest.mark.parametrize("enc", ["/WinAnsiEncoding", "/StandardEncoding"])
def test_symbol_with_a_named_encoding_is_read_by_its_own_letters(enc):
    """Viewers ignore a named encoding on Symbol: x prints the Greek xi, p prints pi."""
    fonts = dict(HF, **{"/X": named_font("/Symbol", enc)})
    assert never_ok(page(SOLVE_X, fonts), WRONG)
    area = text("Find") + "BT /X 12 Tf 100 600 Td (A = 4p) Tj ET\n"
    assert not [s for s in speeches(page(area, fonts)) if s[0] == "ok"]


@pytest.mark.parametrize("font", [named_font("/ZapfDingbats", "/WinAnsiEncoding"),
                                  named_font("/Wingdings", "/WinAnsiEncoding", flags=4, sub="/TrueType")],
                         ids=["ZapfDingbats", "Wingdings"])
def test_a_picture_font_with_a_text_encoding_is_never_read_as_text(font):
    assert not [s for s in speeches(page(SOLVE_X, dict(HF, **{"/X": font}))) if s[0] == "ok"]


def short_helvetica(missing):
    """Helvetica whose /Widths stop at '7', so '8' takes the descriptor's /MissingWidth."""
    def make(w):
        d = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"), NameObject("/Encoding"): NameObject("/WinAnsiEncoding"),
            NameObject("/FirstChar"): NumberObject(32), NameObject("/LastChar"): NumberObject(55),
            NameObject("/Widths"): ArrayObject([NumberObject(v) for v in HELVETICA_WIDTHS[:24]])})
        if missing is not None:
            d[NameObject("/FontDescriptor")] = w._add_object(DictionaryObject({
                NameObject("/Type"): NameObject("/FontDescriptor"), NameObject("/FontName"): NameObject("/Helvetica"),
                NameObject("/Flags"): NumberObject(32), NameObject("/MissingWidth"): NumberObject(missing)}))
        return w._add_object(d)
    return make


@pytest.mark.parametrize("missing", [None, 1500, -556], ids=["none", "wide", "negative"])
def test_a_missing_width_is_taken_from_the_font_not_guessed(missing):
    content = text("Solve 3x + 7 =") + "BT /M 12 Tf 152 600 Td (82) Tj ET\n" + text("for x.", 190)
    assert never_ok(page(content, dict(HF, **{"/M": short_helvetica(missing)})),
                    "three x plus seven equals eighty two", "three x plus seven equals twenty eight")


# --- colours, masks and broken commands -------------------------------------------------------------------------

def calc(w, code):
    return _stream(w, code, {"/FunctionType": NumberObject(4), "/Domain": ZERO_ONE, "/Range": ZERO_ONE})


def hidden(ops, resources):
    pdf = make_pdf((PRE + ops + POST).encode("latin-1"), HF)
    return edit(pdf, lambda w, p: resources(w, p["/Resources"]))


def colour_space(name, arr):
    return lambda w, r: r.__setitem__(NameObject("/ColorSpace"), DictionaryObject({NameObject(name): arr(w)}))


def ext_gstate(d):
    return lambda w, r: r.__setitem__(NameObject("/ExtGState"), DictionaryObject({NameObject("/G"): d(w)}))


def tiling(w, r):
    p = _stream(w, b"1 g 0 0 10 10 re f", {"/Type": NameObject("/Pattern"), "/PatternType": NumberObject(1),
        "/PaintType": NumberObject(1), "/TilingType": NumberObject(1),
        "/BBox": ArrayObject([NumberObject(v) for v in (0, 0, 10, 10)]),
        "/XStep": NumberObject(10), "/YStep": NumberObject(10), "/Resources": DictionaryObject()})
    r[NameObject("/Pattern")] = DictionaryObject({NameObject("/P0"): p})


def soft_mask(w):
    g = _stream(w, b"0 g 0 0 612 792 re f", {"/Type": NameObject("/XObject"), "/Subtype": NameObject("/Form"),
        "/BBox": FULL_PAGE, "/Group": DictionaryObject({NameObject("/S"): NameObject("/Transparency")})})
    return DictionaryObject({NameObject("/SMask"): DictionaryObject({NameObject("/S"): NameObject("/Luminosity"),
                                                                    NameObject("/G"): g})})


def group_at_zero(w, r):
    inner = DictionaryObject({NameObject("/Font"): r["/Font"], NameObject("/ExtGState"): DictionaryObject(
        {NameObject("/One"): DictionaryObject({NameObject("/ca"): FloatObject(1)})})})
    form = _stream(w, ("/One gs " + TWO).encode(), {"/Type": NameObject("/XObject"), "/Subtype": NameObject("/Form"),
        "/BBox": FULL_PAGE, "/Group": DictionaryObject({NameObject("/S"): NameObject("/Transparency")}),
        "/Resources": inner})
    r[NameObject("/XObject")] = DictionaryObject({NameObject("/Fm"): form})
    r[NameObject("/ExtGState")] = DictionaryObject(
        {NameObject("/Zero"): DictionaryObject({NameObject("/ca"): FloatObject(0)})})


CASES = {
    "Lab white": ("q /L cs 100 0 0 sc " + TWO + "Q\n", colour_space("/L", lambda w: ArrayObject([NameObject("/Lab"),
        DictionaryObject({NameObject("/WhitePoint"): ArrayObject([FloatObject(v) for v in (0.9505, 1, 1.089)])})]))),
    "Separation to white": ("q /Sp cs 1 sc " + TWO + "Q\n", colour_space("/Sp", lambda w: ArrayObject(
        [NameObject("/Separation"), NameObject("/Spot"), NameObject("/DeviceGray"), calc(w, b"{pop 1}")]))),
    "DeviceN to white": ("q /Sp cs 1 sc " + TWO + "Q\n", colour_space("/Sp", lambda w: ArrayObject(
        [NameObject("/DeviceN"), ArrayObject([NameObject("/Spot")]), NameObject("/DeviceGray"), calc(w, b"{pop 1}")]))),
    "white pattern": ("q /Pattern cs /P0 scn " + TWO + "Q\n", tiling),
    "soft mask": ("q /G gs " + TWO + "Q\n", ext_gstate(soft_mask)),
    "transfer to white": ("q /G gs " + TWO + "Q\n",
                          ext_gstate(lambda w: DictionaryObject({NameObject("/TR"): calc(w, b"{pop 1}")}))),
    "group at alpha 0": ("q /Zero gs /Fm Do Q\n", group_at_zero),
}


@pytest.mark.parametrize("name", list(CASES))
def test_a_digit_hidden_by_colour_space_or_mask_is_never_read_ok(name):
    never_ok_22(hidden(*CASES[name]))


def test_a_number_pypdf_cannot_read_marks_the_page_broken():
    never_ok_22(page(PRE + f"BT /F1 12 Tf {D}.5 600 Td (2) Tj ET\n" + POST))
    extra_one = text("If y = 5") + "q 1 0 0 1 -5000.0.1 0 cm BT /F1 12 Tf 108.36 600 Td (1) Tj ET Q\n"
    assert never_ok(page(extra_one + text(", find x.", 115.032)), "y equals fifty one", "y equals five")


def test_text_in_a_font_the_page_does_not_have_marks_the_page_broken():
    assert not [s for s in never_ok_22(page(PRE + f"BT /Nope 12 Tf {D} 600 Td (2) Tj ET\n" + POST)) if s[0] == "ok"]


def test_a_form_with_no_fonts_marks_the_page_broken():
    def add_form(w, p):
        form = _stream(w, TWO.encode(), {"/Type": NameObject("/XObject"), "/Subtype": NameObject("/Form"),
                                         "/BBox": FULL_PAGE, "/Resources": DictionaryObject()})
        p["/Resources"][NameObject("/XObject")] = DictionaryObject({NameObject("/Fm"): form})
    got = never_ok_22(edit(make_pdf((PRE + "/Fm Do\n" + POST).encode(), HF), add_form))
    assert not [s for s in got if s[0] == "ok"]


@pytest.mark.parametrize("mark", [(1.3, 606, 12, "-"), (1.7, 610, 12, "."), (2.2, 611, 8, ".")],
                         ids=["raised hyphen", "raised period", "small raised period"])
def test_a_raised_hyphen_or_dot_over_a_digit_is_a_repeating_mark(mark):
    dx, y, size, ch = mark
    base = text("If x = 0.3, find it.")
    x3 = [g for g in engine.read(page(base), "t")[0]["glyphs"] if g["ch"] == "3"][0]["bbox"][0]
    assert never_ok(page(base + f"BT /F1 {size} Tf {x3 + dx} {y} Td ({ch}) Tj ET\n"), "x equals zero point three")


# --- the small calculator behind Separation colours -------------------------------------------------------------

@pytest.mark.parametrize("code, args, want", [
    ("{pop 1}", [0.3], [1.0]),
    ("{1 index 1 index add}", [1, 2], [1, 2, 3]),
    ("{2 copy}", [1, 2], [1, 2, 1, 2]),
    ("{3 1 roll}", [1, 2, 3], [3, 1, 2]),
    ("{dup 0.5 gt {pop 1} {pop 0} ifelse}", [0.7], [1]),
    ("{2 exp}", [3], [9]),
])
def test_the_calculator_runs_small_postscript_programs(code, args, want):
    assert [float(v) for v in calculator(code.encode(), args)] == [float(v) for v in want]


def test_a_calculator_that_never_stops_gives_up():
    fn = DecodedStreamObject()
    fn.set_data(b"{" + b"1 pop " * 20000 + b"}")
    fn[NameObject("/FunctionType")] = NumberObject(4)
    fn[NameObject("/Domain")] = ZERO_ONE
    fn[NameObject("/Range")] = ZERO_ONE
    assert run_function(fn, [0.5]) is None
