import json
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest
from PIL import Image, ImageChops

from test_export_smoke import REPO_ROOT, RENDERER_AVAILABLE, run_single_page


REFERENCE = REPO_ROOT / "references/page_layouts/auto_paint.json"
LIBRARY = REPO_ROOT / "templates/page_layouts"
BASELINE = {"type_foreground_cover", "arc_perspective_cards", "city_wheel",
            "image_fade_profile", "torn_paper_diagonal"}
USER_PICTURE_LAYOUTS = {"arc_perspective_cards", "city_wheel"}
CASES = {
    "type_foreground_cover": ("image", {"TITLE": "Go", "SUBTITLE": "Study"}),
    "single_big_number": ("text", {"METRIC": "28", "CAPTION": "Reported total"}),
    "city_wheel": ("explicit", {"ARC_TITLE": "CITIES", "PAGE_NUMBER": "1", "TOTAL": "3",
                                "SECTION_NAME": "Set", "TITLE": "City", "TAGLINE": "N",
                                "SUBTITLE": "Profile", "VALUE_1": "2", "NOTE_1": "Count",
                                "VALUE_2": "3", "NOTE_2": "Area", "SOURCE": "Archive"}),
    "image_fade_profile": ("conflict", {
        "SECTION_NAME": "Profile", "TITLE": "City", "SUBTITLE": "S",
        **{f"{key}_{index}": value for index in range(1, 5)
           for key, value in (("LABEL", "Set"), ("VALUE", "2"), ("NOTE", "Notes"))},
        "KEY_MESSAGE": "City", "TAGLINE": "N", "CONTENT_AREA": "Study", "SOURCE": "Archive",
    }),
    "arc_perspective_cards": ("explicit", {"TITLE": "City", "SECTION_NAME": "Set", "SUBTITLE": "N",
                                           "KEY_MESSAGE": "Notes", "CONTENT_AREA": "Study"}),
    "torn_paper_diagonal": ("explicit", {"TITLE": "City", "SUBTITLE": "Set", "CONTENT_AREA": "Study"}),
}


def layout_svg(layout, root=LIBRARY):
    source, = (root / layout / "templates").glob("*.svg")
    return source


def write_request(root, payload):
    request = root / "request.json"
    request.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return request


def reference_image(root):
    palette = json.loads((REPO_ROOT / "templates/color_palettes/P07/palette.json").read_bytes())
    image = Image.new("RGB", (5, 1))
    image.putdata([tuple(bytes.fromhex(swatch["hex"][1:])) for swatch in palette["colors"]])
    image.save(root / "reference.png")


def test_reviewed_color_bindings_cover_baseline_and_do_not_modify_template_structure(monkeypatch):
    monkeypatch.syspath_prepend(str(REPO_ROOT / "scripts"))
    from palette_svg import recolor_svg
    from single_page_compose import _paint_bindings

    bindings = json.loads(REFERENCE.read_bytes())
    assert BASELINE <= bindings.keys()
    assert set(bindings) == set(CASES)
    roles = {role: {"hex": color} for role, color in [
        ("background", "#EEEEFF"), ("accent", "#331144"), ("divider", "#123456"), ("body_text", "#111111"),
    ]}
    for layout, binding in bindings.items():
        original = layout_svg(layout).read_bytes()
        old = ET.fromstring(original)
        paint = _paint_bindings(old, binding)
        result = recolor_svg(original, roles, paint)
        assert result != original, layout
        new = ET.fromstring(result)
        for before, after in zip(old.iter(), new.iter(), strict=True):
            for attribute, role in paint.get(before.get("id"), {}).items():
                assert after.get(attribute) == roles[role]["hex"]
                after.set(attribute, before.get(attribute))
        assert ET.tostring(old) == ET.tostring(new), layout


@pytest.mark.skipif(not RENDERER_AVAILABLE, reason="A real PNG renderer is required for the end-to-end check.")
@pytest.mark.parametrize("layout", CASES)
def test_compose_registered_layout_with_real_native_export(layout, tmp_path, monkeypatch):
    from pptx import Presentation
    monkeypatch.syspath_prepend(str(REPO_ROOT / "scripts"))
    from single_page import inline_preview_pictures
    from svg_to_pptx.pptx_package.media import convert_svg_to_png
    from svg_to_pptx.use_expander import expand_local_use_references, expand_use_data_icons

    scenario, copy = CASES[layout]
    payload = {"template": layout, "copy": copy}
    if scenario in {"image", "conflict"}:
        reference_image(tmp_path)
        payload["image"] = "reference.png"
    if scenario in {"text", "conflict"}:
        payload["description"] = "温暖复古"
    if scenario in {"explicit", "conflict"}:
        payload["explicit"] = {"palette": "P09" if scenario == "conflict" else "P07"}
    if scenario == "conflict":
        payload["explicit"]["font"] = {"title": "Single Page Missing Fixture Font", "body": "Arial"}
        Image.new("RGB", (900, 720), "#B8BCA9").save(tmp_path / "user-photo.png")
        payload["pictures"] = {"main-picture-carrier": "user-photo.png"}
    if scenario == "text":
        del payload["template"]
        payload["allow_template_selection"] = True
    if layout in USER_PICTURE_LAYOUTS:
        Image.new("RGB", (320, 240), "#B8BCA9").save(tmp_path / "user-photo.png")
        payload["pictures"] = {
            picture.get("id"): "user-photo.png"
            for picture in ET.parse(layout_svg(layout)).iter("{http://www.w3.org/2000/svg}image")
        }
    request = write_request(tmp_path, payload)
    output = tmp_path / "result"
    result = run_single_page("compose", request, output)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert {item.name for item in output.iterdir()} == {"page.pptx", "page.png", "source", "decision.json"}
    decision = json.loads((output / "decision.json").read_bytes())
    assert decision["layout"]["id"] == layout
    assert decision["palette"]["trigger"] == ("explicit" if scenario == "conflict" else scenario)
    if scenario in {"image", "explicit", "conflict"}:
        assert decision["palette"]["palette"]["id"] == ("P09" if scenario == "conflict" else "P07")
    assert decision["fonts"] and not any(slot["missing"] for slot in decision["fonts"].values())
    assert decision["paint_bindings"]
    if layout in USER_PICTURE_LAYOUTS:
        assert not (output / "source/images").exists()
        assert decision["pictures"] == {
            "replaced": sorted(payload["pictures"]), "retained_template_pictures": [],
        }
    if scenario == "conflict":
        assert decision["pictures"]["replaced"] == ["main-picture-carrier"]
        title_font = decision["fonts"]["main-title-carrier"]
        assert title_font["font_source"] == "explicit"
        assert title_font["requested_family"] == "Single Page Missing Fixture Font"
        assert title_font["family"] != title_font["requested_family"]
        assert any(run["status"] == "fallback" for run in title_font["runs"])

    source, = (output / "source/templates").glob("*.svg")
    original = ET.parse(layout_svg(layout)).getroot()
    authored = ET.parse(source).getroot()
    assert [e.get("id") for e in authored.iter() if e.get("id")] == [
        e.get("id") for e in original.iter() if e.get("id")]
    assert original.get("viewBox") == authored.get("viewBox")
    assert len(decision["fonts"]) == len(list(authored.iter("{http://www.w3.org/2000/svg}text")))
    svg_tspan = "{http://www.w3.org/2000/svg}tspan"
    for before, after in zip(original.iter(), (e for e in authored.iter() if e.tag != svg_tspan), strict=True):
        assert before.tag == after.tag
        key = before.get("id")
        allowed = set(decision["paint_bindings"].get(key, {}))
        if before.tag.endswith("}text"):
            allowed.update(("font-family", "data-pptx-exact-font"))
        if key in decision["pictures"]["replaced"]:
            allowed.add("href")
        assert {k: v for k, v in before.attrib.items() if k not in allowed} == {
            k: v for k, v in after.attrib.items() if k not in allowed}
    copy_text = "".join(authored.itertext())
    assert "{{" not in copy_text and "SAMPLE" not in copy_text
    assert all(value in copy_text for key, value in copy.items() if key != "ARC_TITLE")

    pptx = Presentation(output / "page.pptx")
    assert len(pptx.slides) == 1
    slide_xml = pptx.slides[0]._element
    text = {"".join(shape.xpath(".//a:t/text()")) for shape in slide_xml.xpath(".//p:sp[p:txBody//a:t]")}
    assert set(value for key, value in copy.items() if key != "ARC_TITLE") <= text
    if scenario == "conflict":
        assert title_font["family"] in slide_xml.xpath(".//a:latin/@typeface | .//a:ea/@typeface")
    slide = pptx.slides[0]
    assert any(tree.xpath(".//p:sp/p:spPr/a:prstGeom | .//p:sp/p:spPr/a:custGeom") for tree in
               (slide_xml, slide.slide_layout._element, slide.slide_layout.slide_master._element))
    if next(original.iter("{http://www.w3.org/2000/svg}image"), None) is not None:
        assert slide_xml.xpath(".//p:pic"), layout
    # The established export contract resolves template icon references before rendering.
    expanded = source.with_name("rerender-source.svg")
    rerender = tmp_path / "rerender.png"
    expand_use_data_icons(authored, output / "source/icons")
    expand_local_use_references(authored)
    inline_preview_pictures(authored, source, output / "source")
    ET.ElementTree(authored).write(expanded, encoding="utf-8")
    assert convert_svg_to_png(expanded, rerender, width=1920, height=1080)
    expanded.unlink()
    with Image.open(output / "page.png") as exported, Image.open(rerender) as reference:
        assert exported.size == (1920, 1080)
        assert ImageChops.difference(exported.convert("RGB"), reference.convert("RGB")).getbbox() is None
        if scenario == "conflict":
            # Far right is outside the fades: verify the actual user image was not silently dropped.
            assert exported.convert("RGB").getpixel((1900, 540)) == (184, 188, 169)

    original_outputs = {name: (output / name).read_bytes() for name in ("page.pptx", "page.png", "decision.json")}
    taken = run_single_page("compose", request, output)
    assert taken.returncode == 1 and "already exists" in taken.stderr
    assert all((output / name).read_bytes() == data for name, data in original_outputs.items())
    if scenario == "text":
        repeated = tmp_path / "repeated"
        repeat = run_single_page("compose", request, repeated)
        assert repeat.returncode == 0, repeat.stderr
        assert (repeated / "decision.json").read_bytes() == original_outputs["decision.json"]
        assert (repeated / "page.png").read_bytes() == original_outputs["page.png"]
        assert (repeated / source.relative_to(output)).read_bytes() == source.read_bytes()


@pytest.mark.parametrize(("payload", "message"), [
    ({"description": "only a topic"}, "Copy must provide"),
    ({"copy": {"TITLE": "Real"}, "template": "cover_serif_frame"}, "no automatic bindings"),
    ({"copy": {"TITLE": "Real"}, "template": "type_foreground_cover"}, "Copy slots mismatch"),
    *[({"copy": CASES[layout][1], "template": layout}, "Supply user images for these picture slots")
      for layout in sorted(USER_PICTURE_LAYOUTS)],
    ({"copy": {"METRIC": "28", "CAPTION": "Report"}, "template": "single_big_number",
      "explicit": {"palette": "P01"}}, "No compliant palette"),
    ({"copy": {"METRIC": "28", "CAPTION": "ABCDEFGHIJ" * 25}, "template": "single_big_number"},
     "overflows the fixed template slot"),
    pytest.param({"copy": CASES["torn_paper_diagonal"][1], "template": "torn_paper_diagonal",
                  "explicit": {"palette": "P09"}}, "cannot meet contrast",
                 marks=pytest.mark.skipif(not RENDERER_AVAILABLE, reason="Actual backdrop PNG is required.")),
])
def test_compose_refuses_invalid_or_unsafe_requests_without_partial_outputs(payload, message, tmp_path):
    request = write_request(tmp_path, payload)
    output = tmp_path / "result"
    result = run_single_page("compose", request, output)
    assert result.returncode == 1 and message in result.stderr, result.stderr
    assert not output.exists()
    assert not list(tmp_path.glob(".page-compose-*"))
