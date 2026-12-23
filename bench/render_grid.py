"""Render a page as a picture with a labeled point grid, for labeling by eye (picture only, no text read).
Usage: render_grid.py <pdf> <page 1-based> <out.png>. Grid labels are PDF points, origin bottom-left."""
import sys
import pymupdf

pdf_path, page_no, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
SCALE = 1.6
with pymupdf.open(pdf_path) as pdf:
    page = pdf[page_no - 1]
    h, w = page.rect.height, page.rect.width
    for x in range(0, int(w), 50):
        page.draw_line((x, 0), (x, h), color=(0.85, 0.2, 0.2), width=0.3)
        page.insert_text((x + 1, 8), str(x), fontsize=6, color=(0.85, 0.2, 0.2))
    for y in range(0, int(h), 50):
        py = h - y
        page.draw_line((0, py), (w, py), color=(0.2, 0.2, 0.85), width=0.3)
        page.insert_text((1, py - 1), str(y), fontsize=6, color=(0.2, 0.2, 0.85))
    page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE)).save(out)
