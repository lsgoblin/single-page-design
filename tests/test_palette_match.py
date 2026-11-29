import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
FIXTURES = Path(__file__).parent / "fixtures" / "palette_cases"
sys.path.insert(0, str(SCRIPTS))
from palette_colors import contrast
from palette_contract import canonical_json, load_keyword_rules, normalize_text, validate_decision
from palette_index import build_index, index_bytes
from palette_match import _rank, decide, keyword_evidence
from palette_svg import recolor_svg


@pytest.mark.parametrize("path", sorted(FIXTURES.glob("case-*.json")), ids=lambda path: path.stem)
def test_contract_fixtures_reach_matcher(path, tmp_path):
    fixture = json.loads(path.read_text(encoding="utf-8"))
    payload, expected = fixture["input"], fixture["expect"]
    if not expected["palette_decision_allowed"]:
        with pytest.raises(ValueError, match="delivery copy is not a palette trigger"):
            decide(payload, image_root=tmp_path)
        return
    if expected["trigger"] == "image":
        colors = build_index()["palettes"]["P07"]["colors"]
        image = Image.new("RGB", (len(colors), 1))
        image.putdata([tuple(bytes.fromhex(color[1:])) for color in colors])
        payload["image"] = "synthetic.png"
        image.save(tmp_path / payload["image"])
    result = decide(payload, image_root=tmp_path)
    assert result["trigger"] == expected["trigger"]
    assert canonical_json(result) == canonical_json(decide(payload, image_root=tmp_path))
    if locked := expected["palette_locked"]:
        assert result["palette"]["id"] == locked
        assert not any(item["id"].startswith("KW-") for item in result["rules"])
    if policy := expected.get("contrast_policy"):
        assert result["status"] == policy["failure_status"]
        assert not result["roles"]
    else:
        assert result["status"] == "ok"
        if expected["trigger"] == "image":
            assert result["palette"]["id"] == "P07"
    assert "COPY_ONLY_TOKEN" not in canonical_json(result)


def run_cli(*args, seed="1"):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / "palette_match.py"), *map(str, args)],
        cwd=ROOT, capture_output=True, timeout=30,
        env=dict(os.environ, PYTHONHASHSEED=seed, PYTHONDONTWRITEBYTECODE="1"),
    )


def test_index_covers_all_library_tags_and_metrics():
    index = build_index()
    assert len(index["palettes"]) == 56
    for palette_id, entry in index["palettes"].items():
        assert len(entry["tags"]) == 6
        for dimension, values in entry["tags"].items():
            for tag in values if isinstance(values, list) else [values]:
                assert palette_id in index["by_tag"][dimension][tag]
    for rows in index["by_metric"].values():
        assert [key for _, key in rows if key == "P01"] == ["P01"]
        assert {key for _, key in rows} == set(index["palettes"])
        assert rows == sorted(rows)
    assert index_bytes() == index_bytes()


def test_keywords_are_signed_and_longest():
    config = load_keyword_rules()
    warm, _ = keyword_evidence(normalize_text("温暖复古"), config)
    cool, _ = keyword_evidence(normalize_text("冷一点"), config)
    not_warm, _ = keyword_evidence(normalize_text("不要暖色"), config)
    assert any(tag == "warm" and value > 0 for (_, tag), value in warm.items())
    assert any(tag == "retro" and value > 0 for (_, tag), value in warm.items())
    assert cool["temperature", "cool"] > 0
    assert any(tag == "warm" and value < 0 for (_, tag), value in not_warm.items())
    assert not any(tag == "warm" and value > 0 for (_, tag), value in not_warm.items())


def test_data_weights_change_ranking_and_ties_are_stable():
    index = {"palettes": {"P02": {}, "P01": {}}, "by_tag": {
        "mood": {"warm": ["P01"]}, "lightness": {"dark": ["P02"]},
    }}
    keywords = {("mood", "warm"): 1, ("lightness", "dark"): 1}
    config = {"scoring": {"weights": {"tag": 1, "lightness": 1}, "score_precision": 4}, "default": {}}
    assert [row["id"] for row in _rank(index, keywords, [], "text", "image-layout", config)] == ["P01", "P02"]
    config["scoring"]["weights"]["lightness"] = 2
    assert [row["id"] for row in _rank(index, keywords, [], "text", "image-layout", config)] == ["P02", "P01"]


def test_text_and_no_match_defaults_do_not_read_copy():
    basic = {"mode": "image-layout", "description": "温暖复古"}
    text = decide(basic)
    with_copy = decide(dict(basic, copy={"body": "冰冷 工业 科技 不要暖色"}))
    assert text["trigger"] == "text"
    assert text["palette"] == with_copy["palette"]
    assert text["candidates"] == with_copy["candidates"]
    assert text["input_hash"] != with_copy["input_hash"]
    default = decide(dict(basic, description="xyzzy"))
    assert default["status"] == "ok"
    assert default["trigger"] == "default"
    assert default["palette"]["id"]
    assert len(default["candidates"]) == 3
    with pytest.raises(ValueError, match="delivery copy is not a palette trigger"):
        decide({"mode": "image-layout", "copy": {"body": "温暖复古"}})


@pytest.mark.parametrize("mode, palette_id", [
    ("image-layout", "P07"), ("image-transform", "P09"), ("ppt-layout", "P03"),
])
def test_modes_have_configured_defaults(mode, palette_id):
    result = decide({"mode": mode, "description": "xyzzy"})
    assert result["trigger"] == "default"
    assert result["palette"]["id"] == palette_id


def test_image_has_priority_and_records_content_not_path(tmp_path):
    entry = build_index()["palettes"]["P07"]
    image = Image.new("RGB", (100, 1))
    for i, color in enumerate(entry["colors"]):
        image.paste(color, (i * 20, 0, (i + 1) * 20, 1))
    first, second = tmp_path / "first.png", tmp_path / "renamed.png"
    image.save(first)
    second.write_bytes(first.read_bytes())
    first_result = run_cli("--image", first, "--json", "-", seed="1")
    second_result = run_cli("--image", second, "--json", "-", seed="91")
    assert first_result.returncode == second_result.returncode == 0, first_result.stderr
    assert first_result.stdout == second_result.stdout
    base = json.loads(first_result.stdout)
    assert base["trigger"] == "image"
    assert base["palette"]["id"] == "P07"
    mixed = decide({"mode": "image-layout", "image": str(first), "description": "暖色浪漫复古"})
    assert mixed["trigger"] == "image"
    assert mixed["palette"]["id"] == base["palette"]["id"]
    assert mixed["candidates"][0]["image_delta_e"] == 0
    explicit = decide({"mode": "image-layout", "image": str(first), "description": "暖色浪漫复古",
                       "explicit": {"palette": "P09"}})
    assert explicit["trigger"] == "explicit"
    assert explicit["palette"]["id"] == "P09"
    assert all(rule["id"] != "PAL-IMAGE-01" for rule in explicit["rules"])


def test_all_roles_are_checked_against_actual_hex_and_source():
    index = build_index()
    counts = {"ok": 0, "no_compliant_solution": 0}
    for palette_id, entry in index["palettes"].items():
        result = decide({"mode": "image-layout", "explicit": {"palette": palette_id}})
        counts[result["status"]] += 1
        assert result["palette"]["id"] == palette_id
        assert result["palette"]["colors"] == entry["colors"]
        if result["status"] != "ok":
            assert not result["roles"]
            continue
        validate_decision(result)
        roles = result["roles"]
        bg = roles["background"]["hex"]
        assert contrast(bg, roles["body_text"]["hex"]) >= 4.5
        assert contrast(bg, roles["accent"]["hex"]) >= 3
        assert contrast(bg, roles["divider"]["hex"]) >= 1.5
        assert roles["accent"]["hex"] in entry["colors"]
        for paint in result["derived"]:
            assert paint["role"] in {"body_text", "divider"}
            color = paint["hex"]
            assert color[1:3] == color[3:5] == color[5:7]
            assert paint["formula"] == roles[paint["role"]]["formula"]
    assert counts == {"ok": 52, "no_compliant_solution": 4}


def test_explicit_custom_colors_derive_only_text_and_line():
    result = decide({"mode": "image-layout", "explicit": {"colors": ["#ffffff", "#222222"]}})
    assert result["status"] == "ok"
    assert result["palette"] == {"id": None, "source": "explicit_colors", "colors": ["#FFFFFF", "#222222"]}
    assert {item["role"] for item in result["derived"]} == {"body_text", "divider"}


def test_automatic_selection_explains_rejected_best_color_match(tmp_path):
    colors = build_index()["palettes"]["P01"]["colors"]
    image = Image.new("RGB", (len(colors), 1))
    for index, color in enumerate(colors):
        image.putpixel((index, 0), tuple(bytes.fromhex(color[1:])))
    path = tmp_path / "unusable-color-pair.png"
    image.save(path)
    decision = decide({"mode": "image-layout", "image": str(path)})
    assert decision["status"] == "ok"
    assert decision["candidates"][0]["id"] == "P01"
    assert decision["palette"]["id"] != "P01"
    assert any("P01" in rule.get("rejected_ids", []) for rule in decision["rules"])


def test_valid_image_without_visible_pixels_uses_lower_priority(tmp_path):
    image = tmp_path / "transparent.png"
    Image.new("RGBA", (1, 1)).save(image)
    payload = {"mode": "image-layout", "image": str(image)}
    assert decide(payload)["trigger"] == "default"
    assert decide(dict(payload, description="温暖复古"))["trigger"] == "text"
    image.write_bytes(b"not an image")
    with pytest.raises(OSError):
        decide(payload)


def test_cli_failure_does_not_write_or_replace_output(tmp_path):
    target = tmp_path / "decision.json"
    failed = run_cli("--palette", "P01", "--json", target)
    assert failed.returncode == 1
    assert b"P01" in failed.stderr
    assert not target.exists()
    succeeded = run_cli("--palette", "P07", "--json", target)
    assert succeeded.returncode == 0, succeeded.stderr
    original = target.read_bytes()
    assert canonical_json(json.loads(original)).encode("utf-8") + b"\n" == original
    assert run_cli("--palette", "P01", "--json", target).returncode == 1
    assert target.read_bytes() == original
    assert list(tmp_path.iterdir()) == [target]
    empty = run_cli()
    assert empty.returncode == 1 and b"Provide --image" in empty.stderr
    assert run_cli("--mode", "poster").returncode == 1
    payload = tmp_path / "request.json"
    request = b'{"mode":"image-layout","explicit":{"palette":"P07"}}'
    payload.write_bytes(request)
    assert run_cli("--input", payload, "--json", payload).returncode == 1
    assert payload.read_bytes() == request


def test_same_input_yields_same_recolored_svg():
    source = (b'<svg xmlns="http://www.w3.org/2000/svg"><rect id="bg" fill="#AABBAA"/>'
              b'<text id="body" fill="#002200">Untouched copy</text></svg>')
    bindings = {"bg": {"fill": "background"}, "body": {"fill": "body_text"}}
    a = run_cli("--text", "温暖复古", "--json", "-", seed="42")
    b = run_cli("--text", "温暖复古", "--json", "-", seed="84")
    assert a.returncode == b.returncode == 0, (a.stderr, b.stderr)
    assert a.stdout == b.stdout
    assert recolor_svg(source, json.loads(a.stdout)["roles"], bindings) == recolor_svg(
        source, json.loads(b.stdout)["roles"], bindings)
