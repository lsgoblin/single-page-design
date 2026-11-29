"""Author a supported registered SVG, then use the existing single-page exporter."""
from __future__ import annotations

from copy import deepcopy
from io import BytesIO
from math import ceil, floor
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from PIL import Image, ImageFont

from palette_colors import contrast
from palette_contract import canonical_json, normalize_text, validate_input
from palette_index import read_json
from palette_match import decide
from palette_svg import recolor_svg

SVG = "{http://www.w3.org/2000/svg}"
MARKER = re.compile(r"\{\{([A-Z][A-Z0-9_]*)\}\}")
PAINT = Path(__file__).resolve().parents[1] / "references/page_layouts/auto_paint.json"
FONT_CATALOG = PAINT.parents[1] / "typography_index.json"


def _source(workspace):
    sources = list((workspace / "templates").glob("*.svg"))
    if len(sources) != 1:
        raise ValueError("Expected exactly one registered template SVG.")
    return sources[0]


def _slots(root):
    slots = {}
    for element in root.iter(SVG + "text"):
        text = element.text or ""
        if match := MARKER.fullmatch(text):
            slots.setdefault(match.group(1), []).append(element)
        elif MARKER.search("".join(element.itertext())):
            raise ValueError("Automatic slots must use standalone SVG text markers.")
    return slots


def _choose_layout(request, copy, catalog, library, bindings):
    requested = request.get("template")
    if requested is not None:
        if not isinstance(requested, str) or requested not in catalog:
            raise ValueError(f"Unknown template: {requested!r}.")
        if requested not in bindings:
            raise ValueError(f"{requested} has no automatic bindings; use init/export for manual authoring.")
        return requested, "explicit template supplies the registered page structure"
    if request.get("allow_template_selection") is not True:
        raise ValueError("Specify a registered template or explicitly allow template selection.")
    matches = [
        layout_id for layout_id in catalog if layout_id in bindings
        and copy.keys() == _slots(ET.parse(_source(library / layout_id)).getroot()).keys()
    ]
    if len(matches) == 1:
        return matches[0], "authorized selection matched the exact supplied copy slots"
    if matches:
        raise ValueError("Multiple templates match the supplied copy slots; choose: " + ", ".join(matches))
    raise ValueError("No enabled template matches the provided copy slots; choose a template and supply its copy.")


def _validate_request(request):
    permitted = {"template", "allow_template_selection", "description", "image", "copy", "pictures", "explicit"}
    if not isinstance(request, dict) or request.keys() - permitted:
        raise ValueError("Invalid page request fields.")
    copy = request.get("copy")
    pictures = request.get("pictures", {})
    explicit = request.get("explicit", {})
    if not isinstance(copy, dict) or any(
        not isinstance(value, str) or not value.strip() or MARKER.search(value)
        or any(ord(ch) < 32 for ch in value) for value in copy.values()
    ):
        raise ValueError("Copy must provide nonempty plain text for each slot; descriptions do not fill slots.")
    if not isinstance(pictures, dict) or any(not isinstance(item, str) or not item for item in pictures.values()):
        raise ValueError("Pictures must map SVG image IDs to local files.")
    if not isinstance(explicit, dict) or explicit.keys() - {"palette", "colors", "font"}:
        raise ValueError("Explicit fields are palette, colors and font.")
    if explicit.get("font") is not None and not isinstance(explicit["font"], (str, dict)):
        raise ValueError("Explicit font must be a font name or a mapping by text level.")
    if "allow_template_selection" in request and not isinstance(request["allow_template_selection"], bool):
        raise ValueError("allow_template_selection must be a boolean.")
    for key in ("image", "description"):
        if request.get(key) is not None and not isinstance(request[key], str):
            raise ValueError(f"{key} must be a string or null.")
    return copy, pictures, explicit


def _paint_bindings(root, binding):
    paint = dict(binding["paint"])
    if role := binding.get("text_paint"):
        for element in root.iter(SVG + "text"):
            paint[element.get("id")] = {"fill": role}
    return paint


def _replace_pictures(root, pictures, source, request_dir, binding):
    elements = {element.get("id"): element for element in root.iter(SVG + "image")}
    if pictures.keys() - elements.keys():
        raise ValueError("Unknown picture slots: " + ", ".join(sorted(pictures.keys() - elements.keys())))
    missing = elements.keys() - pictures.keys()
    if binding.get("requires_user_pictures") and missing:
        raise ValueError("Supply user images for these picture slots: " + ", ".join(sorted(missing)))
    for index, (slot, path) in enumerate(sorted(pictures.items()), 1):
        content = (request_dir / path).read_bytes()
        with Image.open(BytesIO(content)) as picture:
            suffix = {"PNG": ".png", "JPEG": ".jpg"}.get(picture.format)
            if not suffix:
                raise ValueError(f"Picture {slot} must be PNG or JPEG.")
            picture.verify()
        dest = source.parent.parent / "user-images" / f"picture-{index}{suffix}"
        dest.parent.mkdir(exist_ok=True)
        dest.write_bytes(content)
        elements[slot].set("href", "../user-images/" + dest.name)
    return {"replaced": sorted(pictures), "retained_template_pictures": sorted(elements.keys() - pictures.keys())}


def _inherited(element, parents, name, default=None):
    while element is not None:
        if name in element.attrib:
            return element.get(name)
        element = parents.get(element)
    return default


def _title_only_override(choice):
    if isinstance(choice, str):
        key = normalize_text(choice)
        for group in read_json(FONT_CATALOG)["groups"]:
            for font in group["fonts"]:
                if font.get("title_only") and key in {
                    normalize_text(font[field]) for field in ("id", "name", "family")
                }:
                    return {"title": choice}
    return choice


def _font_and_bounds(root, slot, element, fonts, request, explicit_font, reference):
    from font_match import match_fonts, render_runs
    from svg_to_pptx.drawingml.context import IDENTITY_MATRIX
    from svg_to_pptx.drawingml.utils import matrix_multiply, parse_transform_matrix, transform_point

    parents, inventory = fonts
    level = {"title": "title", "subtitle": "label", "footer": "footnote"}.get(
        _inherited(element, parents, "data-pptx-placeholder"), "body")
    level = _inherited(element, parents, "data-text-level", level)
    family = _inherited(element, parents, "font-family")
    size = float(_inherited(element, parents, "font-size", "18"))
    result = match_fonts(
        texts={level: element.text}, title_px=size,
        sizes_px={level: size}, min_px={level: size},
        image=reference, description=request.get("description") or "",
        explicit_font=explicit_font, default_fonts={level: family} if family else None, inventory=inventory,
    )
    resolved = result["resolved"][level]
    logical = result["logical"]["levels"][level]
    if resolved["missing"]:
        raise ValueError(f"Font cannot cover all characters in {slot}: {resolved['missing']}")
    runs = render_runs(result, level, inventory=inventory)
    if not runs or any(not run.get("path") for run in runs):
        raise ValueError(f"No measurable font for {slot}.")

    scale = 4
    letter_spacing = float(_inherited(element, parents, "letter-spacing", "0"))
    svg_weight = _inherited(element, parents, "font-weight", "400")
    weight = {"normal": 400, "bold": 700}.get(svg_weight, int(svg_weight) if svg_weight.isdigit() else 400)
    at = 0.0
    boxes = []
    for run in runs:
        font = ImageFont.truetype(str(run["path"]), round(size * scale), index=run.get("index", 0))
        if run.get("weight_range"):
            axes = font.get_variation_axes()
            font.set_variation_by_axes([
                min(axis["maximum"], max(axis["minimum"], weight))
                if axis["name"].lower() == b"weight" else axis["default"]
                for axis in axes
            ])
        left, top, right, bottom = [value / scale for value in font.getbbox(run["text"], anchor="ls")]
        boxes.append((at + left, top, at + right + max(0, len(run["text"]) - 1) * letter_spacing, bottom))
        at += font.getlength(run["text"]) / scale + len(run["text"]) * letter_spacing
    advance = at - letter_spacing
    x, y = float(element.get("x", "0")), float(element.get("y", "0"))
    anchor = _inherited(element, parents, "text-anchor", "start")
    x -= advance * {"start": 0, "middle": 0.5, "end": 1}[anchor]
    left, top = x + min(box[0] for box in boxes), y + min(box[1] for box in boxes)
    right, bottom = x + max(box[2] for box in boxes), y + max(box[3] for box in boxes)
    if frame := _inherited(element, parents, "data-pptx-bounds"):
        fx, fy, width, height = map(float, frame.split())
        if left < fx - 1 or right > fx + width + 1 or top < fy - 1 or bottom > fy + height + 1:
            raise ValueError(f"Copy overflows the fixed template slot {slot}; shorten the supplied text.")
    ancestry = [element]
    while ancestry[-1] in parents:
        ancestry.append(parents[ancestry[-1]])
    matrix = IDENTITY_MATRIX
    for node in reversed(ancestry):
        matrix = matrix_multiply(matrix, parse_transform_matrix(node.get("transform", "")))
    points = [transform_point(matrix, xx, yy) for xx in (left, right) for yy in (top, bottom)]
    xs, ys = zip(*points)
    _, _, canvas_w, canvas_h = map(float, root.get("viewBox").split())
    if min(xs) < -1 or min(ys) < -1 or max(xs) > canvas_w + 1 or max(ys) > canvas_h + 1:
        raise ValueError(f"Text lies outside the page in slot {slot}.")

    if len({run["family"] for run in runs}) == 1:
        element.set("font-family", runs[0]["family"])
    else:
        element.text = None
        for run in runs:
            ET.SubElement(element, SVG + "tspan", {"font-family": run["family"]}).text = run["text"]
    element.set("data-pptx-exact-font", "true")
    details = dict(resolved, level=level, template_family=family,
                   requested_family=logical["family"], requested_stack=logical["stack"],
                   font_source=logical["source"], svg_font_weight=svg_weight, svg_size_px=size)
    return details, (min(xs), min(ys), max(xs), max(ys))


def _check_photo_ink(source, root, text_boxes):
    """Check recolored text against the authored image and overlays."""
    from single_page import inline_preview_pictures
    from svg_to_pptx.pptx_package.media import convert_svg_to_png

    backdrop = deepcopy(root)
    for element in backdrop.iter(SVG + "text"):
        element.set("display", "none")
    inline_preview_pictures(backdrop, source, source.parent.parent)
    with TemporaryDirectory(prefix=".contrast-", dir=source.parent) as folder:
        subtree = Path(folder)
        svg, png = subtree / "backdrop.svg", subtree / "backdrop.png"
        ET.ElementTree(backdrop).write(svg, encoding="utf-8")
        if not convert_svg_to_png(svg, png, width=1280, height=720):
            raise RuntimeError("Could not verify contrast against the rendered template backdrop.")
        with Image.open(png) as background:
            surface = background.convert("RGB")
            for slot, fill, size, bounds in text_boxes:
                left, top, right, bottom = bounds
                region = surface.crop((max(0, floor(left)), max(0, floor(top)),
                                       min(surface.width, ceil(right)), min(surface.height, ceil(bottom))))
                if any(contrast(fill, "#" + bytes(pixel).hex()) < (3 if size >= 24 else 4.5)
                       for pixel in set(region.getdata())):
                    raise ValueError(f"Text in {slot} cannot meet contrast against the template's bitmap backdrop.")


def _native_inventory(path):
    from pptx import Presentation

    presentation = Presentation(path)
    slide = presentation.slides[0]._element
    return {
        "slides": len(presentation.slides),
        "native_text_shapes": len(slide.xpath(".//p:sp[p:txBody//a:t]")),
        "native_shape_objects": len(slide.xpath(".//p:sp")),
        "independent_pictures": len(slide.xpath(".//p:pic")),
        "bitmap_filled_shapes": len(slide.xpath(".//p:sp[.//a:blip]")),
    }


def compose_page(request_path, output_dir, *, catalog, library, initialize, export):
    if output_dir.exists():
        raise ValueError("Page bundle already exists; choose a new output directory.")
    if not output_dir.parent.is_dir():
        raise ValueError("Parent of page bundle must already exist.")
    request = read_json(request_path)
    request_dir = request_path.resolve().parent
    copy, pictures, explicit = _validate_request(request)
    bindings = read_json(PAINT)
    layout_id, reason = _choose_layout(request, copy, catalog, library, bindings)
    binding = bindings[layout_id]
    reference = request_dir / request["image"] if request.get("image") else None
    if reference is not None:
        with Image.open(reference) as image:
            image.verify()
    description = request.get("description")
    palette_input = {"mode": "ppt-layout", "image": request.get("image"), "description": description,
                     "explicit": {key: explicit[key] for key in ("palette", "colors") if key in explicit}}
    validate_input(palette_input)
    palette = None
    if reference or (description and description.strip()) or explicit.get("palette") or explicit.get("colors"):
        palette = decide(palette_input, image_root=request_dir)
        if palette["status"] != "ok":
            selected = palette["palette"]
            raise ValueError(f"No compliant palette for {selected['id'] if selected and selected['id'] else 'page'}.")

    with TemporaryDirectory(prefix=".page-compose-", dir=output_dir.parent) as directory:
        delivery = Path(directory) / "delivery"
        delivery.mkdir()
        workspace = delivery / "source"
        initialize(layout_id, workspace, include_images=not binding.get("requires_user_pictures"))
        source = _source(workspace)
        original = source.read_bytes()
        root = ET.fromstring(original)
        slots = _slots(root)
        if slots.keys() != copy.keys():
            raise ValueError(f"Copy slots mismatch; missing={sorted(slots.keys() - copy.keys())}; "
                             f"unexpected={sorted(copy.keys() - slots.keys())}.")
        paint = _paint_bindings(root, binding) if palette else {}
        if palette:
            root = ET.fromstring(recolor_svg(original, palette["roles"], paint))
            slots = _slots(root)

        from font_match import scan_fonts
        fonts = ({child: parent for parent in root.iter() for child in parent}, scan_fonts())
        font_override = _title_only_override(explicit.get("font"))
        resolutions, text_boxes = {}, []
        for slot, elements in slots.items():
            for occurrence, element in enumerate(elements, 1):
                element.text = copy[slot]
                resolved, bounds = _font_and_bounds(root, slot, element, fonts, request, font_override,
                                                    reference)
                key = element.get("id") or f"slot:{slot}:{occurrence}"
                resolutions[key] = dict(resolved, slot=slot)
                if palette and binding.get("photo_ink_check"):
                    size = float(_inherited(element, fonts[0], "font-size", "18"))
                    text_boxes.append((slot, element.get("fill"), size, bounds))
        picture_details = _replace_pictures(root, pictures, source, request_dir, binding)
        ET.register_namespace("", SVG[1:-1])
        ET.ElementTree(root).write(source, encoding="utf-8", xml_declaration=True)
        if text_boxes:
            _check_photo_ink(source, root, text_boxes)
        pptx = delivery / "page.pptx"
        if export(workspace, pptx):
            raise RuntimeError("Single-page export failed; no page bundle was published.")
        decision = {
            "layout": {"id": layout_id, "reason": reason},
            "palette": palette, "paint_bindings": paint, "fonts": resolutions,
            "pictures": picture_details, "pptx_inventory": _native_inventory(pptx),
            "notes": [
                "PNG is the matching SVG source preview with template icons resolved, not a PowerPoint screenshot.",
                "Photos, masks and other original raster details remain raster; text is not baked into the PNG.",
                "Font runs record the local resolved families; on another machine PowerPoint may substitute fonts.",
            ],
        }
        if palette and any(element.get("id") not in paint for elements in slots.values() for element in elements):
            decision["notes"].append("Text outside the paint bindings keeps its template ink.")
        (delivery / "decision.json").write_bytes(canonical_json(decision).encode("utf-8") + b"\n")
        if output_dir.exists():
            raise ValueError("Page bundle already exists; no files were replaced.")
        delivery.rename(output_dir)
