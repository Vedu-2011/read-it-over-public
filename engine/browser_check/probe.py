"""Browser-check probe: the smallest real edit the engine needs.

Opens a PDF with pypdf, parses one page's content operators, wraps the first
text-show block that uses a given font in a marked-content sequence, and saves
the file. The same function runs natively and inside Pyodide.
"""
import io
import time

from pypdf import PdfReader, PdfWriter
from pypdf.generic import ContentStream, DictionaryObject, NameObject, NumberObject


def wrap_first_block(pdf_bytes: bytes, page_index: int, font_name: str = "/T3_0") -> tuple[bytes, dict]:
    t0 = time.perf_counter()
    reader = PdfReader(io.BytesIO(pdf_bytes))
    writer = PdfWriter(clone_from=reader)
    writer.pdf_header = reader.pdf_header  # pypdf writes %PDF-1.3 unless told; keep the original version
    page = writer.pages[page_index]
    content = ContentStream(page.get_contents(), writer)
    ops = list(content.operations)
    n_before = len(ops)
    start = end = None
    current_font = None
    for i, (operands, op) in enumerate(ops):
        if op == b"BT":
            start, current_font = i, None
        elif op == b"Tf":
            current_font = operands[0]
        elif op in (b"Tj", b"TJ") and current_font == font_name and start is not None:
            for j in range(i, len(ops)):
                if ops[j][1] == b"ET":
                    end = j
                    break
            break
    if start is None or end is None:
        raise ValueError(f"no text block with font {font_name} on page {page_index + 1}")
    props = DictionaryObject({NameObject("/MCID"): NumberObject(0)})
    new_ops = ops[:start] + [([NameObject("/Formula"), props], b"BDC")] + ops[start:end + 1] + [([], b"EMC")] + ops[end + 1:]
    content.operations = new_ops
    page.replace_contents(content)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue(), {
        "ops_before": n_before,
        "ops_after": len(new_ops),
        "wrapped_ops": [start, end],
        "seconds_edit": round(time.perf_counter() - t0, 3),
    }


def page_operators(pdf_bytes: bytes, page_index: int) -> list[str]:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    content = reader.pages[page_index].get_contents()
    return [op.decode("latin-1") for _, op in content.operations]
