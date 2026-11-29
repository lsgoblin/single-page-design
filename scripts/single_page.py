#!/usr/bin/env python3
"""List reusable resources, initialize one layout, or export one authored slide."""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote, urlsplit
from xml.etree import ElementTree as ET
from zipfile import BadZipFile

from attribution_guard import require_skill_integrity

SKILL = Path(__file__).resolve().parent.parent
LIBRARY = SKILL / 'templates' / 'page_layouts'
MARKER = re.compile(r'\{\{[A-Z][A-Z0-9_]*\}\}')
XLINK_HREF = '{http://www.w3.org/1999/xlink}href'


def catalog():
    return json.loads((LIBRARY / 'page_layouts_index.json').read_text(encoding='utf-8'))


def image_styles():
    index = json.loads((SKILL / 'templates/image_styles/image_styles_index.json').read_text(encoding='utf-8'))
    styles = []
    for key, entry in index.items():
        recipe = json.loads((SKILL / entry['template']).read_text(encoding='utf-8'))
        sample = json.loads((SKILL / entry['reference']).read_text(encoding='utf-8'))
        if recipe['id'] != key or sample['template_id'] != key:
            raise ValueError(f'Template and sample ids do not match: {key}')
        preview = (Path(entry['reference']).parent / sample['preview']).as_posix()
        styles.append(dict(recipe, preview=preview, preview_note=sample.get('note', ''),
                           preview_kind=sample.get('preview_kind', ''),
                           source=sample.get('source', {})))
    return styles


def outside_skill(path):
    resolved = path.expanduser().resolve()
    if resolved == SKILL or SKILL in resolved.parents:
        raise ValueError('Workspaces and exports must be outside the skill package.')
    return resolved


def _local_picture(href, source, workspace):
    parsed = urlsplit(href)
    if not href or parsed.scheme or parsed.netloc or parsed.query or parsed.fragment:
        raise ValueError(f'Use a local relative image reference: {href!r}')
    image = (source.parent / unquote(parsed.path)).resolve()
    if workspace not in image.parents or not image.is_file():
        raise ValueError(f'Image must exist inside the workspace: {href!r}')
    return image


def inline_preview_pictures(root, source, workspace):
    """Preserve CairoSVG's safe fetch policy and still render validated local images."""
    embedded = {}
    for element in root.iter():
        if element.tag.rsplit('}', 1)[-1] != 'image':
            continue
        href = element.get('href') or element.get(XLINK_HREF, '')
        if not href.startswith('data:'):
            path = _local_picture(href, source, workspace)
            if path not in embedded:
                mime = mimetypes.guess_type(path.name)[0] or 'application/octet-stream'
                encoded = base64.b64encode(path.read_bytes()).decode('ascii')
                embedded[path] = f'data:{mime};base64,{encoded}'
            href = embedded[path]
        element.set('href', href)
        element.attrib.pop(XLINK_HREF, None)


def slide_source(workspace):
    sources = sorted((workspace / 'templates').glob('*.svg'))
    if len(sources) != 1:
        raise ValueError(f'Expected exactly one slide SVG; found {len(sources)}.')
    source = sources[0]
    root = ET.parse(source).getroot()
    unresolved = sorted(set(MARKER.findall(''.join(root.itertext()))))
    if unresolved:
        raise ValueError('Replace all text fields before export: ' + ', '.join(unresolved))
    for element in root.iter():
        if element.tag.rsplit('}', 1)[-1] != 'image':
            continue
        href = element.get('href') or element.get(XLINK_HREF, '')
        if not href.startswith('data:'):
            _local_picture(href, source, workspace)
    return source


def export_spec(source):
    spec = source.with_name('design_spec.md')
    opening, _, rest = spec.read_text(encoding='utf-8').partition('\n')
    frontmatter, closing, _ = rest.partition('\n---\n')
    if opening != '---' or not closing:
        raise ValueError('design_spec.md must start with frontmatter.')

    def field(name):
        match = re.search(rf'(?m)^{name}:[ \t]*(\S[^\n]*)$', frontmatter)
        if not match:
            raise ValueError(f'design_spec.md must declare {name}.')
        return match[1].strip().strip('"\'')

    if (
        field('kind') != 'layout'
        or field('layout_scope') != 'page'
        or field('page_count') != '1'
        or field('native_structure_mode') != 'structured'
        or field('replication_mode') not in {'standard', 'fidelity'}
        or source.stem.startswith('layout_')
    ):
        raise ValueError('Expected a structured one-page layout, not a source-PPTX mirror.')
    return field('layout_id'), field('canvas_viewbox')


def require_picture_bounds(root, viewbox):
    from svg_to_pptx.canvas_contract import parse_project_svg_root, parse_project_viewbox
    from svg_to_pptx.drawingml.context import IDENTITY_MATRIX
    from svg_to_pptx.drawingml.paths import project_path_like_bounds
    from svg_to_pptx.drawingml.utils import (
        matrix_multiply, parse_project_geometry_length, parse_transform_matrix,
        project_definition_index, resolve_url_id, transform_point,
    )

    canvas = parse_project_svg_root(root)
    if canvas != parse_project_viewbox(viewbox, context='design_spec.md canvas_viewbox'):
        raise ValueError('SVG canvas does not match design_spec.md canvas_viewbox.')
    page_width, page_height = canvas.pixel_dimensions
    defs, duplicates = project_definition_index(root)

    def length(element, name):
        return parse_project_geometry_length(element.get(name, '0'), name)

    def frame(element):
        return tuple(length(element, name) for name in ('x', 'y', 'width', 'height'))

    def on_page(bounds, matrix):
        left, top, width, height = bounds
        return all(
            -1e-6 <= x <= page_width + 1e-6 and -1e-6 <= y <= page_height + 1e-6
            for x, y in (
                transform_point(matrix, col, row)
                for col in (left, left + width) for row in (top, top + height)
            )
        )

    def crop_on_page(element, bounds, matrix):
        clip_id = resolve_url_id(element.get('clip-path', ''))
        clip = defs.get(clip_id)
        if clip is None or clip_id in duplicates or clip.tag.rsplit('}', 1)[-1] != 'clipPath':
            return False
        shapes = [node for node in clip if node.tag.rsplit('}', 1)[-1] not in {'title', 'desc'}]
        if len(shapes) != 1:
            return False
        shape = shapes[0]
        tag = shape.tag.rsplit('}', 1)[-1]
        if tag in {'circle', 'ellipse'}:
            rx = length(shape, 'r' if tag == 'circle' else 'rx')
            ry = rx if tag == 'circle' else length(shape, 'ry')
            crop = (length(shape, 'cx') - rx, length(shape, 'cy') - ry, 2 * rx, 2 * ry)
        else:
            crop = frame(shape) if tag == 'rect' else project_path_like_bounds(shape)
        if crop is None or crop[2] <= 0 or crop[3] <= 0:
            return False
        left, top, width, height = bounds
        crop_x, crop_y, crop_width, crop_height = crop
        if clip.get('clipPathUnits') == 'objectBoundingBox':
            crop_x, crop_y = left + crop_x * width, top + crop_y * height
            crop_width, crop_height = crop_width * width, crop_height * height
        x, y = max(left, crop_x), max(top, crop_y)
        right = min(left + width, crop_x + crop_width)
        bottom = min(top + height, crop_y + crop_height)
        return right > x and bottom > y and on_page((x, y, right - x, bottom - y), matrix)

    def visit(element, parent_matrix):
        tag = element.tag.rsplit('}', 1)[-1]
        if tag == 'defs':
            return
        matrix = matrix_multiply(parent_matrix, parse_transform_matrix(element.get('transform', '')))
        if tag == 'image' or (tag == 'svg' and element is not root):
            label = element.get('id') or element.get('href') or tag
            bounds = frame(element)
            if bounds[2] <= 0 or bounds[3] <= 0:
                raise ValueError(f'Image must have a positive width and height: {label!r}.')
            if not on_page(bounds, matrix) and not crop_on_page(element, bounds, matrix):
                raise ValueError(f'Image extends outside the slide canvas: {label!r}; fit its frame or crop it inside the slide.')
            return
        for child in element:
            visit(child, matrix)

    visit(root, IDENTITY_MATRIX)


def publish_export(staged_pptx, staged_png, output, png):
    previous = staged_png.with_name('previous-preview.png')
    if png.exists():
        shutil.copy2(png, previous)
    staged_png.replace(png)
    try:
        staged_pptx.replace(output)
    except OSError:
        if previous.exists():
            previous.replace(png)
        else:
            png.unlink()
        raise


def _copy_layout(layout, workspace, *, include_images=True):
    if workspace.exists():
        raise ValueError(f'Workspace already exists: {workspace}')
    excluded = ('preview.png', '__pycache__')
    if not include_images:
        excluded += ('images',)
    shutil.copytree(LIBRARY / layout, workspace, ignore=shutil.ignore_patterns(*excluded))


def main(argv=None):
    require_skill_integrity()
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('list', help='List layouts and image styles.')
    init = commands.add_parser('init', help='Copy one layout to a new workspace.')
    init.add_argument('layout')
    init.add_argument('workspace', type=Path)
    export = commands.add_parser('export', help='Export an authored single page as editable PPTX and PNG.')
    export.add_argument('workspace', type=Path)
    export.add_argument('-o', '--output', type=Path, required=True)
    export.add_argument('--force', action='store_true')
    compose = commands.add_parser('compose', help='Fill a registered layout from a JSON request and export one editable page.')
    compose.add_argument('request', type=Path)
    compose.add_argument('output_dir', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.command == 'list':
            print(json.dumps({'layouts': catalog(), 'image_styles': image_styles()},
                ensure_ascii=False, indent=2))
            return 0
        if args.command == 'compose':
            from single_page_compose import compose_page
            output_dir = outside_skill(args.output_dir)
            compose_page(args.request, output_dir, catalog=catalog(), library=LIBRARY,
                         initialize=_copy_layout,
                         export=lambda source, target: main(['export', str(source), '-o', str(target)]))
            print(f'Page bundle: {output_dir}')
            return 0
        workspace = outside_skill(args.workspace)
        if args.command == 'init':
            if args.layout not in catalog():
                raise ValueError(f'Unknown layout: {args.layout}')
            _copy_layout(args.layout, workspace)
            print(workspace)
            return 0

        source = slide_source(workspace)
        layout_id, viewbox = export_spec(source)
        output = outside_skill(args.output)
        if output.suffix.lower() != '.pptx':
            raise ValueError('Output must have a .pptx extension.')
        png = output.with_suffix('.png')
        for target in (output, png):
            if target.exists():
                if not target.is_file():
                    raise ValueError(f'Output is not a file: {target}.')
                if not args.force:
                    raise ValueError(f'Output already exists: {target}; use --force to replace.')
        from render_check import render_unavailable_message, renderer_status
        from svg_to_pptx.drawingml.theme_fonts import infer_master_text_style_spec
        from svg_to_pptx.pptx_package.builder import create_pptx_with_native_svg
        from svg_to_pptx.pptx_package.media import convert_svg_to_png
        from svg_to_pptx.pptx_package.template_structure import parse_template_slides
        from svg_to_pptx.use_expander import expand_use_data_icons, expand_local_use_references
        tree = ET.parse(source)
        expand_use_data_icons(tree.getroot(), workspace / 'icons')
        expand_local_use_references(tree.getroot())
        require_picture_bounds(tree.getroot(), viewbox)
        render_ok, _renderer, render_detail = renderer_status()
        if not render_ok:
            raise RuntimeError(render_unavailable_message(render_detail))
        slides = [source]
        text_style, _, _ = infer_master_text_style_spec(slides)
        native_objects = any(
            slot.placeholder in {'chart', 'table'}
            for spec in parse_template_slides(slides)
            for slot in spec.placeholders
        )
        from pptx import Presentation
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.single-page-', dir=output.parent) as temp_dir:
            staged_pptx = Path(temp_dir) / 'page.pptx'
            staged_png = staged_pptx.with_suffix('.png')
            # Keep relative image references anchored beside the source SVG.
            with tempfile.NamedTemporaryFile(suffix='.svg', dir=source.parent, delete=False) as handle:
                preview_source = Path(handle.name)
            try:
                inline_preview_pictures(tree.getroot(), source, workspace)
                tree.write(preview_source, encoding='utf-8', xml_declaration=True)
                if not convert_svg_to_png(preview_source, staged_png, width=1920, height=1080):
                    raise RuntimeError('SVG preview unavailable; install a working CairoSVG/Cairo renderer.')
            finally:
                preview_source.unlink(missing_ok=True)
            if not create_pptx_with_native_svg(
                svg_files=slides,
                output_path=staged_pptx,
                resource_root=workspace,
                canvas_format=None,
                expected_viewbox=viewbox,
                verbose=True,
                transition=None,
                enable_notes=False,
                animation=None,
                image_optimize=False,
                native_objects=native_objects,
                pptx_structure='structured',
                use_layout_placeholder_frames=True,
                master_text_style_spec=text_style,
                structure_name=layout_id,
            ):
                raise RuntimeError('Could not export all slide elements.')
            if not staged_pptx.is_file() or len(Presentation(staged_pptx).slides) != 1:
                raise RuntimeError('Exported PPTX did not contain exactly one slide.')
            publish_export(staged_pptx, staged_png, output, png)
        print(f'PPTX: {output}\nSVG source preview (not a PowerPoint render): {png}')
        return 0
    except (OSError, ValueError, RuntimeError, ET.ParseError, ImportError, BadZipFile) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    raise SystemExit(main())
