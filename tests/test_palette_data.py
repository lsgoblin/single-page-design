"""B01/B04/A05：56 组标签、关键词规则与六组固定输入。"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = REPO_ROOT / 'scripts'
REFERENCE = REPO_ROOT / 'references' / 'color_palettes'
FIXTURES = REPO_ROOT / 'tests' / 'fixtures' / 'palette_cases'
INDEX = REPO_ROOT / 'templates' / 'color_palettes' / 'color_palettes_index.json'

SPOTCHECK = {
    'P01': {
        'mood': ['natural', 'fresh', 'grounded'],
        'scene': ['nature', 'editorial'],
        'lightness': 'mixed', 'contrast': 'low',
        'temperature': 'neutral', 'saturation': 'balanced',
    },
    'P03': {
        'mood': ['restrained', 'cool', 'premium'],
        'scene': ['business', 'tech'],
        'lightness': 'mixed', 'contrast': 'high',
        'temperature': 'neutral', 'saturation': 'muted',
    },
    'P11': {
        'mood': ['warm', 'playful', 'romantic'],
        'scene': ['food', 'festival'],
        'lightness': 'light', 'contrast': 'low',
        'temperature': 'warm', 'saturation': 'vivid',
    },
    'P20': {
        'mood': ['premium', 'tech', 'grounded'],
        'scene': ['tech', 'business'],
        'lightness': 'dark', 'contrast': 'high',
        'temperature': 'neutral', 'saturation': 'balanced',
    },
    'P24': {
        'mood': ['playful', 'rich', 'romantic'],
        'scene': ['fashion', 'art'],
        'lightness': 'mixed', 'contrast': 'medium',
        'temperature': 'warm', 'saturation': 'vivid',
    },
    'P32': {
        'mood': ['warm', 'playful', 'retro'],
        'scene': ['food', 'festival'],
        'lightness': 'light', 'contrast': 'low',
        'temperature': 'warm', 'saturation': 'vivid',
    },
    'P41': {
        'mood': ['restrained', 'cool', 'premium'],
        'scene': ['business', 'editorial'],
        'lightness': 'mixed', 'contrast': 'high',
        'temperature': 'cool', 'saturation': 'muted',
    },
    'P47': {
        'mood': ['rich', 'retro', 'grounded'],
        'scene': ['editorial', 'fashion'],
        'lightness': 'dark', 'contrast': 'high',
        'temperature': 'warm', 'saturation': 'balanced',
    },
    'P49': {
        'mood': ['restrained', 'natural', 'cool'],
        'scene': ['editorial', 'nature'],
        'lightness': 'light', 'contrast': 'high',
        'temperature': 'neutral', 'saturation': 'muted',
    },
    'P56': {
        'mood': ['natural', 'grounded', 'restrained'],
        'scene': ['nature', 'editorial'],
        'lightness': 'mixed', 'contrast': 'high',
        'temperature': 'neutral', 'saturation': 'balanced',
    },
}


@pytest.fixture(scope='module')
def pc():
    sys.path.insert(0, str(SCRIPTS))
    try:
        import palette_contract as module
        yield module
    finally:
        sys.path.remove(str(SCRIPTS))


def load_palette(palette_id):
    return json.loads(
        (REPO_ROOT / 'templates' / 'color_palettes' / palette_id / 'palette.json')
        .read_text(encoding='utf-8')
    )


def fixture_files():
    return sorted(FIXTURES.glob('case-*.json'))


def test_all_56_palettes_are_tagged(pc):
    ids = pc.palette_ids()
    assert len(ids) == 56
    taxonomy = pc.load_taxonomy()
    for palette_id in ids:
        tags = load_palette(palette_id).get('tags')
        assert tags is not None, palette_id
        pc.validate_palette_tags(tags, taxonomy)


def test_palette_colors_and_order_are_preserved(pc):
    index = json.loads(INDEX.read_text(encoding='utf-8'))
    problems = []
    for palette_id in pc.palette_ids():
        palette = load_palette(palette_id)
        colors = [color['hex'] for color in palette['colors']]
        if palette['id'] != palette_id:
            problems.append(f'{palette_id}: id={palette["id"]!r}')
        if colors != index[palette_id]['colors']:
            problems.append(f'{palette_id}: colors/order changed')
        if [color['position'] for color in palette['colors']] != [1, 2, 3, 4, 5]:
            problems.append(f'{palette_id}: positions changed')
    assert not problems, '\n'.join(problems)


def test_palette_tag_spotcheck(pc):
    taxonomy = pc.load_taxonomy()
    for palette_id, expected in SPOTCHECK.items():
        tags = load_palette(palette_id)['tags']
        pc.validate_palette_tags(tags, taxonomy)
        for key, value in expected.items():
            assert tags[key] == value, f'{palette_id}.{key}: {tags[key]!r} != {value!r}'


def test_keyword_rules_validate(pc):
    rules = pc.load_keyword_rules()
    pc.validate_keyword_rules(rules)
    assert rules['source'] == 'description'
    assert set(rules['excluded_fields']) == {'copy.title', 'copy.body', 'copy.meta'}
    assert len(rules['rules']) >= 60


def test_keyword_rules_cover_every_dimension(pc):
    rules = pc.load_keyword_rules()
    dimensions = Counter(rule['dimension'] for rule in rules['rules'])
    assert set(dimensions) == {
        'mood', 'scene', 'lightness', 'contrast', 'temperature', 'saturation'
    }


def test_keyword_rules_include_negation_and_color_words(pc):
    rules = pc.load_keyword_rules()['rules']
    terms = {term for rule in rules for term in rule['terms']}
    assert any(rule['negative'] for rule in rules)
    assert {'黑白', '温暖', '低对比', '莫兰迪'} <= terms


def test_exactly_six_fixtures_are_present(pc):
    files = fixture_files()
    assert len(files) == 6
    ids = [json.loads(path.read_text(encoding='utf-8'))['id'] for path in files]
    assert len(set(ids)) == 6
    for path in files:
        payload = json.loads(path.read_text(encoding='utf-8'))
        pc.validate_input(payload['input'])


@pytest.mark.parametrize('fixture_path', fixture_files(), ids=lambda path: path.stem)
def test_fixture_invariants(pc, fixture_path):
    fixture = json.loads(fixture_path.read_text(encoding='utf-8'))
    payload = fixture['input']
    expect = fixture['expect']
    pc.validate_input(payload)
    resolved = pc.resolve_input(payload)

    assert resolved['trigger'] == expect['trigger'], fixture['id']
    assert resolved['palette_decision_allowed'] is expect['palette_decision_allowed']
    assert resolved['copy_excluded'] is expect['copy_excluded']
    assert resolved['description_used_as_supplement'] is expect['description_used_as_supplement']
    assert resolved['reason'] == expect['reason']
    for token in expect['keyword_text_contains']:
        assert token in resolved['keyword_text'], (fixture['id'], token)
    for token in expect['keyword_text_excludes']:
        assert token not in resolved['keyword_text'], (fixture['id'], token)
    if expect['palette_locked'] is None:
        assert resolved['explicit']['palette'] is None
    else:
        assert resolved['explicit']['palette'] == expect['palette_locked']
        assert resolved['palette_decision_allowed'] is True

    if 'palette_tags' in expect:
        tags = load_palette(expect['palette_locked'])['tags']
        for key, value in expect['palette_tags'].items():
            assert tags[key] == value

    if 'contrast_policy' in expect:
        policy = expect['contrast_policy']
        role_rules = pc.load_role_rules()
        assert role_rules['preserve']['palette_id'] is policy['preserve_palette_id']
        assert role_rules['preserve']['accent_hue'] is policy['accent_hue_locked']
        assert set(policy['derived_roles_allowed']) <= set(
            role_rules['derivation']['allowed_roles']
        )
        assert set(policy['derived_roles_forbidden']) <= set(
            role_rules['derivation']['forbidden_roles']
        )
        assert role_rules['failure']['status'] == policy['failure_status']
        assert role_rules['failure']['exit_code'] == policy['failure_exit_code']


def test_fixture_copy_tokens_never_reach_keyword_text(pc):
    for path in fixture_files():
        fixture = json.loads(path.read_text(encoding='utf-8'))
        copy = fixture['input'].get('copy') or {}
        copy_text = ' '.join(
            [copy.get('title', ''), copy.get('body', '')] + list(copy.get('meta', []))
        )
        resolved = pc.resolve_input(fixture['input'])
        for token in copy_text.split():
            assert token not in resolved['keyword_text'], (fixture['id'], token)


def test_validate_all_reports_full_coverage(pc):
    summary = pc.validate_all()
    assert summary['ok'] is True
    assert summary['palettes'] == 56
    assert summary['tagged'] == 56
    assert summary['keyword_rules'] >= 60
