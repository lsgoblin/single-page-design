import json
from io import BytesIO
from pathlib import Path
import subprocess
import sys
from xml.etree import ElementTree as ET

from PIL import Image, ImageDraw
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from font_match import scan_fonts
from image_layout import LAYOUTS, TEMPLATES, _select, load_template, render_layout
from image_layout_photo import contains, photo_evidence, place_photo
from image_layout_text import _break_after

NS = {"s": "http://www.w3.org/2000/svg"}
SHORT = {"title": "When the tide recedes"}
MEDIUM = {
    **SHORT, "lead": "An afternoon on the north shore",
    "body": "The water pulls back below the old pier. Its steps hold the last light of the day.",
    "meta": ["Location  North Shore", "Date  2026-11-28"],
    "tags": ["Coast", "Field notes"], "page": "01"
}
LONG = {
    **MEDIUM,
    "body": (
        "At low tide, the old pier shows how the shore was built. Above the last step, shallow cuts "
        "mark where generations of ferries tied up. Below it, the stones turn green and the pools "
        "hold the sky. By evening the water reaches the railing and the marks disappear again."
    ),
    "meta": [*MEDIUM["meta"], "Weather  Clear", "Series  Shoreline"],
}


@pytest.fixture(scope="module")
def inventory():
    return scan_fonts()


def _source(path, size):
    w, h = size
    image = Image.new("RGB", size, "#E7ECEF")
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, h // 2, w, h), fill="#31617C")
    draw.rectangle((w // 8, h // 5, w // 4, 4 * h // 5), fill="#BC673D")
    image.save(path)
    return image


def _svg(payload):
    return ET.fromstring(payload["layout.svg"])


def _dec(payload):
    return json.loads(payload["decision.json"])


def test_template_contract_and_editable_master():
    for name in LAYOUTS:
        assert load_template(name)["canvas"] == [900, 1200]
    master = ET.parse(TEMPLATES / "archive.svg")
    assert master.getroot().get("viewBox") == "0 0 900 1200"
    for field in ("title", "lead", "body", "tags", "page"):
        assert master.find(f".//s:text[@id='{field}']", NS) is not None


@pytest.mark.parametrize("size", [(200, 300), (260, 260), (320, 180)])
@pytest.mark.parametrize("copy", [SHORT, MEDIUM, LONG], ids=["short", "medium", "long"])
def test_archive_preserves_content_and_frame(size, copy, inventory, tmp_path):
    _source(tmp_path / "input.png", size)
    args = {"image": "input.png", "copy": copy, "explicit": {"layout": "编辑／档案式", "palette": "P07"}}
    result = render_layout(args, image_root=tmp_path, inventory=inventory)
    decision = _dec(result)
    assert decision["layout"]["id"] == "archive"
    assert decision["placement"]["method"] == "contain"
    assert contains(decision["placement"]["frame"], decision["placement"]["photo_box"])
    assert decision["minimum_local_text_contrast"] >= 4.5
    assert decision["palette"]["palette"]["id"] == "P07"
    assert len(result["explanation.txt"].decode("utf-8").splitlines()) == 3
    with Image.open(BytesIO(result["layout.png"])) as image:
        assert image.size == (900, 1200)
        assert len(image.getcolors(1_000_000)) > 20
        x, y, w, h = decision["placement"]["photo_box"]
        assert image.getpixel((x + w // 2, y + h // 4)) == (231, 236, 239)
    svg = _svg(result)
    assert len(svg.findall(".//s:image", NS)) == 1
    assert svg.get("viewBox") == "0 0 900 1200"
    for field in ("title", "lead", "body", "page"):
        element = svg.find(f".//s:text[@id='{field}']", NS)
        if field not in copy:
            assert element is None
        else:
            pieces = ["".join(run.itertext()) for run in element]
            assert "".join("".join(pieces).split()) == "".join(copy[field].split())
    metadata = [node for node in svg.findall(".//s:text", NS) if node.get("id", "").startswith("meta-")]
    assert len(metadata) == len(copy.get("meta", []))


def test_recolor_changes_only_paint_and_outputs_are_stable(inventory, tmp_path):
    _source(tmp_path / "input.png", (260, 260))
    payload = {"image": "input.png", "copy": LONG, "explicit": {"layout": "archive", "palette": "P07"}}
    first = render_layout(payload, image_root=tmp_path, inventory=inventory)
    assert render_layout(payload, image_root=tmp_path, inventory=inventory) == first
    payload["explicit"] = {"layout": "archive", "colors": ["#000000", "#FFFFFF"]}
    second = render_layout(payload, image_root=tmp_path, inventory=inventory)
    assert first["layout.png"] != second["layout.png"]
    assert first["layout.svg"] != second["layout.svg"]
    for svg in (a := _svg(first), b := _svg(second)):
        for element in svg.iter():
            for paint in ("fill", "stroke"):
                element.attrib.pop(paint, None)
    assert ET.tostring(a) == ET.tostring(b)


def test_focus_crop_and_overlay_protect_photo_and_text(inventory, tmp_path):
    image = Image.new("RGB", (600, 250), "#FFFFFF")
    image.save(tmp_path / "bright.png")
    evidence = photo_evidence(image.convert("RGBA"), None)
    assert evidence["focus"] is None
    assert evidence["brightness"] == 1
    payload = {"image": "bright.png", "copy": SHORT, "explicit": {"layout": "full-bleed"}}
    result = render_layout(payload, image_root=tmp_path, inventory=inventory)
    decision = _dec(result)
    assert decision["placement"]["method"] == "contain-over-photo-extension"
    assert contains(decision["placement"]["clear_frame"], decision["placement"]["photo_box"])
    assert decision["overlay"]["text"] == "#FFFFFF"
    assert decision["minimum_local_text_contrast"] > 4.5
    assert _svg(result).find(".//s:rect[@id='text-scrim']", NS) is not None
    with Image.open(BytesIO(result["layout.png"])) as png:
        assert max(png.getpixel((10, 800))) < 115
    focal = [0.1, 0.1, 0.1, 0.2]
    _, place = place_photo(image.convert("RGBA"), load_template("full-bleed"), focal, True)
    assert place["method"] == "protected-cover"
    x, y, w, h = place["photo_box"]
    assert contains(place["clear_frame"], (x + 0.1 * w, y + 0.1 * h, 0.1 * w, 0.2 * h))
    payload["focal_box"] = [0.2, 0.8, 0.6, 0.2]
    decision = _dec(render_layout(payload, image_root=tmp_path, inventory=inventory))
    assert decision["placement"]["method"] == "contain-over-photo-extension"


def test_selection_uses_evidence_and_keeps_explicit_choices():
    dark = {"aspect": 1.8, "brightness": 0.18, "focus": None, "density": 0.04}
    side = dict(dark, focus=[0.18, 0.55], brightness=0.58)
    assert _select(None, "", dark, SHORT)[0] == "full-bleed"
    assert _select(None, "", dict(dark, density=0.35), SHORT)[0] == "poem"
    assert _select(None, "", side, {"body": LONG["body"][:65]})[0] == "split"
    assert _select(None, "", dict(side, focus=None), {"body": LONG["body"][:65]})[0] == "poem"
    assert _select(None, "", dict(side, aspect=1.0), SHORT)[0] == "poem"
    assert _select(None, "冷色的旧港档案", dark, SHORT)[0] == "archive"
    assert _select("archive", "全出血", dark, SHORT)[0] == "archive"
    assert _select(None, "纵向诗式，竖排", dark, SHORT)[:2] == ("poem", True)
    with pytest.raises(ValueError, match="Conflicting"):
        _select(None, "全出血，左图右文", dark, SHORT)
    with pytest.raises(ValueError, match="环形"):
        _select("环形", "", dark, SHORT)
    with pytest.raises(ValueError, match="requires an image"):
        _select("split", "", None, SHORT)


def test_description_and_blank_fields(inventory):
    description = "冷色调，安静的北方海岸"
    advice = render_layout({"description": description, "copy": {"title": " ", "meta": [""]}}, inventory=inventory)
    assert set(advice) == {"explanation.txt", "decision.json"}
    assert _dec(advice)["status"] == "advice"
    assert len(advice["explanation.txt"].decode().splitlines()) == 3
    text_only = render_layout({"description": description, "copy": {"title": "Low tide", "page": ""}},
                              inventory=inventory)
    svg = _svg(text_only)
    assert svg.find(".//s:image", NS) is None
    assert svg.find(".//s:rect[@id='footer-rule']", NS) is None
    assert description not in text_only["layout.svg"].decode()


def test_font_substitution_reports_actual_family(inventory):
    results = render_layout({"description": "静谧 黑白", "copy": SHORT,
                             "explicit": {"font": "Image Layout Uninstalled Test Font"}}, inventory=inventory)
    decision = _dec(results)
    assert decision["palette"]["palette"]["colors"] == ["#FFFFFF", "#000000"]
    assert decision["fonts"]["title"]["resolved"]["coverage"] == 1
    assert "Image Layout Uninstalled Test Font → " in decision["summary"][2]
    assert not decision["fonts"]["title"]["resolved"]["requested_available"]


def test_cjk_breaks_and_vertical_render(inventory):
    assert not _break_after("海岸，北", 2)
    assert not _break_after("海岸（北）", 3)
    assert _break_after("海岸北", 2)
    copy = {"title": "潮水退去以后", "body": "水线沿石阶退去，石缝里露出海藻。", "meta": ["地点　北岸"]}
    try:
        result = render_layout({"description": "竖排", "copy": copy}, inventory=inventory)
    except ValueError as error:
        if "missing glyphs" in str(error):
            pytest.skip("Requires a locally installed CJK font")
        raise
    assert _dec(result)["layout"]["vertical"]
    assert _dec(result)["layout"]["requested"] == "vertical"
    spans = _svg(result).findall(".//s:text[@id='title']/s:tspan", NS)
    assert "".join(span.text for span in spans) == copy["title"]
    baselines = [float(span.get("y")) for span in spans]
    assert baselines[2] > baselines[3]
    assert all(abs(first - second) < 25 for first, second in zip(baselines[:3], baselines[3:]))


def test_cli_atomic_overflow_then_success(tmp_path):
    source = tmp_path / "input.json"
    output = tmp_path / "out"
    args = [sys.executable, str(ROOT / "scripts" / "image_layout.py"), str(source), "--output-dir", str(output)]
    payload = {"description": "cool archive", "explicit": {"layout": "archive"},
               "copy": {"title": "Words that cannot all fit. " * 150}}
    source.write_text(json.dumps(payload), encoding="utf-8")
    failure = subprocess.run(args, capture_output=True, timeout=90)
    assert failure.returncode == 1
    assert b"minimum font size in archive" in failure.stderr
    assert b"title" in failure.stderr
    assert not output.exists()
    assert not list(tmp_path.glob(".image-layout-*"))
    payload["copy"] = SHORT
    payload["explicit"]["palette"] = "P01"
    source.write_text(json.dumps(payload), encoding="utf-8")
    conflict = subprocess.run(args, capture_output=True, timeout=90)
    assert conflict.returncode == 1
    assert b"P01: No role assignment" in conflict.stderr
    assert not output.exists()
    del payload["explicit"]["palette"]
    source.write_text(json.dumps(payload), encoding="utf-8")
    success = subprocess.run(args, capture_output=True, timeout=90)
    assert success.returncode == 0, success.stderr.decode()
    assert set(path.name for path in output.iterdir()) == {
        "layout.svg", "layout.png", "decision.json", "explanation.txt"
    }
    assert len(success.stdout.decode().splitlines()) == 3
