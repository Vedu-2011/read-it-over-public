"""Makes the small PDFs the bad-case tests use. Run once: FORGE_PY extension/tests/fixtures/make.py
(needs pypdf, pypdfium2 and Pillow; the outputs are committed, so the tests themselves need no Python)."""
import io
from pathlib import Path

import pypdf
import pypdfium2
from PIL import Image

HERE = Path(__file__).parent
SAMPLE = HERE.parents[2] / "web" / "public" / "samples" / "ny2023-grade3-page9.pdf"

# 1. Locked with a password (the sample page, password "class").
w = pypdf.PdfWriter(clone_from=str(SAMPLE))
w.encrypt(user_password="class", owner_password="class-owner", algorithm="AES-128")
with open(HERE / "locked.pdf", "wb") as f:
    w.write(f)

# 2. Scanned: the same page as one grey picture, no text inside.
page = pypdfium2.PdfDocument(str(SAMPLE))[0]
img = page.render(scale=1.2).to_pil().convert("L")
img.save(HERE / "scanned.pdf", "PDF", resolution=86)

# 3. No math: one line of plain words, written by hand so nothing else is in the file.
text = b"BT /F1 18 Tf 72 700 Td (Field trip forms are due on Friday. Bring a water bottle.) Tj ET"
objs = [
    b"<< /Type /Catalog /Pages 2 0 R >>",
    b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
    b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
    b"<< /Length %d >>\nstream\n" % len(text) + text + b"\nendstream",
    b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
]
out = io.BytesIO()
out.write(b"%PDF-1.4\n")
offsets = []
for i, o in enumerate(objs, 1):
    offsets.append(out.tell())
    out.write(b"%d 0 obj\n" % i + o + b"\nendobj\n")
xref = out.tell()
out.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1))
for off in offsets:
    out.write(b"%010d 00000 n \n" % off)
out.write(b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref))
(HERE / "no-math.pdf").write_bytes(out.getvalue())
print("wrote locked.pdf, scanned.pdf, no-math.pdf")

# 4. Already tagged: the sample page with its own reading tags (a structure tree and /StructParents on the page),
# the kind of file the engine does not write over yet (report.pages_already_tagged).
w = pypdf.PdfWriter(clone_from=str(SAMPLE))
root = w._root_object
tree = pypdf.generic.DictionaryObject({
    pypdf.generic.NameObject("/Type"): pypdf.generic.NameObject("/StructTreeRoot"),
    pypdf.generic.NameObject("/K"): pypdf.generic.ArrayObject(),
})
root[pypdf.generic.NameObject("/StructTreeRoot")] = w._add_object(tree)
root[pypdf.generic.NameObject("/MarkInfo")] = pypdf.generic.DictionaryObject({
    pypdf.generic.NameObject("/Marked"): pypdf.generic.BooleanObject(True)})
w.pages[0][pypdf.generic.NameObject("/StructParents")] = pypdf.generic.NumberObject(0)
with open(HERE / "tagged.pdf", "wb") as f:
    w.write(f)
print("wrote tagged.pdf")
