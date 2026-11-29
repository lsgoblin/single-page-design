"""Photo evidence, safe placement and image layers for image_layout."""

from io import BytesIO
from math import ceil, floor

from PIL import Image, ImageCms, ImageFilter, ImageOps


def read_photo(path):
    with Image.open(path) as source:
        image = ImageOps.exif_transpose(source)
        rgba = image.convert("RGBA")
        if profile := image.info.get("icc_profile"):
            colors = image if image.mode in {"RGB", "CMYK", "LAB", "L"} else rgba.convert("RGB")
            srgb = ImageCms.profileToProfile(colors, BytesIO(profile), ImageCms.createProfile("sRGB"), outputMode="RGB")
            srgb.putalpha(rgba.getchannel("A"))
            rgba = srgb
        rgba.info.clear()
        return rgba


def photo_evidence(image, focal_box):
    thumb = image.copy()
    thumb.thumbnail((96, 96), Image.Resampling.BOX)
    width, height = thumb.size
    pixels = list(thumb.convert("LA").getdata())
    total_alpha = sum(alpha for _, alpha in pixels)
    brightness = sum(tone * alpha for tone, alpha in pixels) / max(1, total_alpha) / 255
    mass = moment_x = moment_y = edges = pairs = 0
    halves = [0, 0]
    for y in range(height - 1):
        for x in range(width - 1):
            i = y * width + x
            tone, alpha = pixels[i]
            for neighbor in (i + 1, i + width):
                other, other_alpha = pixels[neighbor]
                if min(alpha, other_alpha) < 192:
                    continue
                pairs += 1
                strength = abs(tone - other)
                if strength >= 24:
                    edges += 1
                    mass += strength
                    moment_x += (x + 0.5) * strength
                    moment_y += (y + 0.5) * strength
                    halves[x >= width / 2] += strength
    point = None
    source = "unknown"
    if focal_box:
        x, y, w, h = focal_box
        point, source = (x + w / 2, y + h / 2), "explicit_subject_box"
    elif mass and edges >= 12:
        x, y = moment_x / (width * mass), moment_y / (height * mass)
        if max(halves) / mass >= 0.7 and (x < 0.39 or x > 0.61):
            point, source = (x, y), "edge_cluster"
    return {
        "size": list(image.size),
        "aspect": round(image.width / image.height, 4),
        "brightness": round(brightness, 4) if total_alpha else None,
        "density": round(edges / max(1, pairs), 4),
        "focus": [round(axis, 4) for axis in point] if point else None,
        "focus_source": source,
        "subject_box": focal_box,
    }


def contains(outer, inner):
    x, y, w, h = outer
    a, b, c, d = inner
    return x <= a and y <= b and a + c <= x + w and b + d <= y + h


def overlaps(first, second):
    x, y, w, h = first
    a, b, c, d = second
    return x < a + c and a < x + w and y < b + d and b < y + h


def _cover(size, frame, subject, clear):
    x, y, w, h = frame
    iw, ih = size
    scale = max(w / iw, h / ih)
    sw, sh = max(w, ceil(iw * scale)), max(h, ceil(ih * scale))
    if not subject:
        return None
    sx, sy, fw, fh = subject
    a, b, cw, ch = clear
    axes = zip((x, y), (w, h), (sw, sh), (sx, sy), (fw, fh), (a, b), (cw, ch))
    origin = []
    for start, length, scaled, focal, extent, safe, safe_length in axes:
        low = max(start + length - scaled, ceil(safe - focal * scaled))
        high = min(start, floor(safe + safe_length - (focal + extent) * scaled))
        if low > high:
            return None
        centered = round(safe + safe_length / 2 - (focal + extent / 2) * scaled)
        origin.append(max(low, min(centered, high)))
    return (*origin, sw, sh)


def place_photo(image, template, focal_box, has_overlay):
    """Keep the whole source visible unless an explicit protected subject fits a cover crop."""
    config = template["photo"]
    frame = config["box"]
    x, y, w, h = frame
    clear = (x, y, w, template["scrim"]["box"][1] - y) if has_overlay else frame
    crop = (_cover(image.size, frame, focal_box, clear)
            if config["fit"] == "cover-safe" and image.getextrema()[3] == (255, 255) else None)
    layers = []
    if crop:
        placement, method = crop, "protected-cover"
    else:
        x, y, w, h = clear
        scale = min(w / image.width, h / image.height)
        sw, sh = max(1, round(image.width * scale)), max(1, round(image.height * scale))
        top = y + (h - sh if config["align"] == "bottom" else (h - sh) // 2)
        placement = (x + (w - sw) // 2, top, sw, sh)
        method = "contain"
        if config["bleed"]:
            # The extension fills the canvas. The separate foreground layer preserves the source.
            extension = ImageOps.fit(image, (frame[2], frame[3]), Image.Resampling.LANCZOS)
            extension = extension.filter(ImageFilter.GaussianBlur(32))
            layers.append(("photo-extension", extension, frame))
            method = "contain-over-photo-extension"
    if focal_box:
        px, py, pw, ph = placement
        sx, sy, sw, sh = focal_box
        protected = (px + sx * pw, py + sy * ph, sw * pw, sh * ph)
        if not contains(clear, protected):
            raise ValueError("Photo placement could not preserve the supplied subject box in the clear frame.")
    layers.append(("photo", image, placement))
    return layers, {"method": method, "frame": frame, "clear_frame": clear,
                    "photo_box": placement, "subject_preserved": True}
