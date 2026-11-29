"""Search role assignments without altering an authored palette."""
from functools import lru_cache
from itertools import permutations, product
from math import dist

from palette_colors import contrast, half_up, lab, lch


@lru_cache(maxsize=256)
def _gray_fallback(background, minimum, steps):
    candidates = []
    for step in range(steps + 1):
        channel = (2 * 255 * step + steps) // (2 * steps)
        gray = "#" + f"{channel:02X}" * 3
        ratio = contrast(gray, background)
        if ratio >= minimum:
            candidates.append((ratio, step, gray))
    if candidates:
        _, step, gray = min(candidates)
        return gray, step
    return None


def assign_roles(colors, rules, *, contrast_precision, dominant=None):
    """Return (roles, derived) or None when the original accents cannot pass."""
    thresholds = rules["contrast"]
    allowed = set(rules["derivation"]["allowed_roles"]) - set(rules["derivation"]["forbidden_roles"])
    # Hard constraints apply before presentation rounding or aesthetic costs.
    accent_minimum = max(3.0, thresholds["accent_as_fill"], thresholds["large_text"])
    minimums = {"body_text": max(4.5, thresholds["body_text"]), "divider": thresholds["divider"],
                "accent": accent_minimum, "support": accent_minimum}
    steps = rules["derivation"]["gray_fallback"]["steps"]
    ordered = rules["roles"]["order"]
    cost_order = rules["assignment"]["cost_order"]
    best = None
    count = len(colors)
    for bg, accent in permutations(range(count), 2):
        background = colors[bg]
        ratios = [contrast(color, background) for color in colors]
        if ratios[accent] < minimums["accent"]:
            continue
        remaining = [i for i in range(count) if i not in (bg, accent)]
        lightness_cost = dist(lab(background), lab(dominant)) if dominant else -lab(background)[0]
        chroma_cost = -lch(colors[accent])[1]
        options = {}
        fallback = {}
        for role in ("body_text", "divider", "support"):
            options[role] = [i for i in remaining if ratios[i] >= minimums[role]]
            if role == "support":
                options[role].append(None)
            elif role in allowed and (gray := _gray_fallback(background, minimums[role], steps)):
                fallback[role] = gray
                options[role].append(None)
        for body, divider, support in product(*(options[r] for r in ("body_text", "divider", "support"))):
            used = [i for i in (body, divider, support) if i is not None]
            if len(set(used)) != len(used):
                continue
            positions = dict(background=bg, accent=accent, body_text=body, divider=divider, support=support)
            costs = {"derived_count": (body is None) + (divider is None), "unused_count": count - 2 - len(used),
                     "lightness_mismatch": lightness_cost, "chroma_mismatch": chroma_cost,
                     "body_contrast": -(ratios[body] if body is not None
                                        else contrast(fallback["body_text"][0], background))}
            cost = (tuple(costs[name] for name in cost_order),
                    tuple(count if positions[role] is None else positions[role] for role in ordered))
            if best is None or cost < best[0]:
                best = cost, positions, fallback
    if best is None:
        return None

    _, positions, fallback = best
    background = colors[positions["background"]]
    roles, derived = {}, []
    for role in ordered:
        index = positions[role]
        if index is None:
            if role == "support":
                continue
            color, step = fallback[role]
            formula = f"mix_srgb(#000000,#FFFFFF,{step}/{steps})"
            derived.append({"role": role, "base": "#000000", "toward": "#FFFFFF",
                            "t": step / steps, "formula": formula, "hex": color})
            record = {"hex": color, "source": "derived", "formula": formula}
        else:
            color = colors[index]
            record = {"hex": color, "source": "palette", "position": index + 1}
        if role != "background":
            ratio = contrast(color, background)
            record.update(contrast_to_background=half_up(ratio, contrast_precision),
                          minimum_contrast=minimums[role])
            if role in ("accent", "support"):
                record["usable_as_normal_text"] = ratio >= max(4.5, thresholds["accent_as_text"])
        roles[role] = record
    if set(rules["roles"]["required_for_ok"]) - roles.keys():
        return None
    return roles, derived
