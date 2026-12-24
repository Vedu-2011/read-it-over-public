"""Makes drawn.pdf: a made-up worksheet whose math is drawn, not typed, for the tests of "I can't read 4 spots".
Needs pypdf and pillow: python make_drawn.py. Nothing here comes from a real worksheet.
Page 1: one typed fraction the app reads and four spots drawn as outlines, the way some programs save an equation.
Page 2: a sum saved as a small picture, and a logo. Page 3: typed, with a bullet and an answer line: nothing to say.
Page 4: page 1's fraction on a page that is turned a quarter.
And drawn-stuck.pdf: a drawn fraction no tag can go around."""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from pypdf import PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, StreamObject

here = Path(__file__).parent
w = PdfWriter()
helv = w._add_object(DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"), NameObject("/Encoding"): NameObject("/WinAnsiEncoding")}))
PX = 48                                                    # letters are traced at this many pixels
FONT = ImageFont.load_default(PX)


def text(x, y, s, size=14):
    return f"BT /F1 {size} Tf {x} {y} Td ({s}) Tj ET\n"


def loops(ch):
    """the outline of one letter: closed loops of corner points, in pixels"""
    im = Image.new("L", (PX * 2, PX * 2), 0)
    ImageDraw.Draw(im).text((10, 10), ch, fill=255, font=FONT)
    on = {(x, y) for x in range(PX * 2) for y in range(PX * 2) if im.getpixel((x, y)) > 127}
    step = {}
    for x, y in on:                                        # every edge between ink and paper, ink on the left
        for a, b, out in (((x, y), (x + 1, y), (x, y - 1)), ((x + 1, y), (x + 1, y + 1), (x + 1, y)),
                          ((x + 1, y + 1), (x, y + 1), (x, y + 1)), ((x, y + 1), (x, y), (x - 1, y))):
            if out not in on:
                step.setdefault(a, []).append(b)
    found = []
    while step:
        start = at = next(iter(step))
        loop = [start]
        while True:
            to = step[at].pop()
            if not step[at]:
                del step[at]
            if to == start:
                break
            loop.append(to)
            at = to
        found.append(loop)
    return found


def fewer(loop, off=0.8):
    """the same outline with fewer points: none is left out that is more than `off` pixels from the line without it"""
    def thin(pts):
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        long = max(((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5, 1e-9)
        far, k = max((abs((x1 - x0) * (y0 - y) - (x0 - x) * (y1 - y0)) / long, k) for k, (x, y) in enumerate(pts))
        return [pts[0], pts[-1]] if far <= off else thin(pts[:k + 1])[:-1] + thin(pts[k:])
    half = len(loop) // 2
    return thin(loop[:half + 1])[:-1] + thin(loop[half:] + loop[:1])[:-1]


def drawn(x, y, s, size=11):
    """words drawn as filled outlines: ink, but no letters under it. Gives the drawing and its width."""
    out, scale, x0 = "", size / PX, x
    base = FONT.getbbox("8", anchor="ls")[1]
    top = FONT.getbbox("8")[1] - base
    for ch in s:
        if ch != " ":
            path = ""
            for loop in loops(ch):
                pts = [(x + (px - 10) * scale, y - (py - 10 - top) * scale) for px, py in fewer(loop)]
                path += "{:.2f} {:.2f} m ".format(*pts[0]) + "".join("{:.2f} {:.2f} l ".format(*p) for p in pts[1:]) + "h "
            out += path + "f*\n"
        x += FONT.getlength(ch) * scale
    return out, x - x0


def fraction(x, y, top, bottom, size=11):
    a, wa = drawn(0, 0, top, size)
    b, wb = drawn(0, 0, bottom, size)
    wide = max(wa, wb)
    return (drawn(x + (wide - wa) / 2, y + 7, top, size)[0] + drawn(x + (wide - wb) / 2, y - 8, bottom, size)[0]
            + f"{x - 1:.2f} {y + 3.4:.2f} {wide + 2:.2f} 0.7 re f\n"), wide


def add(content, pictures=None, turn=0):
    page = w.add_blank_page(612, 792)
    s = StreamObject()
    s.set_data(content.encode("latin-1"))
    page[NameObject("/Contents")] = w._add_object(s)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): helv}),
        NameObject("/XObject"): DictionaryObject({NameObject(k): v for k, v in (pictures or {}).items()})})
    if turn:
        page.rotate(turn)


def picture(im):
    s = StreamObject()
    s.set_data(im.tobytes())
    for k, v in {"/Type": NameObject("/XObject"), "/Subtype": NameObject("/Image"), "/Width": NumberObject(im.width),
                 "/Height": NumberObject(im.height), "/BitsPerComponent": NumberObject(8),
                 "/ColorSpace": NameObject("/DeviceGray" if im.mode == "L" else "/DeviceRGB")}.items():
        s[NameObject(k)] = v
    return w._add_object(s.flate_encode())


def mixed(x, y):
    one, wide = drawn(x, y, "2", 14)
    return one + fraction(x + wide + 2, y + 1, "1", "4")[0]


typed = text(300, 609, "3") + text(300, 589, "8") + "298 603.6 12 0.9 re f\n"
add(text(72, 720, "Recipes and fractions", 20) + text(72, 680, "1. A cake needs") + mixed(182, 680) + text(216, 680, "cups of flour.")
    + text(72, 640, "2. Sam pours") + fraction(164, 640, "3", "4")[0] + text(186, 640, "cup of milk into the bowl.")
    + text(72, 600, "3. Which fraction is larger than") + typed
    + text(72, 550, "4. Add.") + fraction(140, 550, "5", "6")[0] + drawn(151, 551, "+", 11)[0] + fraction(161, 550, "2", "3")[0]
    + drawn(172, 551, "=", 11)[0] + text(72, 500, "5. Write") + drawn(134, 500, "36", 14)[0] + text(158, 500, "as a product of two numbers."))

sum_ = Image.new("L", (420, 90), 255)
ImageDraw.Draw(sum_).text((16, 8), "x + 25 = 80", fill=0, font=ImageFont.load_default(64))
logo = Image.new("RGB", (120, 120), (255, 255, 255))
d = ImageDraw.Draw(logo)
d.ellipse((6, 6, 114, 114), fill=(30, 110, 90))
d.ellipse((40, 40, 80, 80), fill=(250, 220, 120))
add(text(72, 720, "Solve for x", 20) + text(72, 680, "1. Find x in this sum.") + "q 105 0 0 22.5 90 640 cm /Sum Do Q\n"
    + text(72, 600, "2. Explain how you found it.") + "q 30 0 0 30 500 700 cm /Logo Do Q\n",
    {"/Sum": picture(sum_), "/Logo": picture(logo)})

add(text(72, 720, "Think about it", 20) + "75 684 m 75 686 73 688 71 688 c 69 688 67 686 67 684 c 67 682 69 680 71 680 c 73 680 75 682 75 684 c f\n"
    + text(84, 680, "Tell a friend what a fraction is.") + "72 640 300 0.8 re f\n")

add(text(72, 720, "One more", 20) + text(72, 680, "Sam pours") + fraction(150, 680, "3", "4")[0] + text(172, 680, "cup of milk."), turn=90)

w.write(here / "drawn.pdf")

# drawn-stuck.pdf: the same kind of fraction, but the whole line sits in one placed drawing with its typed words,
# so no tag can go around the fraction alone. The words for it can only go in the web copy.
w = PdfWriter()
helv = w._add_object(DictionaryObject(helv.get_object()))
form = StreamObject()
form.set_data((text(0, 8, "Pour") + fraction(40, 8, "3", "4")[0] + text(62, 8, "cup of milk.")).encode("latin-1"))
for k, v in {"/Type": NameObject("/XObject"), "/Subtype": NameObject("/Form"), "/BBox": ArrayObject([NumberObject(n) for n in (0, -10, 200, 40)]),
             "/Resources": DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): helv})})}.items():
    form[NameObject(k)] = v
add(text(72, 720, "One line in one drawing", 20) + "q 1 0 0 1 72 640 cm /Line Do Q\n", {"/Line": w._add_object(form)})
w.write(here / "drawn-stuck.pdf")
