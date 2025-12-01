"""
Raster image (PNG/JPEG) color extraction using Lab-space clustering and ΔE-based merging.
"""

from __future__ import annotations

from typing import List, Tuple

import io
import numpy as np
from PIL import Image
from sklearn.cluster import KMeans

from .utils import (
    ColorSample,
    rgb_to_lab,
    merge_similar_colors,
    delta_e,
    is_near_white_or_grey,
)


def load_raster_from_bytes(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGBA")


def extract_palette_from_raster(
    data: bytes,
    max_colors: int = 8,
    max_size: int = 256,
    anti_aliasing_threshold: int = 2,
) -> List[ColorSample]:
    """
    Extract dominant colors from a raster image.

    Steps:
    - Resize to a manageable size to reduce noise.
    - Remove near-transparent pixels (anti-aliasing / smoothing artifacts).
    - Run KMeans clustering in RGB space as a coarse step.
    - Convert centroids to Lab and merge using ΔE threshold for high accuracy.
    """
    img = load_raster_from_bytes(data)
    # Downscale while keeping aspect ratio
    w, h = img.size
    scale = min(max_size / float(max(w, h)), 1.0)
    if scale < 1.0:
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)

    arr = np.array(img)

    # Background candidate detection from top-left and edge pixels
    bg_lab = None
    try:
        edge_pixels = []
        if arr.shape[2] == 4:
            rgba = arr
            alpha = rgba[..., 3]
            edge_mask = (
                (alpha > (anti_aliasing_threshold * 16))
                & (
                    (np.arange(w)[None, :] == 0)
                    | (np.arange(w)[None, :] == w - 1)
                    | (np.arange(h)[:, None] == 0)
                    | (np.arange(h)[:, None] == h - 1)
                )
            )
            edge_rgb = rgba[..., :3][edge_mask]
        else:
            edge_mask = (
                (np.arange(w)[None, :] == 0)
                | (np.arange(w)[None, :] == w - 1)
                | (np.arange(h)[:, None] == 0)
                | (np.arange(h)[:, None] == h - 1)
            )
            edge_rgb = arr[edge_mask]

        if edge_rgb.size > 0:
            mean_rgb = tuple(int(v) for v in edge_rgb.mean(axis=0))
            bg_lab = rgb_to_lab(mean_rgb)
    except Exception:
        bg_lab = None

    # Filter out transparent / near-transparent pixels
    if arr.shape[2] == 4:
        rgb = arr[..., :3]
        alpha = arr[..., 3]
        mask = alpha > (anti_aliasing_threshold * 16)  # documented heuristic
        rgb = rgb[mask]
    else:
        rgb = arr.reshape(-1, 3)

    if rgb.size == 0:
        return []

    # Flatten to N x 3
    pixels = rgb.reshape(-1, 3).astype(float)

    # KMeans to get coarse clusters; limit clusters for logos to reduce noise
    n_clusters = min(max_colors, max(1, int(np.sqrt(len(pixels)) // 32)))
    kmeans = KMeans(n_clusters=n_clusters, n_init=4, random_state=42)
    labels = kmeans.fit_predict(pixels)
    centers = kmeans.cluster_centers_.astype(int)

    total_pixels = float(len(pixels))
    samples: List[ColorSample] = []
    for idx, center in enumerate(centers):
        count = int((labels == idx).sum())
        if count == 0:
            continue
        rgb_tuple: Tuple[int, int, int] = (
            int(center[0]),
            int(center[1]),
            int(center[2]),
        )
        lab = rgb_to_lab(rgb_tuple)
        pct = 100.0 * float(count) / total_pixels

        # Layer 3: background removal heuristics
        is_bg = False
        if bg_lab is not None:
            if delta_e(lab, bg_lab) < 4.0 and pct > 5.0:
                is_bg = True
        if not is_bg and pct > 25.0 and is_near_white_or_grey(lab):
            is_bg = True

        if is_bg:
            continue

        samples.append(ColorSample(rgb=rgb_tuple, lab=lab, weight=float(count)))

    # Merge similar centroids and filter small clusters / shades
    merged = merge_similar_colors(samples, max_delta_e=5.0, min_percentage=2.0)
    return merged


