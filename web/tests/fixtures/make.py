"""Makes the small PDFs the /fix tests open. Run with pypdf, pillow, cryptography and fpdf2 installed:
python make.py ../../public/samples/ny2023-grade3-page9.pdf
Everything is made up here or is the New York page that is already the site's sample."""
import io, sys, zipfile
from pathlib import Path
from fpdf import FPDF
from PIL import Image, ImageDraw
from pypdf import PdfReader, PdfWriter

here = Path(__file__).parent
sample = PdfReader(sys.argv[1])


def scan(pages: int) -> PdfReader:
    images = []
    for k in range(pages):
        im = Image.new("L", (850, 1100), 246)
        d = ImageDraw.Draw(im)
        d.text((80, 90), f"Name ________   Practice page {k + 1}", fill=40, font_size=26)
        for i, t in enumerate(["1)  3/4 + 1/4 =", "2)  5/8 - 2/8 =", "3)  12 x 4 ="]):
            d.text((90, 220 + i * 170), t, fill=30, font_size=38)
        images.append(im.rotate(0.8, fillcolor=246))
    buf = io.BytesIO()
    images[0].save(buf, "PDF", save_all=True, append_images=images[1:], resolution=100)
    return PdfReader(buf)


def write(name: str, pages, **lock):
    w = PdfWriter()
    for p in pages:
        w.add_page(p)
    if lock:
        w.encrypt(**lock)
    w.write(here / name)


page = sample.pages[0]
write("scan.pdf", scan(2).pages)
write("mixed.pdf", [page, scan(1).pages[0], page])  # page 2 of 3 is a picture
write("password.pdf", [page], user_password="teacher", algorithm="AES-256")
write("protected.pdf", [page], user_password="", owner_password="owner", algorithm="AES-128")
write("protected-new.pdf", [page], user_password="", owner_password="owner", algorithm="AES-256")  # the newer lock
(here / "empty.pdf").write_bytes(b"")
with zipfile.ZipFile(here / "word-renamed.pdf", "w") as z:
    z.writestr("[Content_Types].xml", "<Types/>")
    z.writestr("word/document.xml", "<w:document>1/2 + 1/2</w:document>")
(here / "cut-off.pdf").write_bytes(Path(sys.argv[1]).read_bytes()[:20000])

# six lines of math printed 14 points apart, and one line as wide as the page
f = FPDF(unit="pt", format="Letter")
f.add_page()
f.set_font("Times", size=11)
f.text(50, 90, "1. Which of these number sentences are true? Look at every one before you choose your answers here.")
for k, t in enumerate(["12 \u00f7 4 = 3", "3 \u00d7 4 = 12", "12 \u00f7 3 = 4", "4 \u00d7 3 = 12", "24 \u00f7 6 = 4", "6 \u00d7 4 = 24"]):
    f.text(90, 120 + 14 * k, t)
f.text(50, 260, " + ".join(str(n) for n in range(101, 124)) + " = 2576")
f.output(str(here / "crowded.pdf"))

# a state test's shape: a cover, a page of directions and a picture come before the first page with math
f = FPDF(unit="pt", format="Letter")
for title, words in [
    ("Practice Test", "Grade 3 math. Made up for a test of this site."),
    ("Directions", "Read each question. Think before you choose. You may use a ruler."),
]:
    f.add_page()
    f.set_font("Helvetica", size=30)
    f.text(60, 200, title)
    f.set_font("Helvetica", size=13)
    f.text(60, 240, words)
write("cover.pdf", [*PdfReader(io.BytesIO(bytes(f.output()))).pages, scan(1).pages[0], page, page])
