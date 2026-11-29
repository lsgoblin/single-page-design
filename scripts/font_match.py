"""Choose a portable typography plan and resolve it against local OpenType fonts."""
from __future__ import annotations

import io
import json
import math
import re
import struct
import sys
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont, TTLibError
from PIL import Image, ImageOps

_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from svg_to_pptx.drawingml.utils import split_project_text_clusters
from svg_to_pptx.text_outline import (
    _font_files, _GENERIC_FAMILIES, _parse_font_family_stack, _required_codepoints,
)


_REFERENCES = _SCRIPTS.parent / "references"
_BROKEN_FONT = (OSError, TTLibError, struct.error, ValueError, IndexError, KeyError, AssertionError)
_LAYOUT_CONTROLS = frozenset(map(ord, "\r\n\t"))


@dataclass(frozen=True)
class FontFace:
    path: Path
    index: int
    families: tuple[str, ...]
    weight: int
    italic: bool
    weight_range: tuple[float, float] | None
    coverage: frozenset[int]
    variations: frozenset[tuple[int, int]]

    def weight_for(self, requested):
        if self.weight_range:
            low, high = self.weight_range
            return int(max(low, min(high, requested)))
        return self.weight


def _key(value):
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


def _read_json(name):
    return json.loads((_REFERENCES / name).read_text(encoding="utf-8"))


def _read_face(font, path, index):
    names = font["name"]
    preferred = names.getBestFamilyName()
    if not preferred:
        return None
    families = [preferred]
    seen = {_key(preferred)}
    for record in names.names:
        if record.nameID in {1, 16, 21}:
            name = record.toUnicode(errors="replace").strip()
            if name and _key(name) not in seen:
                seen.add(_key(name))
                families.append(name)
    os2 = font.get("OS/2")
    weight = os2.usWeightClass if os2 else 400
    italic = bool(font["head"].macStyle & 2 or (os2 and os2.fsSelection & (1 | 512)))
    weight_range = next(((axis.minValue, axis.maxValue) for axis in font["fvar"].axes
                         if axis.axisTag == "wght"), None) if "fvar" in font else None
    cmap = font.getBestCmap() or {}
    coverage = frozenset(cp for cp, name in cmap.items() if font.getGlyphID(name) != 0)
    variations = frozenset(
        (base, selector)
        for table in font["cmap"].tables if table.format == 14
        for selector, pairs in table.uvsDict.items()
        for base, name in pairs
        if (base in coverage if name is None else font.getGlyphID(name) != 0)
    )
    return FontFace(path, index, tuple(families), weight, italic, weight_range, coverage, variations)


def scan_fonts(font_dirs=()) -> tuple[FontFace, ...]:
    """Scan system/user font directories and optional extra roots into a reusable inventory."""
    faces = []
    for file in _font_files(tuple(str(Path(root).expanduser().resolve()) for root in font_dirs)):
        path = file.resolve()
        try:
            if path.suffix.lower() in {".ttc", ".otc"}:
                collection = TTCollection(path, lazy=True)
                try:
                    for index, font in enumerate(collection.fonts):
                        _collect_face(faces, font, path, index)
                finally:
                    collection.close()
            else:
                with TTFont(path, lazy=True) as font:
                    _collect_face(faces, font, path, 0)
        except _BROKEN_FONT:
            continue
    return tuple(faces)


def _collect_face(faces, font, path, index):
    try:
        face = _read_face(font, path, index)
    except _BROKEN_FONT:
        return
    if face is not None:
        faces.append(face)


@lru_cache(maxsize=1)
def _system_inventory():
    return scan_fonts()


def _description_hit(description, keywords):
    for term in keywords:
        key = _key(term)
        if key.isascii():
            if re.search(r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])", description):
                return term
        elif key in description:
            return term
    return None


def _image_sample(image, side):
    if not isinstance(image, Image.Image):
        source = io.BytesIO(image) if isinstance(image, bytes) else image
        with Image.open(source) as opened:
            return _image_sample(opened, side)
    sample = ImageOps.exif_transpose(image).convert("RGBA")
    sample.thumbnail((side, side), getattr(Image, "Resampling", Image).BOX)
    return sample


def _classify_image(image, rules):
    sample = _image_sample(image, rules["sample_side"])
    pixels = list(sample.getdata())
    colors = [pixel[:3] for pixel in pixels if pixel[3] == 255]
    if len(colors) < rules["min_opaque_pixels"]:
        return None, {"opaque_pixels": len(colors)}
    pairs = edges = 0
    width, height = sample.size
    for i, pixel in enumerate(pixels):
        neighbors = []
        if i % width:
            neighbors.append(pixels[i - 1])
        if i >= width:
            neighbors.append(pixels[i - width])
        for neighbor in neighbors:
            if pixel[3] == neighbor[3] == 255:
                pairs += 1
                edges += max(abs(a - b) for a, b in zip(pixel[:3], neighbor[:3])) >= rules["edge_delta"]
    unique_share = round(len(set(colors)) / len(colors), 6)
    edge_share = round(edges / max(pairs, 1), 6)
    chroma = round(sum(max(color) - min(color) for color in colors) / len(colors), 6)
    evidence = {"unique_share": unique_share, "edge_share": edge_share, "mean_chroma": chroma}
    if unique_share >= rules["photo_min_unique_share"] and edge_share >= rules["photo_min_edge_share"]:
        return "photo", evidence
    if (unique_share <= rules["illustration_max_unique_share"]
            and edge_share >= rules["illustration_min_edge_share"]
            and chroma >= rules["illustration_min_mean_chroma"]):
        return "illustration", evidence
    return None, evidence


def _content_choice(image, category, description, rules):
    groups = rules["category_groups"]
    if category is not None and _key(category) not in {*groups, "unknown"}:
        raise ValueError(f"Unknown image_category {category!r}; expected {', '.join(groups)} or unknown")
    if category is not None and _key(category) in groups:
        category = _key(category)
        return {"rule": "category", "category": category, "font_group": groups[category]}
    for category, keywords in rules["description_keywords"].items():
        if term := _description_hit(description, keywords):
            return {"rule": "description", "category": category, "term": term, "font_group": groups[category]}
    evidence = None
    if image is not None:
        category, evidence = _classify_image(image, rules["image"])
        if category is not None:
            return {"rule": "image", "category": category, "evidence": evidence, "font_group": groups[category]}
    return {"rule": "default", "category": None, "evidence": evidence, "font_group": rules["default_group"]}


def _level_mapping(name, value, level_ids):
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValueError(f"{name} must map typography levels to values")
    for level in value:
        if level not in level_ids:
            raise ValueError(f"Unknown typography level {level!r} in {name}")
    return value


def _positive_px(value, name):
    if (isinstance(value, bool) or not isinstance(value, (int, float))
            or not math.isfinite(value) or value <= 0):
        raise ValueError(f"{name} must be a positive, finite px value")
    return float(value)


def _font_choice(value, aliases, *, template=False):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Font choice must be a non-empty font ID, name or family")
    registered = aliases.get(_key(value))
    if registered and not template:
        return registered, _parse_font_family_stack(registered["stack"])
    stack = _parse_font_family_stack(value)
    primary = aliases.get(_key(stack[0]))
    if primary:
        stack = (primary["family"], *stack[1:])
    return primary, stack


def _level_font(level, global_font, overrides, defaults, aliases, auto_font):
    if level in overrides:
        source, choice = "explicit", _font_choice(overrides[level], aliases)
    elif global_font and (level == "title" or not (global_font[0] or {}).get("title_only")):
        source, choice = "explicit", global_font
    elif level in defaults:
        source, choice = "template", _font_choice(defaults[level], aliases, template=True)
    else:
        source, choice = "automatic", _font_choice(auto_font, aliases)
    font, stack = choice
    if level != "title":
        for family in stack:
            entry = aliases.get(_key(family), {})
            if entry.get("title_only"):
                raise ValueError(f"Font {entry['name']} ({entry['id']}) is title-only; cannot use it for {level}")
    generic_groups = {"serif": "serif", "sans-serif": "sans", "monospace": "mono"}
    group_stack = _parse_font_family_stack(font["stack"]) if font else stack
    group = next((generic_groups[_key(family)] for family in reversed(group_stack)
                  if _key(family) in generic_groups), "custom")
    return {"source": source, "font_id": font["id"] if font else None, "font_group": group,
            "family": stack[0], "stack": list(stack)}


def _family_index(inventory):
    index = {}
    for face_id, face in enumerate(inventory):
        for family in face.families:
            index.setdefault(_key(family), []).append((face_id, face))
    return index


def _candidates(stack, by_family, weight):
    candidates = {}
    for item in stack:
        for family in _GENERIC_FAMILIES.get(_key(item), (item,)):
            for face_id, face in sorted(by_family.get(_key(family), ()), key=lambda row: (
                    row[1].italic, abs(row[1].weight_for(weight) - weight), row[0])):
                candidates.setdefault(face_id, face)
    return candidates


def _variation_pairs(cluster):
    return frozenset((base, selector) for base, selector in zip(map(ord, cluster), map(ord, cluster[1:]))
                     if 0xFE00 <= selector <= 0xFE0F or 0xE0100 <= selector <= 0xE01EF)


def _resolve_level(plan, by_family, fallback, aliases):
    weight = plan["weight"]
    requested, text = plan["family"], plan["text"]
    candidates = _candidates([*plan["stack"], *fallback], by_family, weight)
    primary_id, primary = next(iter(candidates.items()), (None, None))
    runs, missing, substituted = [], {}, {}
    warnings = []
    requested_families = {_key(family) for family in _GENERIC_FAMILIES.get(_key(requested), (requested,))}
    requested_available = any(family in by_family for family in requested_families)
    if not requested_available:
        actual = primary.families[0] if primary else "无可用字体"
        warnings.append(f"未安装或无法读取 {requested}，栈内首个可用字体为 {actual}。")

    covered = primary_covered = total = end = 0
    seen_faces = {}
    for cluster in split_project_text_clusters(text):
        start, end = end, end + len(cluster)
        required = _required_codepoints(cluster) - _LAYOUT_CONTROLS
        variations = _variation_pairs(cluster)
        face_id, face, status = None, None, "control"
        if required or variations:
            total += 1
            face_id, face = next(((i, candidate) for i, candidate in candidates.items()
                                  if required <= candidate.coverage and variations <= candidate.variations),
                                 (None, None))
            if face is None:
                status = "missing"
                missing[cluster] = None
            else:
                covered += 1
                primary_covered += face_id == primary_id
                is_requested = any(_key(name) in requested_families for name in face.families)
                status = "primary" if is_requested and face_id == primary_id else "fallback"
                seen_faces[face_id] = face
                if status == "fallback":
                    substituted.setdefault(face.families[0], {})[cluster] = None
        if runs and runs[-1]["face_id"] == face_id and runs[-1]["status"] == status:
            runs[-1]["end"] = end
        else:
            runs.append({"start": start, "end": end, "family": face.families[0] if face else None,
                         "face_id": face_id, "status": status,
                         "weight": face.weight_for(weight) if face else None})
    for run in runs:
        run["text"] = text[run["start"]:run["end"]]
    fallbacks = [{"family": family, "characters": list(chars)} for family, chars in substituted.items()]
    for substitution in fallbacks:
        chars = "、".join(substitution["characters"])
        warnings.append(f"{chars} → {substitution['family']}。")
    if missing:
        warnings.append(f"缺字：{'、'.join(missing)}。")
    box_risk = list(dict.fromkeys(face.families[0] for face in seen_faces.values() if any(
        aliases.get(_key(name), {}).get("box_risk") for name in face.families)))
    for family in box_risk:
        warnings.append(f"{family} 有自带方框风险，交付前须实排核对。")
    first_used = seen_faces.get(primary_id) or next(iter(seen_faces.values()), None)
    return {"family": first_used.families[0] if first_used else None,
            "requested_available": requested_available,
            "candidate_families": list(dict.fromkeys(face.families[0] for face in candidates.values())),
            "coverage": round(covered / total, 6) if total else 1.0,
            "primary_coverage": round(primary_covered / total, 6) if total else 1.0,
            "runs": runs, "fallbacks": fallbacks, "missing": list(missing),
            "box_risk": box_risk, "warnings": warnings}


def match_fonts(*, texts, title_px, image=None, image_category=None, description="", explicit_font=None,
                default_fonts=None, sizes_px=None, min_px=None, weak=None, inventory=None) -> dict:
    """Return JSON-ready logical typography and local resolution. See references/typography.md."""
    hierarchy = _read_json("type_hierarchy.json")
    rules = _read_json("typography_rules.json")
    catalog = _read_json("typography_index.json")
    aliases = {_key(font[field]): font for group in catalog["groups"] for font in group["fonts"]
               for field in ("id", "name", "family")}
    level_ids = {level["id"] for level in hierarchy["levels"]}
    texts = _level_mapping("texts", texts, level_ids)
    for level, text in texts.items():
        if not isinstance(text, str):
            raise ValueError(f"texts[{level!r}] must be a string")
    sizes = {level: _positive_px(size, f"sizes_px[{level!r}]") for level, size in
             _level_mapping("sizes_px", sizes_px, level_ids).items()}
    base_minimum = hierarchy["minimum_px"]
    if isinstance(min_px, Mapping):
        minima = {level: _positive_px(size, f"min_px[{level!r}]") for level, size in
                  _level_mapping("min_px", min_px, level_ids).items()}
    else:
        minima = {}
        if min_px is not None:
            base_minimum = _positive_px(min_px, "min_px")
    title_px = _positive_px(title_px, "title_px")
    defaults = _level_mapping("default_fonts", default_fonts, level_ids)
    global_font, overrides = None, {}
    if isinstance(explicit_font, Mapping):
        overrides = _level_mapping("explicit_font", explicit_font, level_ids)
        # Reject invalid explicit uses even when their text level has been omitted.
        for level in overrides:
            _level_font(level, None, overrides, {}, aliases, None)
    elif explicit_font is not None:
        global_font = _font_choice(explicit_font, aliases)
        if (global_font[0] or {}).get("title_only") and not texts.get("title", "").strip():
            raise ValueError(f"Font {explicit_font!r} is title-only; provide title text or choose another font")
    normalized = _key(description)
    content = _content_choice(image, image_category, normalized, rules)
    if weak is not None and not isinstance(weak, bool):
        raise ValueError("weak must be True, False or None")
    weak = bool(_description_hit(normalized, rules["weak_keywords"])) if weak is None else weak
    levels = {}
    proportions = hierarchy["weak_override"] if weak else {}
    title_nominal = sizes.get("title", title_px)
    title_size = max(title_nominal, minima.get("title", base_minimum))
    for spec in hierarchy["levels"]:
        level = spec["id"]
        text = texts.get(level, "")
        if not text.strip():
            continue
        font_key = "label" if level == "label" else content["font_group"]
        font = _level_font(level, global_font, overrides, defaults, aliases, hierarchy["fonts"][font_key])
        ratio = proportions.get(level, spec["ratio"])
        nominal_px = title_nominal if level == "title" else sizes.get(level, title_size * (ratio / 100))
        minimum = minima.get(level, base_minimum)
        levels[level] = dict(font, text=text, ratio=ratio, size_px=max(nominal_px, minimum),
                             nominal_px=nominal_px, min_px=minimum, clamped=nominal_px < minimum,
                             weight=spec["weight"], line_height=spec["line_height"],
                             tracking=spec["tracking"], align=spec["align"])
    logical = {"content": content, "weak": weak, "title_px": title_size, "levels": levels}
    if inventory is None:
        inventory = _system_inventory() if levels else ()
    by_family = _family_index(inventory)
    fallback = _parse_font_family_stack(aliases[catalog["fallback_font"]["id"]]["stack"])
    resolved = {level: _resolve_level(plan, by_family, fallback, aliases) for level, plan in levels.items()}
    warnings = [f"{level}: {warning}" for level, row in resolved.items() for warning in row["warnings"]]
    return {"schema_version": 1, "logical": logical, "resolved": resolved, "warnings": warnings}


def render_runs(decision, level, *, inventory=None) -> list[dict]:
    """Attach local file path and zero-based collection index using the same inventory."""
    inventory = _system_inventory() if inventory is None else inventory
    runs = []
    for run in decision["resolved"][level]["runs"]:
        face = inventory[run["face_id"]] if run["face_id"] is not None else None
        runs.append(dict(run, path=str(face.path) if face else None, index=face.index if face else None,
                         weight_range=face.weight_range if face else None))
    return runs
