"""Apply color roles to explicitly bound literal SVG paint attributes."""
import re
from xml.parsers import expat

from palette_colors import normalize_hex


SVG_NS = "http://www.w3.org/2000/svg "
PAINT = {"fill", "stroke", "stop-color", "color", "flood-color", "lighting-color"}
TAG = re.compile(rb"<[^\s/>]+")
ATTRIBUTE = re.compile(rb"""\s+([^\s=/>]+)\s*=\s*(['"])(.*?)\2""", re.DOTALL)


def recolor_svg(source, roles, bindings):
    """Return UTF-8 SVG bytes with only the requested attribute values changed.

    bindings: {"element-id": {"fill": "body_text", "stroke": "divider"}}.
    Only existing, literal #RGB / #RRGGBB paints can be replaced.
    """
    source.decode("utf-8")
    parser = expat.ParserCreate(encoding="UTF-8", namespace_separator=" ")
    edits = []
    seen = set()
    root_seen = False

    def disallow_doctype(*_):
        raise ValueError("DOCTYPE is not supported in a recolorable SVG.")

    def visit(tag, attributes):
        nonlocal root_seen
        if not root_seen:
            root_seen = True
            if tag != SVG_NS + "svg":
                raise ValueError("Expected an SVG root element.")
        element_id = attributes.get("id")
        if element_id not in bindings:
            return
        if element_id in seen or not tag.startswith(SVG_NS):
            raise ValueError(f"Expected a unique SVG element for {element_id!r}.")
        seen.add(element_id)
        requested = bindings[element_id]
        if set(requested) - PAINT or set(requested) - attributes.keys():
            raise ValueError(f"Bound attributes must be existing SVG color attributes: {element_id!r}.")
        offset = TAG.match(source, parser.CurrentByteIndex).end()
        while attribute := ATTRIBUTE.match(source, offset):
            name, raw_value = attribute.group(1, 3)
            name = name.decode("utf-8")
            if name in requested:
                if not re.fullmatch(rb"#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})", raw_value):
                    raise ValueError(f"Expected literal hex for {element_id!r}.{name}.")
                replacement = normalize_hex(roles[requested[name]]["hex"]).encode("ascii")
                edits.append((*attribute.span(3), replacement))
            offset = attribute.end()

    parser.StartDoctypeDeclHandler = disallow_doctype
    parser.StartElementHandler = visit
    try:
        parser.Parse(source, True)
    except expat.ExpatError as exc:
        raise ValueError(f"Invalid SVG: {exc}") from exc
    if missing := bindings.keys() - seen:
        raise ValueError(f"Missing SVG element IDs: {', '.join(sorted(missing))}.")
    parts = []
    offset = 0
    for start, end, replacement in edits:
        parts.extend((source[offset:start], replacement))
        offset = end
    return b"".join([*parts, source[offset:]])
