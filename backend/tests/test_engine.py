import io
import math
import os
import tempfile

from PIL import Image

from extractor.engine import ColorExtractionEngine


def _create_two_color_svg(path: str):
    svg = """<svg width="100" height="100" xmlns="http://www.w3.org/2000/svg">
  <rect x="0" y="0" width="50" height="100" fill="#FF0000" />
  <rect x="50" y="0" width="50" height="100" fill="#00FF00" />
</svg>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(svg)


def _create_two_color_png(path: str):
    img = Image.new("RGB", (100, 100), (255, 0, 0))
    for x in range(50, 100):
        for y in range(0, 100):
            img.putpixel((x, y), (0, 255, 0))
    img.save(path, format="PNG")


def _create_two_color_pdf(path: str):
    # Create simple PDF with two colored rectangles using PyMuPDF
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=200, height=100)
    red = (1, 0, 0)
    green = (0, 1, 0)
    page.draw_rect(fitz.Rect(0, 0, 100, 100), color=red, fill=red)
    page.draw_rect(fitz.Rect(100, 0, 200, 100), color=green, fill=green)
    doc.save(path)
    doc.close()


def test_svg_two_colors_exact():
    engine = ColorExtractionEngine()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "two_colors.svg")
        _create_two_color_svg(path)
        with open(path, "rb") as f:
            data = f.read()
        colors = engine.extract_from_bytes(data, filename="two_colors.svg")
        # For a clean SVG logo we expect exactly two dominant colors
        assert len(colors) == 2


def test_pdf_two_colors_exact():
    engine = ColorExtractionEngine()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "two_colors.pdf")
        _create_two_color_pdf(path)
        with open(path, "rb") as f:
            data = f.read()
        colors = engine.extract_from_bytes(data, filename="two_colors.pdf")
        # We expect two main colors; small variations should be merged
        assert len(colors) == 2


def test_png_delta_e_threshold():
    engine = ColorExtractionEngine()
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "two_colors.png")
        _create_two_color_png(path)
        with open(path, "rb") as f:
            data = f.read()
        colors = engine.extract_from_bytes(data, filename="two_colors.png")
        assert len(colors) == 2
        # Percentages should be roughly 50/50
        percentages = sorted(c["percentage"] for c in colors)
        assert math.isclose(percentages[0], 50.0, rel_tol=0.2)
        assert math.isclose(percentages[1], 50.0, rel_tol=0.2)


def test_no_duplicate_shades():
    engine = ColorExtractionEngine()
    # Image with slight variations of the same color should collapse to 1
    img = Image.new("RGB", (100, 10))
    for x in range(100):
        # Vary green slightly across the width
        g = 200 + (x % 5)
        img.putpixel((x, 0), (0, g, 0))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    data = buf.getvalue()

    colors = engine.extract_from_bytes(data, filename="variations.png")
    # Due to ΔE-based merging, multiple similar greens should not appear separately
    assert len(colors) <= 3


