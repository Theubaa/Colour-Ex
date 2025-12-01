"""
PDF and AI (PDF-based) color extraction using PyMuPDF, with raster fallback.
"""

from __future__ import annotations

from typing import List
import io

import fitz  # PyMuPDF

from .utils import ColorSample, rgb_to_lab
from .raster_parser import extract_palette_from_raster


def extract_vector_colors_from_pdf(data: bytes) -> List[ColorSample]:
    """
    Extract approximate vector colors from a PDF by inspecting drawing commands.
    PyMuPDF exposes colors for drawings; we sample those.
    """
    samples: List[ColorSample] = []
    doc = fitz.open(stream=data, filetype="pdf")
    color_counter = {}

    for page in doc:
        for item in page.get_drawings():
            c = item.get("color") or item.get("fill") or item.get("stroke")
            if not c:
                continue
            # PyMuPDF returns (r,g,b) in 0-1 range
            r = int(round(c[0] * 255))
            g = int(round(c[1] * 255))
            b = int(round(c[2] * 255))
            key = (r, g, b)
            color_counter[key] = color_counter.get(key, 0) + 1

    for (r, g, b), weight in color_counter.items():
        lab = rgb_to_lab((r, g, b))
        samples.append(
            ColorSample(
                rgb=(r, g, b),
                lab=lab,
                weight=float(weight),
            )
        )

    return samples


def rasterize_pdf(data: bytes, dpi: int = 300) -> bytes:
    """
    Rasterize first page of PDF to PNG bytes at high DPI for accurate sampling.
    """
    doc = fitz.open(stream=data, filetype="pdf")
    if len(doc) == 0:
        return b""
    page = doc[0]
    zoom = dpi / 72.0
    mat = fitz.Matrix(zoom, zoom)
    pix = page.get_pixmap(matrix=mat, alpha=True)
    png_bytes = pix.tobytes("png")
    return png_bytes


def extract_palette_from_pdf(data: bytes) -> List[ColorSample]:
    """
    Combined vector + raster extraction for PDF/AI.
    """
    vector_samples: List[ColorSample] = []
    try:
        vector_samples = extract_vector_colors_from_pdf(data)
    except Exception:
        vector_samples = []

    try:
        png_data = rasterize_pdf(data)
        raster_samples = extract_palette_from_raster(png_data)
    except Exception:
        raster_samples = []

    return vector_samples + raster_samples


