"""Write editable SVG and PNG from the same positioned image and text layers."""

from base64 import b64encode
from functools import lru_cache
from io import BytesIO
from math import ceil, floor
from xml.etree import ElementTree as ET

from PIL import Image, ImageColor, ImageDraw

from palette_colors import contrast


def _box_attrs(box):
    return dict(zip(("x", "y", "width", "height"), map(str, box)))


def _png(image):
    stream = BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


def _clip(image, placement, frame):
    x, y, w, h = placement
    a, b, c, d = frame
    left, top = max(x, a), max(y, b)
    right, bottom = min(x + w, a + c), min(y + h, b + d)
    # Resize the visible source window only. A safe cover crop can have very large virtual dimensions.
    source = ((left - x) * image.width / w, (top - y) * image.height / h,
              (right - x) * image.width / w, (bottom - y) * image.height / h)
    resized = image.resize((right - left, bottom - top), Image.Resampling.LANCZOS, box=source)
    return resized, (left, top)


@lru_cache(maxsize=65536)
def _contrast(foreground, rgb):
    return contrast(foreground, "#" + bytes(rgb).hex())


class Scene:
    def __init__(self, width, height, title):
        self.svg = ET.Element("svg", {
            "xmlns": "http://www.w3.org/2000/svg", "xmlns:xlink": "http://www.w3.org/1999/xlink",
            "width": str(width), "height": str(height), "viewBox": f"0 0 {width} {height}",
            "role": "img", "aria-labelledby": "layout-title",
        })
        ET.SubElement(self.svg, "title", id="layout-title").text = title
        self.raster = Image.new("RGBA", (width, height))

    def rect(self, name, box, paint, opacity=1):
        attrs = {"id": name, **_box_attrs(box), "fill": paint}
        if opacity != 1:
            attrs["fill-opacity"] = str(opacity)
        ET.SubElement(self.svg, "rect", attrs)
        layer = Image.new("RGBA", tuple(box[2:]), (*ImageColor.getrgb(paint), round(opacity * 255)))
        self.raster.alpha_composite(layer, tuple(box[:2]))

    def photos(self, layers, frame):
        clip = ET.SubElement(ET.SubElement(self.svg, "defs"), "clipPath", id="photo-window")
        ET.SubElement(clip, "rect", _box_attrs(frame))
        group = ET.SubElement(self.svg, "g", id="photo-frame")
        group.set("clip-path", "url(#photo-window)")
        for name, image, box in layers:
            uri = "data:image/png;base64," + b64encode(_png(image)).decode("ascii")
            ET.SubElement(group, "image", {"id": name, **_box_attrs(box),
                                          "preserveAspectRatio": "none", "xlink:href": uri})
            cropped, at = _clip(image, box, frame)
            self.raster.alpha_composite(cropped, at)

    def validate_text_contrast(self, fields, paint, threshold):
        ratios = []
        for name, runs in fields:
            for run in runs:
                x, y, w, h = run.bounds
                if not w or not h:
                    continue
                local = self.raster.crop((floor(x), floor(y), ceil(x + w), ceil(y + h))).convert("RGB")
                ratio = min(_contrast(paint, rgb) for rgb in set(local.getdata()))
                if ratio < threshold:
                    raise ValueError(f"{name}: local text contrast {ratio:.3f}:1 is below {threshold:g}:1.")
                ratios.append(ratio)
        return round(min(ratios), 4) if ratios else None

    def text(self, field, runs, paint):
        if not runs:
            return
        text = ET.SubElement(self.svg, "text", {"id": field, "fill": paint, "xml:space": "preserve"})
        draw = ImageDraw.Draw(self.raster)
        for run in runs:
            family = '"' + run.family.replace("\\", "\\\\").replace('"', '\\"') + '"'
            attrs = {"x": f"{run.x:g}", "y": f"{run.y:g}", "font-family": family,
                     "font-size": str(run.font.size), "font-weight": str(run.weight)}
            if run.italic:
                attrs["font-style"] = "italic"
            if run.advance:
                attrs.update(textLength=f"{run.advance:g}", lengthAdjust="spacingAndGlyphs")
            ET.SubElement(text, "tspan", attrs).text = run.text
            draw.text((run.x, run.y), run.text, fill=paint, font=run.font, anchor="ls")

    def outputs(self):
        return {
            "layout.svg": ET.tostring(self.svg, encoding="utf-8", xml_declaration=True) + b"\n",
            "layout.png": _png(self.raster.convert("RGB")),
        }
