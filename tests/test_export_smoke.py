"""导出冒烟测试：init -> 替换 {{...}} 占位符 -> export。

导出依赖 cairo 渲染预览图；没有 cairo 的机器上，`single_page.py export`
会在渲染阶段失败。因此成功导出用例在缺少 cairo 时 skip，而「未替换占位符
必须失败」的用例不依赖渲染器，照常执行。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SINGLE_PAGE = REPO_ROOT / 'scripts' / 'single_page.py'
LAYOUT = 'type_foreground_cover'
MARKER = re.compile(r'\{\{([A-Z][A-Z0-9_]*)\}\}')


def renderer_available():
    """与 single_page.py 同一判定：cairosvg 或 svglib 任一可用就能导出。"""
    scripts = str(REPO_ROOT / 'scripts')
    sys.path.insert(0, scripts)
    try:
        from render_check import renderer_status
    finally:
        sys.path.remove(scripts)
    ok, _renderer, _detail = renderer_status()
    return ok


RENDERER_AVAILABLE = renderer_available()


def run_single_page(*args):
    """以子进程调用真实的 single_page.py，保留完整 stdout/stderr。"""
    env = dict(os.environ, PYTHONUTF8='1', PYTHONDONTWRITEBYTECODE='1')
    return subprocess.run(
        [sys.executable, '-X', 'utf8', str(SINGLE_PAGE), *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        encoding='utf-8',
        errors='replace',
        timeout=300,
    )


def init_workspace(tmp_path, layout=LAYOUT):
    """复制一份模板到临时工作区。"""
    workspace = tmp_path / 'workspace'
    result = run_single_page('init', layout, str(workspace))
    assert result.returncode == 0, f'init 失败：\n{result.stdout}\n{result.stderr}'
    assert (workspace / 'templates').is_dir()
    return workspace


def replace_markers(workspace):
    """把模板 SVG 里的 {{...}} 占位符替换成可读示例文案。"""
    sources = sorted((workspace / 'templates').glob('*.svg'))
    assert len(sources) == 1, f'模板应只有一个 SVG，实际 {len(sources)} 个'
    source = sources[0]
    original = source.read_text(encoding='utf-8')
    replaced = MARKER.sub(lambda match: match.group(1).replace('_', ' ').title(), original)
    assert replaced != original, '模板里没有可替换的占位符'
    source.write_text(replaced, encoding='utf-8')
    return source


def test_catalog_layouts_still_initialize(tmp_path):
    result = run_single_page('list')
    assert result.returncode == 0, result.stderr
    layouts = json.loads(result.stdout)['layouts']
    assert layouts
    for layout in layouts:
        workspace = init_workspace(tmp_path / layout, layout)
        assert len(list((workspace / 'templates').glob('*.svg'))) == 1


def test_source_pptx_mirror_is_not_an_export_workspace(tmp_path):
    workspace = init_workspace(tmp_path)
    replace_markers(workspace)
    spec = workspace / 'templates' / 'design_spec.md'
    spec.write_text(
        spec.read_text(encoding='utf-8').replace('replication_mode: standard', 'replication_mode: mirror'),
        encoding='utf-8',
    )
    output = tmp_path / 'out.pptx'
    result = run_single_page('export', str(workspace), '-o', str(output))
    assert result.returncode != 0
    assert 'not a source-PPTX mirror' in result.stderr
    assert not output.exists()
    assert not output.with_suffix('.png').exists()


def test_export_rejects_unresolved_placeholders(tmp_path):
    """占位符未替换时，导出必须失败且不产出 pptx。"""
    workspace = init_workspace(tmp_path)
    output = tmp_path / 'out.pptx'
    result = run_single_page('export', str(workspace), '-o', str(output))
    combined = result.stdout + result.stderr
    assert result.returncode == 1, f'未替换占位符时导出应退出 1：\n{combined}'
    assert 'Replace all text fields before export' in combined, combined
    assert not output.exists()
    assert not output.with_suffix('.png').exists()


@pytest.mark.parametrize(
    ('old', 'new', 'error'),
    [
        ('../images/sample-background.png', '../../outside.png', 'Image must exist inside the workspace'),
        ('id="background-carrier"', 'id="background-carrier" transform="translate(-5 0)"', 'Image extends outside the slide canvas'),
        ('id="background-carrier"', 'id="background-carrier" clip-path="url(#missing)" transform="translate(-5 0)"', 'Image extends outside the slide canvas'),
    ],
)
def test_export_rejects_out_of_bounds_image(tmp_path, old, new, error):
    workspace = init_workspace(tmp_path)
    source = replace_markers(workspace)
    svg = source.read_text(encoding='utf-8')
    assert old in svg
    source.write_text(svg.replace(old, new, 1), encoding='utf-8')
    (tmp_path / 'outside.png').write_bytes((workspace / 'images/sample-background.png').read_bytes())
    output = tmp_path / 'out.pptx'
    result = run_single_page('export', str(workspace), '-o', str(output))
    assert result.returncode == 1 and error in result.stderr, result.stderr
    assert not output.exists()
    assert not output.with_suffix('.png').exists()


def test_export_reports_missing_renderer(tmp_path, monkeypatch, capsys):
    monkeypatch.syspath_prepend(str(SINGLE_PAGE.parent))
    import render_check
    from single_page import main

    monkeypatch.setattr(render_check, 'renderer_status', lambda: (False, None, 'test renderer unavailable'))
    workspace = init_workspace(tmp_path, 'single_big_number')
    replace_markers(workspace)
    output = tmp_path / 'out.pptx'
    assert main(['export', str(workspace), '-o', str(output)]) == 1
    assert 'test renderer unavailable' in capsys.readouterr().err
    assert not output.exists()
    assert not output.with_suffix('.png').exists()


@pytest.mark.parametrize('existing_pair', [False, True])
def test_pptx_failure_does_not_publish_preview(tmp_path, monkeypatch, capsys, existing_pair):
    monkeypatch.syspath_prepend(str(SINGLE_PAGE.parent))
    import render_check
    from single_page import main
    from svg_to_pptx.pptx_package import builder, media

    def render(_source, target, **_options):
        target.write_bytes(b'new PNG')
        return True

    def fail(*, output_path, **_options):
        output_path.write_bytes(b'incomplete PPTX')
        return False

    monkeypatch.setattr(render_check, 'renderer_status', lambda: (True, 'test', ''))
    monkeypatch.setattr(media, 'convert_svg_to_png', render)
    monkeypatch.setattr(builder, 'create_pptx_with_native_svg', fail)
    workspace = init_workspace(tmp_path, 'single_big_number')
    replace_markers(workspace)
    output = tmp_path / 'out.pptx'
    png = output.with_suffix('.png')
    if existing_pair:
        output.write_bytes(b'previous PPTX')
        png.write_bytes(b'previous PNG')
    assert main(['export', str(workspace), '-o', str(output), '--force']) == 1
    assert 'Could not export all slide elements' in capsys.readouterr().err
    assert not list(tmp_path.glob('.single-page-*'))
    if existing_pair:
        assert output.read_bytes() == b'previous PPTX'
        assert png.read_bytes() == b'previous PNG'
    else:
        assert not output.exists()
        assert not png.exists()


def test_publish_restores_preview_when_pptx_replace_fails(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(SINGLE_PAGE.parent))
    from single_page import publish_export

    staged = tmp_path / 'staged'
    staged.mkdir()
    staged_pptx = staged / 'page.pptx'
    staged_png = staged / 'page.png'
    output = tmp_path / 'page.pptx'
    png = tmp_path / 'page.png'
    output.write_bytes(b'previous PPTX')
    png.write_bytes(b'previous PNG')
    staged_pptx.write_bytes(b'new PPTX')
    staged_png.write_bytes(b'new PNG')
    replace = Path.replace

    def fail_pptx_replace(source, target):
        if source == staged_pptx:
            raise PermissionError('PPTX is locked')
        return replace(source, target)

    monkeypatch.setattr(Path, 'replace', fail_pptx_replace)
    with pytest.raises(PermissionError, match='PPTX is locked'):
        publish_export(staged_pptx, staged_png, output, png)
    assert output.read_bytes() == b'previous PPTX'
    assert png.read_bytes() == b'previous PNG'


@pytest.mark.skipif(
    not RENDERER_AVAILABLE,
    reason='没有可用的 PNG 渲染器（cairosvg 与 svglib 都不可用），导出需要它生成预览图',
)
@pytest.mark.parametrize(('layout', 'expected_text'), [
    (LAYOUT, {'Title', 'Subtitle'}),
    ('single_big_number', {'Metric', 'Caption'}),
    ('arc_perspective_cards', {'Title', 'Subtitle', 'Section Name', 'Key Message', 'Content Area'}),
])
def test_export_produces_single_slide_pptx(tmp_path, layout, expected_text):
    """替换占位符后能导出可打开、恰好一页的 pptx。"""
    from pptx import Presentation

    workspace = init_workspace(tmp_path, layout)
    replace_markers(workspace)
    output = tmp_path / 'export' / 'single-page.pptx'
    result = run_single_page('export', str(workspace), '-o', str(output))
    assert result.returncode == 0, f'export 失败：\n{result.stdout}\n{result.stderr}'
    assert output.is_file(), '未生成 pptx'
    assert output.with_suffix('.png').is_file(), '未生成预览 png'
    presentation = Presentation(str(output))
    assert len(presentation.slides) == 1, f'pptx 应恰好 1 页，实际 {len(presentation.slides)} 页'
    assert {
        shape.text for shape in presentation.slides[0].shapes
        if shape.has_text_frame and shape.text
    } == expected_text
