"""
SVG color extraction.

We parse XML to collect fill/stroke colors, and fall back to rasterization via CairoSVG
for robustness when encountering gradients, patterns, or complex structures.
"""

from __future__ import annotations

from typing import List
import io
import re
import xml.etree.ElementTree as ET

import cairosvg

from .utils import ColorSample, rgb_to_lab
from .raster_parser import extract_palette_from_raster

COLOR_RE = re.compile(
    r"#([0-9a-fA-F]{6})"
)


def parse_svg_colors(svg_data: bytes) -> List[ColorSample]:
    """
    Parse basic vector colors from SVG fill/stroke attributes.
    """
    try:
        root = ET.fromstring(svg_data)
    except ET.ParseError:
        return []

    # SVG namespace handling
    # Strip namespaces for easier traversal
    for elem in root.iter():
        if "}" in elem.tag:
            elem.tag = elem.tag.split("}", 1)[1]

    color_counter = {}

    def add_color(hex_str: str):
        if not hex_str:
            return
        m = COLOR_RE.search(hex_str)
        if not m:
            return
        hex_color = "#" + m.group(1).upper()
        color_counter[hex_color] = color_counter.get(hex_color, 0) + 1

    for elem in root.iter():
        for attr in ("fill", "stroke", "stop-color"):
            val = elem.attrib.get(attr)
            if val:
                add_color(val)

        style = elem.attrib.get("style")
        if style:
            for part in style.split(";"):
                if ":" in part:
                    k, v = part.split(":", 1)
                    if k.strip() in {"fill", "stroke", "stop-color"}:
                        add_color(v.strip())

    samples: List[ColorSample] = []
    for hex_color, weight in color_counter.items():
        r = int(hex_color[1:3], 16)
        g = int(hex_color[3:5], 16)
        b = int(hex_color[5:7], 16)
        lab = rgb_to_lab((r, g, b))
        samples.append(
            ColorSample(
                rgb=(r, g, b),
                lab=lab,
                weight=float(weight),
            )
        )

    return samples


def rasterize_svg(svg_data: bytes, scale: float = 4.0) -> bytes:
    """
    Rasterize SVG to PNG bytes using CairoSVG.
    A higher scale improves sampling accuracy for fine details.
    """
    png_bytes = cairosvg.svg2png(bytestring=svg_data, scale=scale)
    return png_bytes


def extract_palette_from_svg(svg_data: bytes) -> List[ColorSample]:
    """
    Combined strategy:
    - Try vector color parsing first for clean logos.
    - Additionally rasterize and run raster extraction to capture gradients/antialiasing.
    - Merge via ΔE in the engine (since raster parser already merges).
    """
    # Primary: vector-based colors
    vector_samples = parse_svg_colors(svg_data)

    # Fallback/augment: rasterization
    try:
        png_data = rasterize_svg(svg_data)
        raster_samples = extract_palette_from_raster(png_data)
    except Exception:
        raster_samples = []

    # We return both sets; the engine will merge them using ΔE-based logic.
    return vector_samples + raster_samples


