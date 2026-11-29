"""Build the automatic match index from the palette definitions, not previews."""
import json
from collections import defaultdict
from pathlib import Path

from palette_colors import half_up, normalize_hex, palette_metrics


ROOT = Path(__file__).resolve().parents[1]
PALETTES = ROOT / "templates" / "color_palettes"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")


def build_index(library=PALETTES, *, decimals=4):
    palettes = {}
    by_tag = defaultdict(lambda: defaultdict(list))
    by_metric = defaultdict(list)
    for path in sorted(library.glob("*/palette.json")):
        entry = read_json(path)
        palette_id = entry["id"]
        if palette_id != path.parent.name or palette_id in palettes:
            raise ValueError(f"Invalid or duplicate palette ID: {palette_id}")
        colors = [normalize_hex(swatch["hex"]) for swatch in entry["colors"]]
        if len(colors) != 5:
            raise ValueError(f"Expected five swatches in {palette_id}")
        tags = entry["tags"]
        metrics = palette_metrics(colors)
        palettes[palette_id] = {"id": palette_id, "colors": colors, "tags": tags, "metrics": metrics}
        for dimension, values in sorted(tags.items()):
            for value in sorted(set(values if isinstance(values, list) else [values])):
                by_tag[dimension][value].append(palette_id)
        for metric, value in metrics.items():
            if isinstance(value, (int, float)):
                by_metric[metric].append((half_up(value, decimals), palette_id))
    return {"palettes": palettes, "by_tag": by_tag,
            "by_metric": {metric: sorted(rows) for metric, rows in by_metric.items()}}


def index_bytes(library=PALETTES, *, decimals=4):
    def rounded(value):
        if isinstance(value, dict):
            return {name: rounded(part) for name, part in value.items()}
        if isinstance(value, (tuple, list)):
            return [rounded(part) for part in value]
        return half_up(value, decimals)

    index = build_index(library, decimals=decimals)
    for entry in index["palettes"].values():
        entry["metrics"] = rounded(entry["metrics"])
    return json_bytes(index)


if __name__ == "__main__":
    import sys

    sys.stdout.buffer.write(index_bytes())
