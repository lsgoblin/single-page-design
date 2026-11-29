from io import BytesIO
from pathlib import Path
import sys
from xml.etree import ElementTree as ET

import pytest
from PIL import Image, ImageCms

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from palette_colors import contrast, image_distance, image_swatches, lab, lch, luminance, palette_metrics
from palette_svg import recolor_svg


def test_wcag_and_d65_reference_values():
    assert contrast("#000000", "#FFFFFF") == 21
    assert contrast("#767676", "#FFFFFF") > 4.5 > contrast("#777777", "#FFFFFF")
    assert luminance("#FF0000") == pytest.approx(0.2126)
    assert lab("#FFFFFF") == pytest.approx((100, 0, 0))
    assert lab("#FF0000") == pytest.approx((53.2408, 80.0925, 67.2032), abs=0.0001)
    assert lch("#FF0000") == pytest.approx((53.2408, 104.5518, 39.9990), abs=0.0001)
    metrics = palette_metrics(["#000000", "#FFFFFF"])
    assert metrics["l_percentiles"] == [25, 50, 75]
    assert metrics["max_contrast"] == 21


def png(image, **kwargs):
    stream = BytesIO()
    image.save(stream, format="PNG", **kwargs)
    return stream.getvalue()


def test_quantization_frequency_and_nearest_palette():
    image = Image.new("RGBA", (4, 1))
    image.putdata([(18, 35, 54, 255), (20, 37, 56, 255), (200, 10, 26, 255), (88, 99, 144, 0)])
    content = png(image)
    swatches = image_swatches(content, max_side=64, count=5)
    assert swatches == [("#132437", 2 / 3), ("#C80A1A", 1 / 3)]
    assert swatches == image_swatches(content, max_side=64, count=5)
    assert image_distance(swatches, ["#132437", "#C80A1A"]) == 0
    assert image_distance(swatches, ["#FFFFFF", "#DDDDDD"]) > 0
    with pytest.raises(ValueError, match="no visible pixels"):
        image_swatches(png(Image.new("RGBA", (2, 1))), max_side=64, count=5)


def test_exif_and_icc_preprocessing():
    image = Image.new("RGB", (5, 3), "red")
    image.paste("blue", (2, 0, 5, 2))
    exif = image.getexif()
    exif[274] = 6
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    actual = image_swatches(png(image, exif=exif, icc_profile=icc), max_side=3, count=5)
    upright = image.transpose(Image.Transpose.ROTATE_270)
    assert actual == image_swatches(png(upright, exif=b""), max_side=3, count=5)


FIXED_SVG = """<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink">
  <!-- fill="#EEEEEE" -->
  <defs><linearGradient id="gradient"><stop id="stop" stop-color="#FFF"/></linearGradient></defs>
  <rect id="surface" fill='#EEEEEE' width="100" height="100"/>
  <path id="line" stroke="#AAAAAA" fill="none" d="M0 0 L1 1"/>
  <image xlink:href="images/photo.png" x="10" y="10"/>
  <text id="title" fill="#333333">标题 &amp; subtitle<tspan> #333333</tspan></text>
</svg>
""".replace("\n", "\r\n").encode("utf-8")


def test_svg_only_bound_paint_values_change():
    bindings = {"surface": {"fill": "background"}, "title": {"fill": "body_text"},
                "line": {"stroke": "divider"}, "stop": {"stop-color": "accent"}}
    roles = {"background": {"hex": "#FAF7EE"}, "body_text": {"hex": "#111111"},
             "divider": {"hex": "#777777"}, "accent": {"hex": "#117799"}}
    result = recolor_svg(FIXED_SVG, roles, bindings)
    assert result == recolor_svg(FIXED_SVG, roles, bindings)
    assert result == (FIXED_SVG.replace(b"fill='#EEEEEE'", b"fill='#FAF7EE'")
                      .replace(b'fill="#333333"', b'fill="#111111"')
                      .replace(b'stroke="#AAAAAA"', b'stroke="#777777"')
                      .replace(b'stop-color="#FFF"', b'stop-color="#117799"'))
    before, after = map(ET.fromstring, (FIXED_SVG, result))
    for old, new in zip(before.iter(), after.iter(), strict=True):
        for attribute in bindings.get(old.get("id"), {}):
            old.set(attribute, new.get(attribute))
    assert ET.tostring(before) == ET.tostring(after)


@pytest.mark.parametrize("bindings, error", [
    ({"line": {"d": "ink"}}, "existing SVG color"),
    ({"line": {"fill": "ink"}}, "literal hex"),
    ({"unknown": {"fill": "ink"}}, "Missing SVG element"),
])
def test_svg_rejects_non_paint_missing_and_indirect_bindings(bindings, error):
    with pytest.raises(ValueError, match=error):
        recolor_svg(FIXED_SVG, {"ink": {"hex": "#111111"}}, bindings)
