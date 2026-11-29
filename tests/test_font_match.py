import json
import shutil

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTCollection, TTFont
from PIL import Image

from scripts import font_match


def _make_font(path, family, characters, weight=400):
    cmap = {ord(char): f"glyph{ord(char)}" for char in characters}
    names = [".notdef", *cmap.values()]
    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder(names)
    builder.setupCharacterMap(cmap)
    builder.setupGlyf({name: TTGlyphPen(None).glyph() for name in names})
    builder.setupHorizontalMetrics({name: (600, 0) for name in names})
    builder.setupHorizontalHeader(ascent=900, descent=-100)
    builder.setupNameTable({"familyName": family, "styleName": str(weight)})
    builder.setupOS2(usWeightClass=weight)
    builder.setupPost()
    builder.save(path)


@pytest.fixture
def inventory(tmp_path, monkeypatch):
    latin = tmp_path / "latin.ttf"
    bold = tmp_path / "latin-bold.ttf"
    cjk = tmp_path / "han.ttf"
    risk = tmp_path / "risk.ttf"
    _make_font(latin, "Microsoft YaHei", "AB ")
    _make_font(bold, "Microsoft YaHei", "AB ", 600)
    _make_font(cjk, "SimSun", "中文一 ")
    _make_font(risk, "nzgrKangxi", "中")
    collection = TTCollection()
    collection.fonts = [TTFont(bold), TTFont(cjk)]
    collection_path = tmp_path / "collection.ttc"
    collection.save(collection_path)
    collection.close()
    broken = tmp_path / "broken.ttf"
    broken.write_bytes(b"not a font")
    monkeypatch.setattr(font_match, "_font_files", lambda roots: (latin, collection_path, broken, risk))
    return font_match.scan_fonts()


TEXTS = {"title": "山", "body": "花", "label": "01", "footnote": "注"}


@pytest.mark.parametrize(("category", "group"), [
    ("photo", "sans"), ("modern", "sans"), ("illustration", "serif"), ("paper", "serif"),
])
def test_content_categories_and_label_font(category, group):
    record = font_match.match_fonts(texts=TEXTS, title_px=100, image_category=category,
                                    description="modern paper", inventory=[])
    logical = record["logical"]
    assert logical["content"] == {"rule": "category", "category": category, "font_group": group}
    assert logical["levels"]["body"]["font_id"] == f"source-han-{group}"
    assert logical["levels"]["label"]["font_id"] == "mono-consolas"


def test_image_heuristic_and_low_confidence_default(tmp_path):
    photo = Image.new("RGB", (32, 32))
    photo.putdata([((i * 79) % 251, (i * 113) % 253, (i * 47) % 255) for i in range(1024)])
    path = tmp_path / "photographic.png"
    photo.save(path)
    flat = Image.new("RGB", (32, 32))
    flat.putdata([(255, 0, 0) if i % 32 < 16 else (0, 50, 255) for i in range(1024)])
    for image, category in [(path, "photo"), (flat, "illustration")]:
        result = font_match.match_fonts(texts=TEXTS, title_px=100, image=image, inventory=[])
        assert result["logical"]["content"]["rule"] == "image"
        assert result["logical"]["content"]["category"] == category
        assert str(path) not in json.dumps(result)
    flat.paste((248, 242, 228), (0, 0, 32, 32))
    result = font_match.match_fonts(texts=TEXTS, title_px=100, image=flat, inventory=[])
    assert result["logical"]["content"]["rule"] == "default"
    assert result["logical"]["content"]["font_group"] == "serif"


def test_category_rule_is_editable_json(tmp_path, monkeypatch):
    for name in ("typography_index.json", "type_hierarchy.json", "typography_rules.json"):
        shutil.copyfile(font_match._REFERENCES / name, tmp_path / name)
    monkeypatch.setattr(font_match, "_REFERENCES", tmp_path)
    path = tmp_path / "typography_rules.json"
    config = json.loads(path.read_text(encoding="utf-8"))
    config["category_groups"]["photo"] = "serif"
    path.write_text(json.dumps(config), encoding="utf-8")
    result = font_match.match_fonts(texts=TEXTS, title_px=100, image_category="photo", inventory=[])
    assert result["logical"]["levels"]["body"]["font_id"] == "source-han-serif"


def test_explicit_fonts_and_title_only_rules():
    base = dict(title_px=100, image_category="modern", inventory=[])
    result = font_match.match_fonts(texts=TEXTS, explicit_font="瘦金体", **base)
    levels = result["logical"]["levels"]
    assert levels["title"]["font_id"] == "shoujin"
    assert levels["body"]["font_id"] == "source-han-sans"
    result = font_match.match_fonts(texts=TEXTS, explicit_font={"body": "FangSong"},
                                    default_fonts={"body": "Arial", "label": "Arial, sans-serif"}, **base)
    levels = result["logical"]["levels"]
    assert levels["body"]["font_id"] == "fangsong"
    assert levels["label"]["stack"] == ["Arial", "sans-serif"]
    for restricted in ("shoujin", "兰亭行书", "Huiwen-Tsukiji-5"):
        with pytest.raises(ValueError, match="title-only.*body"):
            font_match.match_fonts(texts={"title": "山"}, explicit_font={"body": restricted}, **base)
    with pytest.raises(ValueError, match="title-only"):
        font_match.match_fonts(texts={"body": "花"}, explicit_font="兰亭行书", **base)


@pytest.mark.parametrize(("weak", "ratios"), [(False, [100, 40, 32, 20]), (True, [100, 55, 38, 25])])
def test_type_scale_and_line_height(weak, ratios):
    result = font_match.match_fonts(texts=TEXTS, title_px=120, weak=weak, inventory=[])
    levels = result["logical"]["levels"].values()
    assert [row["ratio"] for row in levels] == ratios
    assert [row["size_px"] for row in levels] == pytest.approx([1.2 * ratio for ratio in ratios])
    assert [row["weight"] for row in levels] == [600, 400, 500, 300]
    assert [row["line_height"] for row in levels] == [1.3] * 4


def test_minimum_override_description_and_omissions():
    result = font_match.match_fonts(texts={"body": " 早春 ", "label": " ", "footnote": "注"},
                                    title_px=20, sizes_px={"title": 24, "body": 9}, min_px={"body": 12},
                                    description="纸感，字阶弱一点", inventory=[])
    logical = result["logical"]
    assert logical["title_px"] == 24 and logical["weak"]
    assert logical["content"]["term"] == "纸感"
    assert list(logical["levels"]) == ["body", "footnote"]
    body = logical["levels"]["body"]
    assert (body["text"], body["nominal_px"], body["size_px"], body["clamped"]) == (" 早春 ", 9, 12, True)
    assert logical["levels"]["footnote"]["size_px"] == 6
    clamped = font_match.match_fonts(texts=TEXTS, title_px=20, min_px={"title": 100}, inventory=[])
    levels = clamped["logical"]["levels"]
    assert (levels["title"]["nominal_px"], levels["title"]["size_px"], levels["title"]["clamped"]) == (20, 100, True)
    assert levels["body"]["size_px"] == 40
    with pytest.raises(ValueError, match="positive, finite"):
        font_match.match_fonts(texts=TEXTS, title_px=100, min_px=float("nan"), inventory=[])


def test_cjk_coverage_per_run_and_runtime_ttc_index(inventory):
    result = font_match.match_fonts(texts={"title": "AB中文\r\n𰻞B"}, title_px=80,
                                    image_category="photo", inventory=inventory)
    resolved = result["resolved"]["title"]
    assert len(inventory) == 4
    assert resolved["family"] == "Microsoft YaHei"
    assert resolved["candidate_families"] == ["Microsoft YaHei", "SimSun"]
    assert resolved["coverage"] == pytest.approx(5 / 6, abs=1e-6)
    assert resolved["fallbacks"] == [
        {"family": "Microsoft YaHei", "characters": ["A", "B"]},
        {"family": "SimSun", "characters": ["中", "文"]},
    ]
    assert resolved["missing"] == ["𰻞"]
    assert any("缺字：𰻞" in warning for warning in result["warnings"])
    runs = font_match.render_runs(result, "title", inventory=inventory)
    assert [(row["text"], row["family"], row["index"], row["weight"]) for row in runs] == [
        ("AB", "Microsoft YaHei", 0, 600), ("中文", "SimSun", 1, 400),
        ("\r\n", None, None, None), ("𰻞", None, None, None), ("B", "Microsoft YaHei", 0, 600),
    ]
    assert runs[1]["path"].endswith("collection.ttc")
    assert "path" not in result["resolved"]["title"]["runs"][1]


def test_box_risk_and_logic_independent_of_local_fonts(inventory):
    params = dict(texts={"body": "中文"}, title_px=50, explicit_font="nzgr-kangxi")
    local = font_match.match_fonts(**params, inventory=inventory)
    absent = font_match.match_fonts(**params, inventory=[])
    assert json.dumps(local["logical"], ensure_ascii=False) == json.dumps(absent["logical"], ensure_ascii=False)
    assert local["resolved"]["body"]["family"] == "nzgrKangxi"
    assert local["resolved"]["body"]["box_risk"] == ["nzgrKangxi"]
    assert local["resolved"]["body"]["missing"] == []
    assert absent["resolved"]["body"]["missing"] == ["中", "文"]
