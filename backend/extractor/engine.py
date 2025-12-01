"""
High-level color extraction engine that routes by file type and enforces
ΔE-based merging, de-duplication, and percentage computation.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from typing import List, Dict, Any

from .utils import (
    ColorSample,
    rgb_to_hex,
    merge_similar_colors,
    name_color,
)
from .raster_parser import extract_palette_from_raster
from .svg_parser import extract_palette_from_svg
from .pdf_parser import extract_palette_from_pdf


class ColorExtractionEngine:
    """
    Main entry point used by the FastAPI app.
    """

    def extract_from_bytes(self, data: bytes, filename: str) -> List[Dict[str, Any]]:
        ext = os.path.splitext(filename.lower())[1]

        samples: List[ColorSample] = []

        if ext == ".svg":
            samples = extract_palette_from_svg(data)
        elif ext in {".pdf", ".ai"}:
            # Many AI files are PDF-based; we treat them as such.
            samples = extract_palette_from_pdf(data)
        elif ext in {".eps", ".ps"}:
            samples = self._extract_from_eps(data)
        else:
            # Fallback: treat as raster (png, jpg, etc.)
            samples = extract_palette_from_raster(data)

        # Global ΔE-based merging to ensure no duplicate shades across strategies
        merged = merge_similar_colors(samples, max_delta_e=5.0, min_percentage=2.0)

        if not merged:
            return []

        total_weight = sum(s.weight for s in merged)

        result = []
        for s in merged:
            rgb = s.rgb
            hex_value = rgb_to_hex(rgb)
            percentage = 100.0 * s.weight / total_weight
            result.append(
                {
                    "hex": hex_value,
                    "rgb": [int(rgb[0]), int(rgb[1]), int(rgb[2])],
                    "lab": [float(s.lab[0]), float(s.lab[1]), float(s.lab[2])],
                    "percentage": round(percentage, 2),
                    "name": name_color(rgb, s.lab),
                }
            )

        # Sort by percentage descending
        result.sort(key=lambda c: c["percentage"], reverse=True)
        return result

    def _extract_from_eps(self, data: bytes) -> List[ColorSample]:
        """
        Rasterize EPS using Ghostscript then reuse raster pipeline.

        We invoke Ghostscript via subprocess to convert EPS -> PNG.
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            in_path = os.path.join(tmpdir, "input.eps")
            out_path = os.path.join(tmpdir, "output.png")
            with open(in_path, "wb") as f:
                f.write(data)

            # Ghostscript command; documented flags:
            # -dSAFER: sandboxing
            # -dBATCH -dNOPAUSE: non-interactive
            # -sDEVICE=pngalpha: RGBA PNG output
            # -r300: 300 DPI for accurate sampling
            cmd = [
                "gs",
                "-dSAFER",
                "-dBATCH",
                "-dNOPAUSE",
                "-sDEVICE=pngalpha",
                "-r300",
                f"-sOutputFile={out_path}",
                in_path,
            ]
            try:
                subprocess.run(
                    cmd,
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                return []

            if not os.path.exists(out_path):
                return []

            with open(out_path, "rb") as f:
                png_data = f.read()

        return extract_palette_from_raster(png_data)


