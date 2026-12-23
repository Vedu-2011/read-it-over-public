"""Pictures of the worst DEV-3 cases: a crop of the page with the AI label box (green) and the engine's box (red)."""
from __future__ import annotations

from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw

SCALE = 3            # render at 3x (216 dpi)
PAD = 18             # points of page shown around the boxes
MAX_WIDTH = 900      # pixels
GREEN = (22, 140, 70)
RED = (200, 40, 40)


def _box_px(mapper, box):
    x0, y0, x1, y1 = box
    points = [mapper.to_bitmap(x, y) for x in (x0, x1) for y in (y0, y1)]
    xs, ys = zip(*points, strict=True)
    return min(xs), min(ys), max(xs), max(ys)


def draw_case(pdf, case: dict, out: Path) -> Path:
    label, reading = case["label"], case["reading"]
    boxes = [label["bbox"]] + ([reading["bbox"]] if reading else [])
    area = [min(b[0] for b in boxes) - PAD, min(b[1] for b in boxes) - PAD,
            max(b[2] for b in boxes) + PAD, max(b[3] for b in boxes) + PAD]
    page = pdf[label["page"] - 1]
    bitmap = page.render(scale=SCALE)
    try:
        mapper = bitmap.get_posconv(page)
        image = bitmap.to_pil().convert("RGB")
        draw = ImageDraw.Draw(image)
        draw.rectangle(_box_px(mapper, label["bbox"]), outline=GREEN, width=3)
        if reading:
            draw.rectangle(_box_px(mapper, reading["bbox"]), outline=RED, width=3)
        left, top, right, bottom = _box_px(mapper, area)
        crop = image.crop((max(0, left), max(0, top), min(image.width, right), min(image.height, bottom)))
    finally:
        bitmap.close()
        page.close()
    if crop.width > MAX_WIDTH:
        crop = crop.resize((MAX_WIDTH, round(crop.height * MAX_WIDTH / crop.width)), Image.LANCZOS)
    out.parent.mkdir(parents=True, exist_ok=True)
    crop.save(out, optimize=True)
    return out


def draw_cases(cases: list[dict], folder: Path, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("worst-*.png"):   # this script's own output only, rebuilt every run
        old.unlink()
    paths = []
    for n, case in enumerate(cases, 1):
        pdf = pdfium.PdfDocument(str(folder / f"{case['label']['doc']}.pdf"))
        try:
            paths.append(draw_case(pdf, case, out_dir / f"worst-{n:02d}.png"))
        finally:
            pdf.close()
    return paths
