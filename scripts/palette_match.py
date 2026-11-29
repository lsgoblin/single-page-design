#!/usr/bin/env python3
"""Select one reproducible palette for an authored single-page design."""
import argparse
from collections import defaultdict
import hashlib
import re
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from PIL import Image, ImageCms

from palette_colors import NoVisiblePixels, half_up, image_distance, image_swatches, normalize_hex
from palette_contract import (
    canonical_json, load_keyword_rules, load_match_rules, load_role_rules,
    normalize_text, palette_path, resolve_input, sha256_json, validate_decision,
)
from palette_index import build_index, read_json
from palette_roles import assign_roles


def keyword_evidence(description, config):
    """Longest spans win; equivalent spans may express multiple dimensions."""
    hits = []
    for index, rule in enumerate(config["rules"]):
        for raw_term in rule["terms"]:
            term = normalize_text(raw_term)
            pattern = re.escape(term)
            if config["matching"]["latin_word_boundary"] and term.isascii():
                pattern = r"(?<![a-z0-9])" + pattern + r"(?![a-z0-9])"
            for match in re.finditer(pattern, description):
                hits.append((match.start(), match.end(), index, term))
    occupied = set()
    seen = set()
    scores, evidence = defaultdict(list), []
    negation = config.get("negation", {})
    for start, end, index, term in sorted(hits, key=lambda hit: (hit[0] - hit[1], hit[0], hit[2])):
        span = start, end
        if any(span != old and start < old[1] and old[0] < end for old in occupied):
            continue
        occupied.add(span)
        rule = config["rules"][index]
        target = rule["dimension"], rule["tag"]
        prefix = description[max(0, start - negation.get("window", 0)):start]
        weight = rule["weight"]
        if weight > 0 and any(prefix.rstrip().endswith(marker) for marker in negation.get("markers", [])):
            weight = -weight
        if (index, weight) in seen:
            continue
        seen.add((index, weight))
        scores[target].append(weight)
        evidence.append({
            "id": rule["id"], "result": "description keyword matched",
            "term": term, "dimension": target[0], "tag": target[1], "weight": weight,
        })
    low, high = config["matching"]["score_range"]
    weights = {}
    for key, values in sorted(scores.items()):
        negative = [value for value in values if value < 0]
        weights[key] = min(high, max(low, sum(negative or values)))
    order = {rule["id"]: index for index, rule in enumerate(config["rules"])}
    return weights, sorted(evidence, key=lambda item: order[item["id"]])


def _text_score(palette_id, index, weights, config):
    groups = defaultdict(lambda: [0.0, 0.0])
    matched = set()
    for (dimension, tag), weight in weights.items():
        group = dimension if dimension in config else "tag"
        found = palette_id in index["by_tag"].get(dimension, {}).get(tag, ())
        if found:
            matched.add(tag)
        if (weight > 0 and found) or (weight < 0 and not found):
            groups[group][0] += abs(weight)
        groups[group][1] += abs(weight)
    active_weight = sum(config[group] for group, (_, total) in groups.items() if total)
    score = (sum(config[group] * achieved / total for group, (achieved, total) in groups.items() if total)
             / active_weight if active_weight else 0)
    return score, sorted(matched)


def _rank(index, weights, swatches, trigger, mode, config):
    scoring = config["scoring"]
    preferred = config["default"]["palettes_by_mode"][mode] if trigger == "default" else None
    results = []
    for palette_id, entry in index["palettes"].items():
        tag_score, matched = _text_score(palette_id, index, weights, scoring["weights"])
        tag_score = half_up(tag_score, scoring["score_precision"])
        record = {"id": palette_id, "score": tag_score, "matched_tags": matched}
        if trigger == "image":
            distance = half_up(image_distance(swatches, entry["colors"]), config["image_extraction"]["distance_precision"])
            record.update(score=half_up(1 / (1 + distance), scoring["score_precision"]),
                          image_delta_e=distance, supplement_score=tag_score)
        elif trigger == "default":
            record["score"] = float(palette_id == preferred)
        results.append(record)
    if trigger == "image":
        return sorted(results, key=lambda row: (row["image_delta_e"], -row["supplement_score"], row["id"]))
    return sorted(results, key=lambda row: (-row["score"], row["id"]))


def _rule(rules, rule_id, result, **evidence):
    rules.append(dict(id=rule_id, result=result, **evidence))


def decide(payload, *, image_root=Path.cwd()):
    """Return a schema-valid record; malformed or unreadable input raises ValueError/OSError."""
    resolved = resolve_input(payload)
    if not resolved["palette_decision_allowed"]:
        raise ValueError("Provide --image, --text, --palette or --color; delivery copy is not a palette trigger.")
    config, roles_config = load_match_rules(), load_role_rules()
    trigger = resolved["trigger"]
    mode = resolved["mode"]
    explicit = resolved["explicit"]
    palette_id = explicit["palette"]
    explicit_colors = [normalize_hex(color) for color in explicit["colors"]]
    if len(set(explicit_colors)) != len(explicit_colors):
        raise ValueError("Explicit HEX colors must be distinct after normalization.")
    image_bytes = (image_root / resolved["image"]).read_bytes() if trigger == "image" else None
    semantic_input = {
        "mode": mode, "description": normalize_text(resolved["description"]),
        "copy": payload.get("copy") or {},
        "explicit": dict(explicit, colors=explicit_colors),
        "image_sha256": hashlib.sha256(image_bytes).hexdigest() if image_bytes is not None else None,
    }
    extraction = config["image_extraction"]
    swatches = []
    rules = []
    warnings = list(resolved["warnings"])
    _rule(rules, "PAL-PRIORITY-01", f"{trigger} input takes precedence", order=config["priority"])
    _rule(rules, "PAL-COPY-01", "delivery copy excluded from keyword matching",
          copy_present=resolved["copy_present"])

    if image_bytes is not None:
        try:
            swatches = image_swatches(image_bytes, max_side=extraction["max_side"],
                                      count=extraction["palette_size"], bits=extraction["quantization_bits"])
            _rule(rules, "PAL-IMAGE-01", "sRGB swatches ranked by alpha-weighted share",
                  swatches=[dict(hex=color, share=half_up(share, extraction["distance_precision"]))
                            for color, share in swatches],
                  distance=extraction["distance"])
        except NoVisiblePixels as exc:
            warnings.append(str(exc))
            _rule(rules, "PAL-IMAGE-02", "image has no visible color evidence; try description or mode default")
            trigger = "text"

    weights = {}
    if resolved["keyword_text"]:
        weights, hits = keyword_evidence(resolved["keyword_text"], load_keyword_rules())
        rules.extend(hits)
    failure = roles_config["failure"]
    precision = config["determinism"]["contrast_precision"]
    dominant = swatches[0][0] if swatches else None
    palette = None
    roles, derived, candidates = {}, [], []
    if trigger == "explicit":
        colors = ([normalize_hex(swatch["hex"]) for swatch in read_json(palette_path(palette_id))["colors"]]
                  if palette_id else explicit_colors)
        palette = {"id": palette_id, "colors": colors, "source": "palette" if palette_id else "explicit_colors"}
        if palette_id:
            candidates = [{"id": palette_id, "score": 1.0, "matched_tags": []}]
        _rule(rules, "PAL-EXPLICIT-01", "explicit palette is locked even if role assignment fails",
              palette_id=palette_id, ignored_image=bool(resolved["image"]))
        if assigned := assign_roles(colors, roles_config, contrast_precision=precision):
            roles, derived = assigned
    else:
        index = build_index()
        if trigger == "text" and not any(index["by_tag"].get(dim, {}).get(tag) for dim, tag in weights):
            trigger = "default"
            _rule(rules, "PAL-DEFAULT-01", "no searchable description tags matched; use mode default", mode=mode)
        candidates = _rank(index, weights, swatches, trigger, mode, config)
        rejected = []
        for rank, candidate in enumerate(candidates, 1):
            choice = candidate["id"]
            colors = index["palettes"][choice]["colors"]
            if assigned := assign_roles(colors, roles_config, contrast_precision=precision, dominant=dominant):
                roles, derived = assigned
                palette = {"id": choice, "colors": colors, "source": "palette"}
                _rule(rules, "PAL-RANK-01", "highest-ranked compliant candidate selected", rank=rank,
                      selected=candidate)
                break
            rejected.append(choice)
        if rejected:
            _rule(rules, "PAL-CONTRAST-02", "higher-ranked palettes were infeasible",
                  rejected_ids=rejected)
        candidates = candidates[:config["scoring"]["max_candidates"]]
    if roles:
        _rule(rules, "PAL-ROLES-01", "required contrast checked at full precision",
              method=roles_config["assignment"]["method"], cost_order=roles_config["assignment"]["cost_order"])
        if derived:
            _rule(rules, "PAL-NEUTRAL-01", "derived neutral paint for unmet distinct palette roles",
                  roles=[item["role"] for item in derived])
    else:
        _rule(rules, "PAL-CONTRAST-01", failure["message"])

    palette_label = (palette["id"] or "显式 HEX") if palette else "无"
    why = {"explicit": "按指定用色", "image": "按图片主色",
           "text": "按描述关键词", "default": "无可检索标签，按模式默认"}[trigger]
    if roles:
        body_ratio = roles["body_text"]["contrast_to_background"]
        accent_ratio = roles["accent"]["contrast_to_background"]
        palette_summary = f"{palette_label}（{why}）；正文 {body_ratio:g}:1，强调 {accent_ratio:g}:1。"
    else:
        palette_summary = f"{palette_label} 无合规角色组合。"
    layout = bool(explicit["layout"] and explicit["layout"] != "auto")
    decision = {
        "schema_version": 1, "mode": mode, "status": "ok" if roles else failure["status"],
        "input_hash": sha256_json(semantic_input), "trigger": trigger,
        "palette": palette, "roles": roles, "derived": derived, "candidates": candidates,
        "rules": rules, "warnings": warnings,
        "determinism": {"algorithm": extraction["algorithm"], "rounding": config["determinism"]["rounding"],
                        "canonicalization": "sorted-keys-utf8"},
        "summary": [
            "版式：沿用指定版式。" if layout else "版式：沿用当前版式，本次不自动排版。",
            f"配色：{palette_summary}",
            "字体：沿用指定字体。" if explicit["font"] else "字体：沿用当前字体约定，本次不自动选字体。",
        ],
    }
    if not roles:
        decision["error"] = {"code": failure["status"], "message": failure["message"]}
    validate_decision(decision)
    return decision


def _write_decision(path, decision):
    content = canonical_json(decision).encode("utf-8") + b"\n"
    if path == "-":
        sys.stdout.buffer.write(content)
        return
    target = Path(path)
    temporary = None
    try:
        with NamedTemporaryFile(dir=target.parent, prefix=".palette-", delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        temporary.replace(target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


class PaletteArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(1, f"Error: {message}\n")


def main(argv=None):
    parser = PaletteArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Use a shared input-contract JSON file instead of input flags.")
    parser.add_argument("--mode", choices=("image-layout", "image-transform", "ppt-layout"))
    parser.add_argument("--image", help="Reference image to sample.")
    parser.add_argument("--text", help="Design description, not delivery copy.")
    parser.add_argument("--palette", help="Lock one library palette, e.g. P07.")
    parser.add_argument("--color", action="append", help="Lock a custom #RRGGBB swatch (repeat for 2–5 colors).")
    parser.add_argument("--json", metavar="PATH", help="Write canonical decision JSON; use - for stdout.")
    args = parser.parse_args(argv)
    try:
        if args.input:
            if any(value is not None for value in (args.mode, args.image, args.text, args.palette, args.color)):
                raise ValueError("--input cannot be combined with input flags.")
            payload, image_root = read_json(args.input), args.input.parent
        else:
            payload, image_root = {
                "mode": args.mode or "image-layout", "image": args.image, "description": args.text,
                "explicit": {"palette": args.palette.upper() if args.palette else None, "colors": args.color or []},
            }, Path.cwd()
        decision = decide(payload, image_root=image_root)
        if decision["status"] != "ok":
            palette = decision["palette"]
            subject = f" ({palette['id'] or 'explicit HEX colors'})" if palette else ""
            raise ValueError(decision["error"]["message"] + subject)
        if args.json is not None:
            if args.json != "-":
                sources = [args.input] if args.input else []
                if payload.get("image"):
                    sources.append(image_root / payload["image"])
                if Path(args.json).resolve() in {path.resolve() for path in sources}:
                    raise ValueError("Decision output cannot overwrite an input file.")
            _write_decision(args.json, decision)
        if args.json != "-":
            print("\n".join(decision["summary"]))
        return 0
    except (OSError, ValueError, ImageCms.PyCMSError, Image.DecompressionBombError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    raise SystemExit(main())
