#!/usr/bin/env python3
"""Compose one 3:4 image layout, editable SVG, PNG and decision record."""

import argparse
from hashlib import sha256
from io import BytesIO
from itertools import zip_longest
import json
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator
from PIL import Image, ImageCms

SCRIPTS = Path(__file__).resolve().parent
TEMPLATES = SCRIPTS.parent / "templates" / "image_layouts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))  # Shared palette modules also support direct CLI imports.

from image_layout_photo import contains, overlaps, photo_evidence, place_photo, read_photo
from image_layout_scene import Scene
from image_layout_text import Overflow, TextField
from palette_contract import canonical_json, load_role_rules, normalize_text, sha256_json, validate_input
from palette_match import decide

FIELDS = ("title", "lead", "body", "meta", "tags", "page")
LAYOUTS = ("archive", "poem", "split", "full-bleed")


def _json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def load_template(layout):
    if layout not in LAYOUTS:
        raise ValueError(f"Unknown image layout template: {layout!r}.")
    template = _json(TEMPLATES / f"{layout}.json")
    validator = Draft202012Validator(_json(TEMPLATES / "template.schema.json"))
    if error := next(validator.iter_errors(template), None):
        raise ValueError(f"{layout} template {error.json_path}: {error.message}")
    if template["id"] != layout or tuple(slot["field"] for slot in template["slots"]) != FIELDS:
        raise ValueError(f"{layout} template: ID and ordered slot fields must match the contract.")
    canvas = (0, 0, *template["canvas"])
    photo, copy, text_only, safe = (template[key] for key in ("photo", "copy_box", "text_only_box", "safe"))
    footer = template["footer"]
    if not contains(canvas, safe) or not contains(canvas, photo["box"]):
        raise ValueError(f"{layout} template: photo and safe area must be inside the canvas.")
    for box in (copy, text_only):
        if not contains(safe, box) or overlaps(box, footer["box"]) or box[2] <= template["grid"]["gutter"]:
            raise ValueError(f"{layout} template: copy must fit its safe area and clear the footer.")
    if not contains(safe, footer["box"]) or footer["page_width"] + footer["gap"] >= footer["box"][2]:
        raise ValueError(f"{layout} template: invalid footer geometry.")
    scrim = template["scrim"]
    if scrim:
        if not (contains(canvas, scrim["box"]) and contains(scrim["box"], copy)
                and contains(scrim["box"], footer["box"]) and photo["box"][1] < scrim["box"][1]):
            raise ValueError(f"{layout} template: scrim must protect the overlay and leave a clear photo area.")
    elif overlaps(photo["box"], copy) or overlaps(photo["box"], footer["box"]):
        raise ValueError(f"{layout} template: photo overlaps unprotected text.")
    return template


def _clean_copy(value, field):
    if not isinstance(value, str):
        raise ValueError(f"copy.{field} must be text.")
    if any(not (char in "\t\n\r" or 0x20 <= ord(char) <= 0xD7FF
                or 0xE000 <= ord(char) <= 0xFFFD or ord(char) >= 0x10000) for char in value):
        raise ValueError(f"copy.{field} contains a character that XML cannot represent.")
    return value.replace("\r\n", "\n").replace("\r", "\n").expandtabs(4).strip()


def _phrase(description, phrase):
    return any(not re.search(r"(?:不用|不要|避免|别用|不要用|不做|不是|非)\s*$", description[:m.start()])
               for m in re.finditer(re.escape(phrase), description))


def _input(payload):
    if not isinstance(payload, dict):
        raise ValueError("Input must be a JSON object.")
    unknown = payload.keys() - {"mode", "image", "description", "copy", "explicit", "focal_box"}
    if unknown:
        raise ValueError(f"Unknown input fields: {', '.join(sorted(unknown))}.")
    copy = payload.get("copy")
    copy = {} if copy is None else copy
    if not isinstance(copy, dict) or copy.keys() - set(FIELDS):
        raise ValueError(f"copy must use these fields: {', '.join(FIELDS)}.")
    clean = {}
    for field, value in copy.items():
        if field in {"meta", "tags"}:
            if not isinstance(value, list):
                raise ValueError(f"copy.{field} must be a list of text values.")
            clean[field] = [item for text in value if (item := _clean_copy(text, field))]
        else:
            clean[field] = _clean_copy(value, field)
    clean = {key: value for key, value in clean.items() if value}
    explicit = payload.get("explicit")
    explicit = {} if explicit is None else explicit
    if not isinstance(explicit, dict):
        raise ValueError("explicit must be an object.")
    options = dict(explicit)
    weak = options.pop("weak", None)
    if weak is not None and not isinstance(weak, bool):
        raise ValueError("explicit.weak must be true or false.")
    font = options.get("font")
    if isinstance(font, dict):
        options["font"] = None  # Layer mappings are handled by C rather than the palette schema.
    shared = {key: value for key, value in payload.items() if key in {"mode", "image", "description"}}
    shared.setdefault("mode", "image-layout")
    shared.update(explicit=options, copy={key: clean[key] for key in ("title", "body", "meta") if key in clean})
    validate_input(shared)
    if shared["mode"] != "image-layout":
        raise ValueError("The image layout entry accepts only mode image-layout.")
    description = shared.get("description") or ""
    if not options.get("palette") and not options.get("colors") and _phrase(description, "黑白"):
        options["colors"] = ["#FFFFFF", "#000000"]
    subject = payload.get("focal_box")
    if subject is not None:
        if not shared.get("image"):
            raise ValueError("focal_box requires an image.")
        if (not isinstance(subject, list) or len(subject) != 4
                or any(type(v) not in (int, float) or not 0 <= v <= 1 for v in subject)
                or min(subject[2:]) <= 0 or subject[0] + subject[2] > 1 or subject[1] + subject[3] > 1):
            raise ValueError("focal_box must be [x,y,width,height] within the normalized image.")
    return shared, clean, font, weak, subject


def _select(requested, description, evidence, copy):
    rules = _json(TEMPLATES / "selection.json")
    aliases = rules["aliases"]
    options = (LAYOUTS + ("vertical", "ring"))
    choice = normalize_text(requested)
    if choice and choice != "auto":
        layout = {normalize_text(term): target for term, target in aliases.items()}.get(choice, choice)
        if layout not in options:
            raise ValueError(f"Unknown requested layout: {requested!r}.")
    else:
        matches = {name for term, name in aliases.items() if _phrase(description, term)}
        if matches == {"poem", "vertical"}:
            matches = {"vertical"}
        if len(matches) > 1:
            raise ValueError(f"Conflicting layout keywords: {', '.join(sorted(matches))}.")
        layout = next(iter(matches), None)
    if layout == "ring":
        raise ValueError("环形需要沿圆排字，当前 3:4 渲染器无法满足该点名版式。")
    if layout in {"split", "full-bleed"} and not evidence:
        raise ValueError(f"{layout} requires an image to preserve the requested composition.")
    if layout:
        message = "显式版式优先" if choice and choice != "auto" else "描述中的版式关键词"
        return ("poem" if layout == "vertical" else layout), layout == "vertical", message, True
    count = sum(len("".join(value)) if isinstance(value, list) else len(value) for value in copy.values())
    archive = bool(copy.keys() & {"lead", "meta", "page"}) or any(
        _phrase(description, term) for term in ("图鉴", "档案"))
    if archive or count >= rules["long_copy"]:
        return "archive", False, "导语、档案字段、图鉴用途或长文案适合档案网格", False
    if evidence and evidence["aspect"] >= rules["wide_aspect"]:
        dark = evidence["brightness"] is not None and evidence["brightness"] <= rules["dark_brightness"]
        short = set(copy) == {"title"} and count <= rules["short_title"] and "\n" not in copy["title"]
        if dark and short and evidence["density"] <= rules["busy_density"]:
            return "full-bleed", False, "宽幅暗图、低密度与单行短标题适合压图", False
        multiline = count > rules["short_title"] or len(copy) > 1 or any(
            "\n" in value for value in copy.values())
        side = evidence["focus"] and abs(evidence["focus"][0] - 0.5) >= 0.13
        if side and multiline and evidence["density"] <= rules["busy_density"]:
            return "split", False, "宽幅图的偏侧焦点与多行文案适合左右分栏", False
    reason = "保留原图比例并以上图下文阅读" if evidence else "纯描述使用纵向文字安全区"
    return "poem", False, reason, False


def _resolve_fields(template, copy, description, font, weak, photo, inventory):
    from font_match import match_fonts, render_runs

    items = {}
    records = {}
    for slot in template["slots"]:
        field, level = slot["field"], slot["level"]
        if field not in copy:
            continue
        source = copy[field]
        values = source if field == "meta" else [" · ".join(source) if field == "tags" else source]
        items[field] = []
        for index, value in enumerate(values, 1):
            name = f"meta-{index}" if field == "meta" else field
            texts = {level: value}
            if isinstance(font, str) and level != "title" and "title" in copy:
                texts["title"] = copy["title"]
            decision = match_fonts(
                texts=texts, title_px=template["title_px"], image=photo,
                description=description, explicit_font=font, min_px=template["min_px"],
                weak=weak, inventory=inventory,
            )
            resolved = decision["resolved"][level]
            if resolved["missing"]:
                raise ValueError(f"{name}: missing glyphs after font fallback: {resolved['missing']}.")
            logical = decision["logical"]["levels"][level]
            faces = render_runs(decision, level, inventory=inventory)
            for face in faces:
                face["italic"] = face["face_id"] is not None and inventory[face["face_id"]].italic
            items[field].append(TextField(value, logical, faces, slot["max_lines"], slot["align"], name))
            records[name] = {"logical": logical, "resolved": resolved}
    return items, records


def _position_fields(template, items, has_photo, vertical):
    copy_box = template["copy_box"] if has_photo else template["text_only_box"]
    x, y, w, h = copy_box
    gap = template["grid"]["gap"]
    gutter = template["grid"]["gutter"]
    footer = template["footer"]
    meta = items.get("meta", [])
    decorations = []
    positioned = []
    fitted_sizes = {}

    def place(field, box, column=False):
        preferred, minimum = field.level["size_px"], field.level["min_px"]
        size = max(round(minimum), round(preferred - reduction))
        line_height = max(template["line_height"], field.level["line_height"])
        runs, used = field.place(size, box, line_height, column)
        positioned.append((field.field, runs))
        fitted_sizes[field.field] = size
        return used

    limit = max((round(field.level["size_px"] - field.level["min_px"])
                 for fields in items.values() for field in fields), default=0)
    for reduction in range(limit + 1):
        positioned.clear()
        fitted_sizes.clear()
        decorations.clear()
        try:
            cursor = y
            primary = [items[key][0] for key in ("title", "lead", "body") if key in items]
            if vertical and primary:
                reserve = h // 3 if meta else 0
                right = x + w
                for field in primary:
                    width = place(field, (x, y, right - x, h - reserve), True)
                    right -= width + gap
                cursor = y + h - reserve + (gap if meta else 0)
            else:
                for field in primary:
                    cursor += place(field, (x, cursor, w, y + h - cursor)) + gap

            cell = (w - gutter) // template["grid"]["columns"]
            for row in zip_longest(meta[::2], meta[1::2]):
                heights = []
                for column, field in enumerate(row):
                    if field is not None:
                        left = x + column * (cell + gutter)
                        heights.append(place(field, (left, cursor + 8, cell, y + h - cursor - 8)))
                        decorations.append((f"{field.field}-rule", (left, cursor, cell, 1), "divider"))
                cursor += max(heights) + gap

            fx, fy, fw, fh = footer["box"]
            tags, page = items.get("tags"), items.get("page")
            if tags or page:
                decorations.append(("footer-rule", (fx, fy, fw, 1), "divider"))
            if tags:
                tag_width = fw - (footer["page_width"] + footer["gap"] if page else 0)
                decorations.append(("tag-mark", (fx, fy + 18, 5, 14), "accent"))
                place(tags[0], (fx + 15, fy + 8, tag_width - 15, fh - 8))
            if page:
                page_width = footer["page_width"]
                place(page[0], (fx + fw - page_width, fy + 8, page_width, fh - 8))
            return positioned, decorations, fitted_sizes
        except Overflow as error:
            if reduction == limit:
                raise Overflow(f"Copy overflow at minimum font size in {template['id']}: {error}") from error


def _font_summary(records, advice):
    if not records:
        group = advice["logical"]["content"]["font_group"]
        return f"字体：{group}（无文案，待解析实际字形）。"
    groups = list(dict.fromkeys(record["logical"]["font_group"] for record in records.values()))
    runs = [(record, run) for record in records.values() for run in record["resolved"]["runs"] if run["family"]]
    families = list(dict.fromkeys(run["family"] for _, run in runs))
    substitutions = list(dict.fromkeys(
        f"{record['logical']['family']} → {run['family']}" for record, run in runs
        if run["status"] == "fallback"
    ))
    note = "；替代 " + "、".join(substitutions) if substitutions else "；使用首选字体"
    return f"字体：{'、'.join(groups)}；实际 {'、'.join(families)}{note}。"


def render_layout(payload, *, image_root=Path.cwd(), inventory=None):
    """Return named output bytes only after full validation and rendering."""
    from font_match import match_fonts, scan_fonts

    shared, copy, font, weak, subject = _input(payload)
    palette = decide(shared, image_root=image_root)
    if palette["status"] != "ok":
        selected_palette = palette["palette"]
        locked_palette = (selected_palette["id"] or "explicit HEX") if selected_palette else None
        message = palette["error"]["message"]
        raise ValueError(f"{locked_palette}: {message}" if locked_palette else message)
    roles = {key: value["hex"] for key, value in palette["roles"].items()}
    source = shared.get("image")
    image_bytes = (image_root / source).read_bytes() if source else None
    photo = read_photo(BytesIO(image_bytes)) if image_bytes is not None else None
    evidence = photo_evidence(photo, subject) if photo else None
    description = shared.get("description") or ""
    selected, vertical, reason, locked = _select(shared["explicit"].get("layout"), description, evidence, copy)
    failed = []
    inventory = (scan_fonts() if copy else ()) if inventory is None else inventory
    if isinstance(font, dict) and font.keys() - {"title", "body", "label", "footnote"}:
        raise ValueError("explicit.font mapping supports title, body, label and footnote.")
    for candidate in (selected,) if locked else dict.fromkeys((selected, "archive", "poem")):
        template = load_template(candidate)
        # C receives the source so that its classification, face inventory and fallback remain authoritative.
        items, fonts = _resolve_fields(template, copy, description, font, weak, photo, inventory)
        try:
            fields, decorations, sizes = _position_fields(template, items, bool(photo), vertical)
        except Overflow as error:
            failed.append(str(error))
            continue
        break
    else:
        raise Overflow(" ".join(failed))

    advice = None
    if not fonts:
        advice = match_fonts(texts={}, title_px=template["title_px"], image=photo, description=description,
                             explicit_font=font, weak=weak, inventory=inventory)
    for field, size in sizes.items():
        fonts[field]["rendered_px"] = size

    outputs = {}
    placement = overlay = local_contrast = None
    if photo or copy:
        scene = Scene(*template["canvas"], copy.get("title", template["name"]))
        scene.rect("background", (0, 0, *template["canvas"]), roles["background"])
        scrim = template["scrim"] if fields else None
        if photo:
            layers, placement = place_photo(photo, template, subject, bool(scrim))
            scene.photos(layers, placement["frame"])
        paint = roles["body_text"]
        if scrim:
            channels = bytes.fromhex(roles["background"][1:])
            shade = "#" + bytes(channel // 5 for channel in channels).hex().upper()
            scene.rect("text-scrim", scrim["box"], shade, scrim["opacity"])
            paint = "#FFFFFF"
            overlay = {"scrim": shade, "opacity": scrim["opacity"], "text": paint,
                       "details": "#C9C9C9", "formula": "floor(sRGB background channels / 5)"}
        for name, box, role in decorations:
            scene.rect(name, box, overlay["details"] if overlay else roles[role])
        threshold = load_role_rules()["contrast"]["body_text"]
        local_contrast = scene.validate_text_contrast(fields, paint, threshold)
        for name, runs in fields:
            scene.text(name, runs, paint)
        outputs = scene.outputs()

    layout_name = "纵向诗式（竖排）" if vertical else template["name"]
    if failed:
        reason += f"；初选 {selected} 超出容量，采用 {template['id']}"
    photo_reason = {"protected-cover": "按主体框裁切", "contain": "完整保留照片",
                    "contain-over-photo-extension": "完整保留照片并铺底延展"}
    if placement:
        reason += "；" + photo_reason[placement["method"]]
    elif not copy:
        reason += "；仅给出版式建议"
    summary = [f"版式：{layout_name}（{reason}）。", palette["summary"][1], _font_summary(fonts, advice)]
    decision = {
        "schema_version": 1, "status": "rendered" if outputs else "advice",
        "input_hash": sha256_json({"palette_input": palette["input_hash"], "copy": copy,
                                   "font": font, "weak": weak, "subject": subject,
                                   "image": sha256(image_bytes).hexdigest() if source else None}),
        "layout": {"id": template["id"], "requested": ("vertical" if vertical else selected) if locked else None,
                   "vertical": vertical, "reason": reason, "rejected": failed},
        "image_evidence": evidence, "placement": placement, "overlay": overlay,
        "minimum_local_text_contrast": local_contrast, "palette": palette,
        "fonts": fonts, "font_advice": advice, "summary": summary,
    }
    outputs["decision.json"] = (canonical_json(decision) + "\n").encode("utf-8")
    outputs["explanation.txt"] = ("\n".join(summary) + "\n").encode("utf-8")
    return outputs


class LayoutArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(1, f"Error: {message}\n")


def main(argv=None):
    parser = LayoutArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="JSON input. Relative image paths are based here.")
    parser.add_argument("--output-dir", required=True, type=Path, help="A new directory for the finished bundle.")
    args = parser.parse_args(argv)
    target = args.output_dir
    try:
        if target.exists() or target.is_symlink():
            raise ValueError(f"Output directory already exists: {target}.")
        outputs = render_layout(_json(args.input), image_root=args.input.parent)
        with TemporaryDirectory(dir=target.parent, prefix=".image-layout-") as temp:
            bundle = Path(temp) / "bundle"
            bundle.mkdir()
            for name, content in outputs.items():
                (bundle / name).write_bytes(content)
            bundle.rename(target)
        print(outputs["explanation.txt"].decode("utf-8"), end="")
        return 0
    except (OSError, ValueError, ImageCms.PyCMSError, Image.DecompressionBombError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
