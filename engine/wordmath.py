"""Word's equation font (Cambria Math): read a glyph by its own drawing when Word's text map lies.

Word writes a text map for its equation font that is often wrong: letters twice ("𝑎𝑎"), the wrong letter ("𝑎𝑎" for a drawn
b), or the wrong digit (a drawn bold 5 that says "2"). The font Word puts in the file has no character table and no glyph
names, so the font itself cannot say what a glyph is.

But Cambria Math keeps the same glyph numbers in every version seen (6997, 7320, 7362 and 7614 glyphs), and a glyph's drawing
is copied byte for byte. So a glyph is known when BOTH its number and the exact bytes of its drawing match one in KNOWN below.
Every entry was drawn from the font and checked by eye (fh4 job 060, Dec 23 2026), and every one also agrees with the text
map of Word files whose map gives one letter per glyph (DEV-3 and DEV-4 practice files). Anything else stays as it was:
a doubled entry still has no reading.
"""
from __future__ import annotations

import hashlib

from .fontfile import _characters, _code_maps, _drawing, _drawing_names, _tables
from .glyphnames import GLYPH_NAMES

# glyph number -> (character, fingerprints of the drawing bytes: md5, first 12 hex digits; one per font version seen)
KNOWN: dict[int, tuple[str, frozenset[str]]] = {
    0x0372: ('0', frozenset(['712aa6a48f1b', '9f623f2a11fd'])),  # 0
    0x0373: ('1', frozenset(['5c935f43a7ff', 'e9907c422b51'])),  # 1
    0x0374: ('2', frozenset(['203b8d54ee66', '41ef2d360e42'])),  # 2
    0x0375: ('3', frozenset(['9167523ed30f', 'e77efea6339b'])),  # 3
    0x0376: ('4', frozenset(['20da28bbac3f', 'c609f6eb9cce'])),  # 4
    0x0377: ('5', frozenset(['052b39f8b177', '456f07373310'])),  # 5
    0x0378: ('6', frozenset(['7fd02f43b578', 'ff0cee5677e1'])),  # 6
    0x0379: ('7', frozenset(['1c0f273e4b40', 'bf86e3740cb8'])),  # 7
    0x037A: ('8', frozenset(['392ba4b325d6', 'e8ab6d777a09'])),  # 8
    0x037B: ('9', frozenset(['783b41e9881f', 'b231a235547e'])),  # 9
    0x0723: ('𝐴', frozenset(['89a285c39793'])),  # 𝐴
    0x0724: ('𝐵', frozenset(['2fec3a68d96b'])),  # 𝐵
    0x0725: ('𝐶', frozenset(['27ca79e9225c'])),  # 𝐶
    0x0726: ('𝐷', frozenset(['a79b48c6dba5'])),  # 𝐷
    0x0727: ('𝐸', frozenset(['3136e0e213c2'])),  # 𝐸
    0x0728: ('𝐹', frozenset(['a7a5024647e3'])),  # 𝐹
    0x072A: ('𝐻', frozenset(['e3e5e7587526'])),  # 𝐻
    0x072B: ('𝐼', frozenset(['bf66aa2d8e3a'])),  # 𝐼
    0x072C: ('𝐽', frozenset(['2b91733555c0'])),  # 𝐽
    0x072D: ('𝐾', frozenset(['12739c74695d'])),  # 𝐾
    0x072E: ('𝐿', frozenset(['723405237d01'])),  # 𝐿
    0x072F: ('𝑀', frozenset(['03ecfcc7930e'])),  # 𝑀
    0x0730: ('𝑁', frozenset(['a7bd636f2404'])),  # 𝑁
    0x0731: ('𝑂', frozenset(['e91fdc5bbf14'])),  # 𝑂
    0x0732: ('𝑃', frozenset(['dd996f15257a'])),  # 𝑃
    0x0734: ('𝑅', frozenset(['ce7cbb16a3be'])),  # 𝑅
    0x0735: ('𝑆', frozenset(['028ac4d9a320'])),  # 𝑆
    0x0736: ('𝑇', frozenset(['e818f6a71ac3'])),  # 𝑇
    0x0738: ('𝑉', frozenset(['c72dce18544f'])),  # 𝑉
    0x0739: ('𝑊', frozenset(['12453039653b'])),  # 𝑊
    0x073A: ('𝑋', frozenset(['2e62ec47fa65'])),  # 𝑋
    0x073B: ('𝑌', frozenset(['bc320580c98d'])),  # 𝑌
    0x073C: ('𝑍', frozenset(['e416aa270613'])),  # 𝑍
    0x073D: ('𝑎', frozenset(['99c2ad8cf335'])),  # 𝑎
    0x073E: ('𝑏', frozenset(['643d3ff1b17f'])),  # 𝑏
    0x073F: ('𝑐', frozenset(['eb0a796e3582'])),  # 𝑐
    0x0740: ('𝑑', frozenset(['f871af999213'])),  # 𝑑
    0x0741: ('𝑒', frozenset(['4e868c817737'])),  # 𝑒
    0x0742: ('𝑓', frozenset(['13801e944e81'])),  # 𝑓
    0x0743: ('𝑔', frozenset(['db829c316b8b'])),  # 𝑔
    0x0744: ('ℎ', frozenset(['4b6d20f99fa4'])),  # ℎ
    0x0745: ('𝑖', frozenset(['a9221ee55126'])),  # 𝑖
    0x0746: ('𝑗', frozenset(['7e240d49c0f3'])),  # 𝑗
    0x0747: ('𝑘', frozenset(['8f28d7ad72bc'])),  # 𝑘
    0x0748: ('𝑙', frozenset(['20cf79473432'])),  # 𝑙
    0x0749: ('𝑚', frozenset(['aa00eec5970d'])),  # 𝑚
    0x074A: ('𝑛', frozenset(['0a8f278baece'])),  # 𝑛
    0x074B: ('𝑜', frozenset(['38cb007da0a4'])),  # 𝑜
    0x074C: ('𝑝', frozenset(['366b68d0268e'])),  # 𝑝
    0x074D: ('𝑞', frozenset(['0e8dca1f1769'])),  # 𝑞
    0x074E: ('𝑟', frozenset(['72201d176dcc'])),  # 𝑟
    0x074F: ('𝑠', frozenset(['0a33d7474f53'])),  # 𝑠
    0x0750: ('𝑡', frozenset(['ae124c02ad61'])),  # 𝑡
    0x0751: ('𝑢', frozenset(['ae56fdb70735'])),  # 𝑢
    0x0752: ('𝑣', frozenset(['6844fa4f5465'])),  # 𝑣
    0x0753: ('𝑤', frozenset(['dfa71c09f939'])),  # 𝑤
    0x0754: ('𝑥', frozenset(['f96901c30c17'])),  # 𝑥
    0x0755: ('𝑦', frozenset(['528dc0ad8773'])),  # 𝑦
    0x0756: ('𝑧', frozenset(['c8b295807063'])),  # 𝑧
    0x07E8: ('𝜋', frozenset(['2f3c3a723c2f'])),  # 𝜋
    0x086D: ('𝑨', frozenset(['43ea6d93e879'])),  # 𝑨
    0x086E: ('𝑩', frozenset(['477463ad251b'])),  # 𝑩
    0x086F: ('𝑪', frozenset(['113eae175f22'])),  # 𝑪
    0x0878: ('𝑳', frozenset(['fffddb667348'])),  # 𝑳
    0x0879: ('𝑴', frozenset(['fab293346144'])),  # 𝑴
    0x0887: ('𝒂', frozenset(['f86dfae5dc94'])),  # 𝒂
    0x0888: ('𝒃', frozenset(['589c5de9431c'])),  # 𝒃
    0x0889: ('𝒄', frozenset(['613946449279'])),  # 𝒄
    0x0891: ('𝒌', frozenset(['1a1c4b73707d'])),  # 𝒌
    0x0893: ('𝒎', frozenset(['731201017894'])),  # 𝒎
    0x0894: ('𝒏', frozenset(['f7ef4ce1c57d'])),  # 𝒏
    0x0896: ('𝒑', frozenset(['76eb783cdd5e'])),  # 𝒑
    0x089A: ('𝒕', frozenset(['0138759cc15c'])),  # 𝒕
    0x089E: ('𝒙', frozenset(['44a33f208107'])),  # 𝒙
    0x089F: ('𝒚', frozenset(['7915052fefa0'])),  # 𝒚
    0x0AD9: ('𝟎', frozenset(['70a31eb001c9'])),  # 𝟎
    0x0ADA: ('𝟏', frozenset(['20973f932356'])),  # 𝟏
    0x0ADB: ('𝟐', frozenset(['b953bf38161f'])),  # 𝟐
    0x0ADC: ('𝟑', frozenset(['d778562b7806'])),  # 𝟑
    0x0ADD: ('𝟒', frozenset(['baa204fa1294'])),  # 𝟒
    0x0ADE: ('𝟓', frozenset(['498092a69ffd'])),  # 𝟓
    0x0ADF: ('𝟔', frozenset(['aaa1eb954402'])),  # 𝟔
    0x0AE0: ('𝟕', frozenset(['970020b43d5f'])),  # 𝟕
    0x0AE1: ('𝟖', frozenset(['cda8ca08de08'])),  # 𝟖
    0x0AE2: ('𝟗', frozenset(['9a405e1c5506'])),  # 𝟗
    0x0B34: ('0', frozenset(['52bccc0b7dd5'])),  # 0
    0x0B35: ('1', frozenset(['dfed4e4597a5'])),  # 1
    0x0B36: ('2', frozenset(['09fc6abcc36a'])),  # 2
    0x0B37: ('3', frozenset(['84ae118d5660'])),  # 3
    0x0B38: ('4', frozenset(['52f8fa0d196c'])),  # 4
    0x0B39: ('5', frozenset(['e36454328cfc'])),  # 5
    0x0B3A: ('6', frozenset(['8b2d841b9cc7'])),  # 6
    0x0B3B: ('7', frozenset(['2d934f572acf'])),  # 7
    0x0B3C: ('8', frozenset(['48c76cb83381'])),  # 8
    0x0B3D: ('9', frozenset(['6c61dbf1d953'])),  # 9
    0x0B3E: ('+', frozenset(['5e9a162bd328'])),  # +
    0x0B3F: ('−', frozenset(['6b07ce8ca651'])),  # −
    0x0BBA: ('𝐴', frozenset(['d7ab9720d6ef'])),  # 𝐴
    0x0BD4: ('𝑎', frozenset(['b85e345db489'])),  # 𝑎
    0x0BD5: ('𝑏', frozenset(['ca945723a61b'])),  # 𝑏
    0x0BD6: ('𝑐', frozenset(['2fa36059ae42'])),  # 𝑐
    0x0BD7: ('𝑑', frozenset(['f264dedb303e'])),  # 𝑑
    0x0BD9: ('𝑓', frozenset(['cf2b545549d5'])),  # 𝑓
    0x0BDA: ('𝑔', frozenset(['de1929d55d36'])),  # 𝑔
    0x0BDB: ('ℎ', frozenset(['6e1252e4203c'])),  # ℎ
    0x0BDF: ('𝑙', frozenset(['f5627119a79f'])),  # 𝑙
    0x0BE0: ('𝑚', frozenset(['232ced070eae'])),  # 𝑚
    0x0BE1: ('𝑛', frozenset(['f2034792a8ae'])),  # 𝑛
    0x0BE3: ('𝑝', frozenset(['f210d2d181e6'])),  # 𝑝
    0x0BE4: ('𝑞', frozenset(['9ced28725c97'])),  # 𝑞
    0x0BE5: ('𝑟', frozenset(['80f38d396183'])),  # 𝑟
    0x0BE6: ('𝑠', frozenset(['ab8dde3e929f'])),  # 𝑠
    0x0BE7: ('𝑡', frozenset(['49bdcf13c9af'])),  # 𝑡
    0x0BEB: ('𝑥', frozenset(['74b82b9bbc74'])),  # 𝑥
    0x0BEC: ('𝑦', frozenset(['24665a4f1dce'])),  # 𝑦
    0x0BED: ('𝑧', frozenset(['adcca90a9102'])),  # 𝑧
    0x0C2C: ('0', frozenset(['ce9c8c3a52b2'])),  # 0
    0x0C2D: ('1', frozenset(['210f86d58ceb'])),  # 1
    0x0C2E: ('2', frozenset(['c865105fcf2c'])),  # 2
    0x0C2F: ('3', frozenset(['7622bf3789c9'])),  # 3
    0x0D45: ('+', frozenset(['f0a5f044a82e'])),  # +
    0x0D46: ('−', frozenset(['17b377acce83'])),  # −
    0x0D48: ('×', frozenset(['43a6d7868956'])),  # ×
    0x0D4A: ('÷', frozenset(['a87c2315e209'])),  # ÷
    0x0D4C: ('=', frozenset(['96e9621ae8e8'])),  # =
    0x0D4D: ('≠', frozenset(['67991606a4ea'])),  # ≠
    0x0D4E: ('≈', frozenset(['a73536832046'])),  # ≈
    0x0D4F: ('<', frozenset(['c0ca5d2804e8'])),  # <
    0x0D50: ('>', frozenset(['556288b11fe5'])),  # >
    0x0D51: ('≤', frozenset(['876b281679a6'])),  # ≤
    0x0D52: ('≥', frozenset(['d8248110785d'])),  # ≥
    0x0D6B: ('(', frozenset(['a1b914c13325'])),  # (
    0x0D6C: ('(', frozenset(['b3cede428a3f'])),  # (
    0x0D6F: (')', frozenset(['73033b05b15a'])),  # )
    0x0D70: (')', frozenset(['55e061518ea8'])),  # )
    0x123A: ('(', frozenset(['42b868db8105'])),  # (
    0x123B: (')', frozenset(['bccd5326357d'])),  # )
    0x123C: ('{', frozenset(['5383462d6f41'])),  # {
    0x123D: ('}', frozenset(['5ff85a49e40f'])),  # }
    0x1240: ('(', frozenset(['a5cc36b18271'])),  # (
    0x1241: (')', frozenset(['5d1ac63e1d22'])),  # )
    # Added after the job 060 last reviewer, when a glyph no table in the file confirms became unread: the glyphs of the
    # practice files that no Unicode table leads to (size variants and Word's own symbols), drawn and checked by eye.
    0x03BE: ('√', frozenset(['1f11e990c9f0'])),  # √ (wmcs-integers)
    0x05F5: ('∴', frozenset(['838377a803d2'])),  # ∴ (wmcs-algebra)
    0x0652: ('⊕', frozenset(['ab82d51945b9'])),  # ⊕ (wmcs-integers)
    0x065A: ('⊝', frozenset(['efc560ba3daa'])),  # ⊝ (wmcs-integers)
    0x0D24: ('\u0305', frozenset(['850e0ed67e47'])),  # the long bar over a root (umsmp-6ch6, umsmp-8ch7; kpu-decimals's map says U+FFFD)
    0x0DA5: ('√', frozenset(['6d177ae454e6'])),  # a taller √ (umsmp-8ch7)
    0x0DA7: ('√', frozenset(['42697fff3890'])),  # a still taller √ (umsmp-8ch7)
}
FINGERPRINT_DIGITS = 12


def _drawing_bytes(tables: dict[bytes, bytes], number: int) -> bytes:
    head, loca, glyf = tables.get(b"head", b""), tables.get(b"loca", b""), tables.get(b"glyf", b"")
    if len(head) < 52:
        return b""
    if int.from_bytes(head[50:52], "big"):
        start, end = int.from_bytes(loca[4 * number:4 * number + 4], "big"), int.from_bytes(loca[4 * number + 4:4 * number + 8], "big")
    else:
        start, end = 2 * int.from_bytes(loca[2 * number:2 * number + 2], "big"), 2 * int.from_bytes(loca[2 * number + 2:2 * number + 4], "big")
    if not start < end <= len(glyf):
        return b""
    return glyf[start:end]


def fingerprint(drawing: bytes) -> str:
    return hashlib.md5(drawing).hexdigest()[:FINGERPRINT_DIGITS]


def _numbers(descendant, codes) -> dict[int, int]:
    """code -> glyph number, through the font's /CIDToGIDMap (none or /Identity: the code is the number)."""
    numbers = descendant.get("/CIDToGIDMap")
    numbers = numbers.get_object() if numbers is not None else None
    if not hasattr(numbers, "get_data"):
        return {code: code for code in codes}
    data = numbers.get_data()
    return {code: int.from_bytes(data[2 * code:2 * code + 2], "big") for code in codes if 2 * code + 2 <= len(data)}


def _is_cambria_math(base_font: str) -> bool:
    return "cambriamath" in base_font.split("+")[-1].replace(" ", "").replace("-", "").lower()


def _font_tables(base_font: str, descendant) -> dict[bytes, bytes] | None:
    """The font file's tables when this is a Cambria Math TrueType font, else None."""
    if not _is_cambria_math(base_font):
        return None
    descriptor = descendant.get("/FontDescriptor")
    descriptor = descriptor.get_object() if descriptor is not None else {}
    if str(descendant.get("/Subtype")) != "/CIDFontType2" or "/FontFile2" not in descriptor:
        return None
    try:
        return dict(_tables(descriptor["/FontFile2"].get_object().get_data()))
    except Exception:                  # a broken font file says nothing
        return None


def drawn(base_font: str, descendant, codes) -> dict[int, str]:
    """code -> character, for the codes of a Cambria Math font whose glyph number and drawing both match KNOWN."""
    tables = _font_tables(base_font, descendant)
    if tables is None:
        return {}
    try:
        out = {}
        for code, number in _numbers(descendant, codes).items():
            known = KNOWN.get(number)
            if known is None:
                continue
            drawing = _drawing_bytes(tables, number)
            # a drawing built from other drawings (a negative contour count) could point anywhere: never trusted
            if len(drawing) >= 10 and int.from_bytes(drawing[:2], "big", signed=True) >= 0 and fingerprint(drawing) in known[1]:
                out[code] = known[0]
        return out
    except Exception:                  # a broken font file says nothing
        return {}


def unchecked(base_font: str, descendant, chars: dict[int, str], checked, same) -> tuple[frozenset[int], frozenset[int]]:
    """(codes of a Cambria Math font whose character only Word's map names, codes the file says are math letters).

    Word's map for this font is known to name the wrong letter or digit, so a code is read only when something in the
    file agrees: its drawing was checked against KNOWN (the codes in checked), a Unicode table in the file leads from the
    map's character to that very drawing, or the drawing's own name is that character. Word's own cut-down font has no
    character table at all; other files keep only a Mac table, or a Unicode table that leaves out the math letters. A
    Cambria Math font that is not in the file as TrueType cannot agree with anything. Spaces stay as they are.
    The second set: the file's own table or name says the drawing is a slanted math letter (𝑘) where the map may say a
    plain k; such a letter is a variable, never part of a unit word."""
    if not _is_cambria_math(base_font):
        return frozenset(), frozenset()
    wanted = {code: ch for code, ch in chars.items() if code not in checked and ch.strip()}
    tables = _font_tables(base_font, descendant)
    if tables is None:
        return frozenset(wanted), frozenset()
    try:
        maps = _code_maps(tables.get(b"cmap", b"")) if b"cmap" in tables else {}
        plain = [m for (platform, form), m in maps.items() if platform == 0 or (platform, form) in ((3, 1), (3, 10))]
        names = _drawing_names(tables.get(b"post", b""))
        numbers = _numbers(descendant, wanted)
        disputed, slanted = set(), set()
        for code, ch in wanted.items():
            number = numbers.get(code)
            says = _file_says(number, plain, names)
            if not _agrees(ch, number, plain, says, same):
                disputed.add(code)
            if any(_math_letter(k) for k in says):
                slanted.add(code)
        return frozenset(disputed), frozenset(slanted)
    except Exception:                  # a broken table: nothing in the file agrees
        return frozenset(wanted), frozenset()


def _file_says(number: int | None, plain: list[bytes], names: dict[int, str]) -> set[str]:
    """The characters the font file itself gives a drawing: from its Unicode tables and its own name."""
    if number is None:
        return set()
    says = {k for m in plain for _, k in _characters(m, {number})}
    named = GLYPH_NAMES.get(names.get(number, ""))
    return says | {named} if named is not None else says


def _agrees(ch: str, number: int | None, plain: list[bytes], says: set[str], same) -> bool:
    """The file itself says the drawing is ch: a Unicode table leads to it from ch (or from ch's slanted or bold form), or
    its own name is ch."""
    if number is None or len(ch) != 1:
        return False
    return any(_drawing(m, ord(ch)) == number for m in plain) or any(same(k, ch) for k in says)


def _math_letter(ch: str) -> bool:
    return len(ch) == 1 and ("\U0001d400" <= ch <= "\U0001d6a5" or ch == "\u210e") and ch.isalpha()
