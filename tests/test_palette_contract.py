"""配色契约：输入归一化、schema、确定性与规则表。

这些测试只覆盖 A01–A05 的共享契约，不实现 B05–B12 的匹配或角色分配。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / 'scripts'
REFERENCE = REPO_ROOT / 'references' / 'color_palettes'


@pytest.fixture(scope='module')
def pc():
    sys.path.insert(0, str(SCRIPTS))
    try:
        import palette_contract as module
        yield module
    finally:
        sys.path.remove(str(SCRIPTS))


def input_payload(**overrides):
    payload = {
        'mode': 'image-layout',
        'image': None,
        'description': None,
        'copy': None,
        'explicit': None,
    }
    payload.update(overrides)
    return payload


def valid_decision():
    return {
        'schema_version': 1,
        'input_hash': 'sha256:' + '0' * 64,
        'mode': 'image-layout',
        'status': 'ok',
        'trigger': 'text',
        'palette': {
            'id': 'P01',
            'colors': ['#839623', '#547830', '#7CA481', '#DEA376', '#9CB5D1'],
            'source': 'palette',
        },
        'roles': {
            'background': {'hex': '#F0F0EF', 'source': 'palette'},
            'body_text': {'hex': '#2D1F1E', 'source': 'palette'},
            'accent': {'hex': '#839623', 'source': 'palette'},
            'divider': {'hex': '#7B7979', 'source': 'palette'},
        },
        'candidates': [],
        'rules': [{'id': 'PAL-PRIORITY-01', 'result': 'description selected text trigger'}],
        'warnings': [],
        'determinism': {
            'algorithm': 'quantize-v1',
            'rounding': 'half_up',
            'canonicalization': 'sorted-keys',
        },
    }


def test_contract_files_load(pc):
    taxonomy = pc.load_taxonomy()
    match_rules = pc.load_match_rules()
    role_rules = pc.load_role_rules()
    assert set(taxonomy['dimensions']) == {
        'mood', 'scene', 'lightness', 'contrast', 'temperature', 'saturation'
    }
    assert tuple(match_rules['priority']) == ('explicit', 'image', 'text', 'default')
    assert match_rules['explicit']['allow_contrast_replacement'] is False
    assert role_rules['preserve']['no_silent_swap'] is True


def test_taxonomy_values_have_labels(pc):
    taxonomy = pc.load_taxonomy()
    for dimension, entry in taxonomy['dimensions'].items():
        assert entry['label_zh'], dimension
        assert entry['values'], dimension
        for key, value in entry['values'].items():
            assert value['label_zh'], f'{dimension}.{key}'
            assert value['definition'], f'{dimension}.{key}'


def test_schemas_are_present(pc):
    for name in pc.SCHEMA_NAMES:
        assert (REFERENCE / name).is_file(), name


def test_valid_input_is_accepted(pc):
    pc.validate_input(input_payload(description='温暖复古的编辑感'))


def test_input_schema_rejects_unknown_mode_and_bad_hex(pc):
    with pytest.raises(pc.PaletteContractError):
        pc.validate_input(input_payload(mode='poster'))
    with pytest.raises(pc.PaletteContractError):
        pc.validate_input(input_payload(explicit={'colors': ['#12345']}))
    with pytest.raises(pc.PaletteContractError):
        pc.validate_input(input_payload(extra='not allowed'))


def test_valid_decision_is_accepted(pc):
    pc.validate_decision(valid_decision())


def test_decision_schema_requires_roles_when_ok(pc):
    decision = valid_decision()
    decision['roles'] = {}
    with pytest.raises(pc.PaletteContractError):
        pc.validate_decision(decision)


def test_decision_schema_rejects_bad_color(pc):
    decision = valid_decision()
    decision['roles']['accent']['hex'] = '#12345'
    with pytest.raises(pc.PaletteContractError):
        pc.validate_decision(decision)


def test_resolve_text_only_allows_palette_decision(pc):
    resolved = pc.resolve_input(input_payload(description='温暖复古的编辑感'))
    assert resolved['trigger'] == 'text'
    assert resolved['palette_decision_allowed'] is True
    assert resolved['keyword_text'] == '温暖复古的编辑感'
    assert resolved['reason'] is None


def test_resolve_image_beats_text_and_keeps_description_as_supplement(pc):
    resolved = pc.resolve_input(input_payload(image='cover.png', description='低对比'))
    assert resolved['trigger'] == 'image'
    assert resolved['keyword_text'] == '低对比'
    assert resolved['description_used_as_supplement'] is True


def test_resolve_explicit_beats_image_and_text(pc):
    resolved = pc.resolve_input(input_payload(
        image='cover.png',
        description='温暖',
        explicit={'palette': 'P01'},
    ))
    assert resolved['trigger'] == 'explicit'
    assert resolved['explicit']['palette'] == 'P01'
    assert resolved['keyword_text'] == ''
    assert resolved['description_used_as_supplement'] is False


def test_palette_wins_over_explicit_colors(pc):
    resolved = pc.resolve_input(input_payload(
        explicit={'palette': 'P01', 'colors': ['#112233']},
    ))
    assert resolved['explicit']['palette'] == 'P01'
    assert resolved['explicit']['colors'] == []
    assert resolved['warnings'] == ['explicit.palette overrides explicit.colors']


def test_copy_is_never_a_keyword_source(pc):
    resolved = pc.resolve_input(input_payload(
        image='cover.png',
        description='温暖',
        copy={'title': 'COPY_ONLY_TOKEN', 'body': 'COPY_ONLY_TOKEN', 'meta': ['COPY_ONLY_TOKEN']},
    ))
    assert 'COPY_ONLY_TOKEN' not in resolved['keyword_text']
    assert resolved['copy_excluded'] is True
    assert resolved['copy_present'] is True


def test_copy_only_has_no_palette_trigger(pc):
    resolved = pc.resolve_input(input_payload(
        copy={'title': '只有文案', 'body': '没有图也没有描述'},
    ))
    assert resolved['trigger'] is None
    assert resolved['palette_decision_allowed'] is False
    assert resolved['reason'] == 'copy_is_not_a_palette_trigger'


def test_unknown_explicit_palette_fails(pc):
    with pytest.raises(pc.PaletteContractError):
        pc.resolve_input(input_payload(explicit={'palette': 'P99'}))


def test_canonical_json_is_stable_and_order_independent(pc):
    left = {'b': 1, 'a': [2, 3], 'c': {'z': 0, 'y': 1}}
    right = {'c': {'y': 1, 'z': 0}, 'a': [2, 3], 'b': 1}
    assert pc.canonical_json(left) == pc.canonical_json(right)
    assert pc.sha256_json(left) == pc.sha256_json(right)
    assert pc.canonical_json(left).startswith('{"a":')


def test_canonical_json_rejects_nan(pc):
    with pytest.raises(ValueError):
        pc.canonical_json({'score': float('nan')})


def test_decision_hash_changes_with_content(pc):
    first = valid_decision()
    second = valid_decision()
    assert pc.decision_hash(first) == pc.decision_hash(second)
    second['warnings'] = ['changed']
    assert pc.decision_hash(first) != pc.decision_hash(second)


def test_validate_all_reads_real_palette_files(pc):
    summary = pc.validate_all()
    assert summary['ok'] is True
    assert summary['palettes'] == 56
    assert summary['tagged'] in (0, 56)
