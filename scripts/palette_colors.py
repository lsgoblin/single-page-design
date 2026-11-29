"""Shared sRGB measurements and deterministic image color evidence."""
from collections import defaultdict
from decimal import Decimal, ROUND_HALF_UP
from functools import lru_cache
from io import BytesIO
from itertools import combinations
from math import atan2, degrees, dist, hypot
import re

from PIL import Image, ImageCms, ImageOps


class NoVisiblePixels(ValueError):
    """A valid image with no visible color evidence."""


def half_up(value, places):
    return float(Decimal(str(value)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP))


def normalize_hex(value):
    if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
        raise ValueError(f"Expected an sRGB #RRGGBB color, got {value!r}")
    return value.upper()


def _linear(channel):
    x = channel / 255
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


@lru_cache(maxsize=4096)
def _linear_rgb(color):
    return tuple(_linear(channel) for channel in bytes.fromhex(normalize_hex(color)[1:]))


def luminance(color):
    """WCAG 2.2 relative luminance; keep full precision for comparisons."""
    r, g, b = _linear_rgb(color)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(first, second):
    low, high = sorted((luminance(first), luminance(second)))
    return (high + 0.05) / (low + 0.05)


@lru_cache(maxsize=4096)
def lab(color):
    """CIELAB using the sRGB D65 reference white (not CSS's D50 Lab)."""
    r, g, b = _linear_rgb(color)
    xyz = (
        (0.4124564 * r + 0.3575761 * g + 0.1804375 * b) / 0.95047,
        (0.2126729 * r + 0.7151522 * g + 0.0721750 * b) / 1.0000001,
        (0.0193339 * r + 0.1191920 * g + 0.9503041 * b) / 1.08883,
    )
    x, y, z = (v ** (1 / 3) if v > (6 / 29) ** 3 else v / (3 * (6 / 29) ** 2) + 4 / 29
               for v in xyz)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def lch(color):
    lightness, a, b = lab(color)
    chroma = hypot(a, b)
    return lightness, chroma, degrees(atan2(b, a)) % 360 if chroma > 0.0001 else 0.0


def _percentile(sorted_values, fraction):
    index = (len(sorted_values) - 1) * fraction
    lower = int(index)
    return sorted_values[lower] + (index - lower) * (
        sorted_values[min(lower + 1, len(sorted_values) - 1)] - sorted_values[lower]
    )


def palette_metrics(colors):
    lightness = sorted(lab(color)[0] for color in colors)
    ratios = [contrast(first, second) for first, second in combinations(colors, 2)] or [1.0]
    return {
        "mean_l": sum(lightness) / len(lightness),
        "l_range": [lightness[0], lightness[-1]],
        "l_percentiles": [_percentile(lightness, q) for q in (0.25, 0.5, 0.75)],
        "max_contrast": max(ratios),
        "min_contrast": min(ratios),
        "mean_chroma": sum(lch(color)[1] for color in colors) / len(colors),
        "swatches": [{"lab": lab(color), "lch": lch(color), "luminance": luminance(color)}
                     for color in colors],
    }


def image_swatches(content, *, max_side, count, bits=4):
    """Quantize into fixed RGB bins; sort by alpha-weighted count, then RGB."""
    with Image.open(BytesIO(content)) as original:
        image = ImageOps.exif_transpose(original)
        rgba = image.convert("RGBA")
        if profile := image.info.get("icc_profile"):
            source = image if image.mode in {"RGB", "CMYK", "LAB", "L"} else (
                image.getchannel("L") if image.mode == "LA" else rgba.convert("RGB")
            )
            rgb = ImageCms.profileToProfile(
                source, BytesIO(profile), ImageCms.createProfile("sRGB"), outputMode="RGB"
            )
            rgb.putalpha(rgba.getchannel("A"))
            rgba = rgb
        rgba.thumbnail((max_side, max_side), Image.Resampling.BOX)

    bins = defaultdict(lambda: [0, 0, 0, 0])
    shift = 8 - bits
    for r, g, b, alpha in rgba.getdata():
        if not alpha:
            continue
        bucket = bins[(r >> shift, g >> shift, b >> shift)]
        bucket[0] += alpha
        for index, channel in enumerate((r, g, b), 1):
            bucket[index] += alpha * channel
    if not bins:
        raise NoVisiblePixels("Image has no visible pixels for palette matching.")
    total = sum(bucket[0] for bucket in bins.values())
    swatches = [
        ("#" + bytes((x + weight // 2) // weight for x in (r, g, b)).hex().upper(), weight)
        for weight, r, g, b in bins.values()
    ]
    return [(color, weight / total) for color, weight in
            sorted(swatches, key=lambda pair: (-pair[1], pair[0]))[:count]]


def image_distance(swatches, colors):
    """Alpha-weighted mean nearest-swatch CIE76 ΔE for the retained bins."""
    palette = [lab(color) for color in colors]
    return sum(weight * min(dist(lab(color), other) for other in palette)
               for color, weight in swatches) / sum(weight for _, weight in swatches)
