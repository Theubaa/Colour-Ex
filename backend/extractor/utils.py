"""
Utility functions for color conversion, distance computation, and clustering helpers.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple, List

import numpy as np
from colormath.color_objects import sRGBColor, LabColor
from colormath.color_conversions import convert_color
from colormath.color_diff import delta_e_cie2000


@dataclass
class ColorSample:
    rgb: Tuple[int, int, int]
    lab: Tuple[float, float, float]
    weight: float  # Typically number of pixels or relative area


def rgb_to_lab(rgb: Tuple[int, int, int]) -> Tuple[float, float, float]:
    r, g, b = rgb
    rgb_color = sRGBColor(r / 255.0, g / 255.0, b / 255.0, is_upscaled=False)
    lab: LabColor = convert_color(rgb_color, LabColor)
    return float(lab.lab_l), float(lab.lab_a), float(lab.lab_b)


def lab_to_rgb(lab: Tuple[float, float, float]) -> Tuple[int, int, int]:
    l, a, b = lab
    lab_color = LabColor(l, a, b)
    rgb: sRGBColor = convert_color(lab_color, sRGBColor)
    return int(round(rgb.rgb_r * 255)), int(round(rgb.rgb_g * 255)), int(round(rgb.rgb_b * 255))


def rgb_to_hex(rgb: Tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def lab_chroma(lab: Tuple[float, float, float]) -> float:
    """
    Simple saturation proxy: chroma in Lab space.
    """
    _, a, b = lab
    return float(np.sqrt(a * a + b * b))


def is_near_white_or_grey(lab: Tuple[float, float, float]) -> bool:
    """
    Heuristic to detect near-white / near-grey colors.
    Used for background removal and shade merging rules.
    """
    l, a, b = lab
    chroma = lab_chroma(lab)
    return (l > 80.0 and chroma < 8.0) or (l > 92.0 and chroma < 12.0)


def name_color(rgb: Tuple[int, int, int], lab: Tuple[float, float, float]) -> str:
    """
    Very lightweight, dictionary-style color naming.
    This is intentionally simple and deterministic – no ML involved.
    """
    r, g, b = rgb
    l, a, b_lab = lab
    chroma = lab_chroma(lab)

    if l < 15 and chroma < 10:
        return "Black"
    if is_near_white_or_grey(lab):
        return "Soft Grey" if l < 95 else "White"

    # Primary hues based on RGB dominance
    if r > 200 and g < 80 and b < 80:
        return "Red"
    if g > 200 and r < 80 and b < 80:
        return "Green"
    if b > 200 and r < 80 and g < 80:
        return "Blue"

    if r > 200 and g > 200 and b < 120:
        return "Yellow"
    if g > 180 and b > 180 and r < 120:
        return "Cyan"
    if r > 180 and b > 180 and g < 120:
        return "Magenta"

    # Some simple mixed names
    if r > 180 and g > 150 and b < 80:
        return "Golden Yellow"
    if g > 150 and r < 120 and b < 120:
        return "Lime Green"

    return "Color"


def delta_e(lab1: Tuple[float, float, float], lab2: Tuple[float, float, float]) -> float:
    """
    Safe delta-E wrapper around colormath.
    Prevents numpy.asscalar() crash by converting all outputs to float.
    Handles the case where colormath returns a numpy array.
    """
    c1 = LabColor(*lab1)
    c2 = LabColor(*lab2)
    de = delta_e_cie2000(c1, c2)

    # Try direct float conversion first
    try:
        return float(de)
    except Exception:
        pass

    # Use numpy.asarray().item() to safely extract scalar
    try:
        return float(np.asarray(de).item())
    except Exception:
        pass

    # Last fallback
    return float(np.mean(np.asarray(de)))


def merge_similar_colors(
    samples: List[ColorSample],
    max_delta_e: float = 5.0,
    min_percentage: float = 2.0,
) -> List[ColorSample]:
    """
    Merge visually similar colors using a simple agglomerative strategy in Lab space.

    Adaptive merging rules:

    - First detect complexity via the number of raw samples:
      * unique_colors_raw > 8  → multi-color logo / artwork
      * unique_colors_raw ≤ 8 → simple logo (1–2 main colors)

    - For multi-color:
      * ΔE merge threshold = 2.0 (very tight)
      * minimum_clusters    = 4
      * maximum_clusters    = 8

    - For simple:
      * ΔE merge threshold = max_delta_e (current behavior)
      * minimum_clusters   = 1
      * maximum_clusters   = 3

    - In all cases:
      * Clusters < min_percentage of total weight are treated as noise,
        unless needed to reach the minimum cluster count.
      * Pairs with ΔE > 10 are never merged (visibly different colors).

    - max_delta_e: maximum ΔE (CIEDE2000) to consider colors identical.
    - min_percentage: colors below this percentage of total weight are ignored.
    """
    if not samples:
        return []

    # Aggregate weight and complexity detection
    total_weight = sum(s.weight for s in samples)
    unique_colors_raw = len(samples)
    is_multicolor = unique_colors_raw > 8

    if is_multicolor:
        local_max_delta = 2.0
        min_clusters = 4
        max_clusters = 8
    else:
        local_max_delta = max_delta_e
        min_clusters = 1
        max_clusters = 3

    # Start with a working list of clusters
    clusters: List[ColorSample] = list(samples)

    # Agglomerative-style merging: repeatedly merge the closest pair under the rules.
    while True:
        if len(clusters) <= 1:
            break

        best_i, best_j = -1, -1
        best_dist = float("inf")

        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                d = delta_e(clusters[i].lab, clusters[j].lab)
                if d < best_dist:
                    best_dist = d
                    best_i, best_j = i, j

        if best_i < 0 or best_j < 0:
            break

        ci = clusters[best_i]
        cj = clusters[best_j]
        chroma_i = lab_chroma(ci.lab)
        chroma_j = lab_chroma(cj.lab)
        low_sat_pair = (chroma_i < 12.0) or (chroma_j < 12.0)

        # Decide whether to merge this pair based on distance and saturation.
        # Never merge pairs with ΔE > 10 (visibly different colors).
        if best_dist > 10.0:
            break

        if best_dist <= local_max_delta or (best_dist <= 10.0 and low_sat_pair and not is_multicolor):
            # Merge ci and cj into a new cluster
            weights = np.array([ci.weight, cj.weight], dtype=float)
            labs = np.array([ci.lab, cj.lab], dtype=float)
            mean_lab = tuple((labs * weights[:, None]).sum(axis=0) / weights.sum())
            merged = ColorSample(
                rgb=lab_to_rgb(mean_lab),
                lab=mean_lab,
                weight=ci.weight + cj.weight,
            )

            # Replace ci, cj with merged
            new_clusters: List[ColorSample] = []
            for k, c in enumerate(clusters):
                if k == best_i or k == best_j:
                    continue
                new_clusters.append(c)
            new_clusters.append(merged)
            clusters = new_clusters
        else:
            # Closest pair is still too far apart; stop merging
            break

    # Compute percentages for all remaining clusters
    cluster_pcts = [(c, 100.0 * c.weight / total_weight) for c in clusters]
    # Sort by dominance
    cluster_pcts.sort(key=lambda cp: cp[1], reverse=True)

    # First, keep clusters above the noise threshold
    strong_clusters: List[ColorSample] = [c for c, pct in cluster_pcts if pct >= min_percentage]

    if len(strong_clusters) >= min_clusters:
        final_clusters = strong_clusters
    else:
        # Not enough clusters above noise threshold; backfill with the most
        # dominant remaining colors to reach the minimum.
        final_clusters = [c for c, _ in cluster_pcts[: min(min_clusters, len(cluster_pcts))]]

    # Enforce maximum cluster cap
    if len(final_clusters) > max_clusters:
        final_clusters = final_clusters[:max_clusters]

    return final_clusters


