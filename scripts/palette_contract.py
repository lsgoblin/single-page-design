#!/usr/bin/env python3
"""Deterministic contract for automatic palette selection.

This module owns input normalization, schema validation, canonical JSON and
rule loading. It deliberately does not score palettes or assign roles; the
matcher (B05-B12) consumes these contracts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

try:
    from jsonschema import Draft202012Validator
    from jsonschema.exceptions import ValidationError
except ImportError as exc:  # pragma: no cover - requirements carry jsonschema
    raise SystemExit('jsonschema is required: python -m pip install jsonschema') from exc

SKILL_ROOT = Path(__file__).resolve().parent.parent
PALETTE_ROOT = SKILL_ROOT / 'templates' / 'color_palettes'
REFERENCE_ROOT = SKILL_ROOT / 'references' / 'color_palettes'
FIXTURE_ROOT = SKILL_ROOT / 'tests' / 'fixtures' / 'palette_cases'

SCHEMA_NAMES = (
    'input.schema.json',
    'decision.schema.json',
    'palette_tags.schema.json',
    'keyword_rules.schema.json',
)

PRIORITY = ('explicit', 'image', 'text', 'default')
HEX_PATTERN = re.compile(r'^#[0-9A-Fa-f]{6}$')


class PaletteContractError(ValueError):
    """A readable contract violation."""


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except OSError as exc:
        raise PaletteContractError(f'Cannot read {path}: {exc}') from exc
    except json.JSONDecodeError as exc:
        raise PaletteContractError(f'Invalid JSON in {path}: {exc}') from exc


def _schema(name: str) -> dict:
    return _load_json(REFERENCE_ROOT / name)


def _validate(instance: Any, schema_name: str, label: str) -> None:
    schema = _schema(schema_name)
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(instance), key=lambda error: list(error.path))
    if not errors:
        return
    first = errors[0]
    where = '/'.join(str(part) for part in first.absolute_path) or '<root>'
    raise PaletteContractError(f'{label} violates {schema_name} at {where}: {first.message}')


def load_taxonomy() -> dict:
    return _load_json(REFERENCE_ROOT / 'taxonomy.json')


def load_match_rules() -> dict:
    return _load_json(REFERENCE_ROOT / 'match_rules.json')


def load_role_rules() -> dict:
    return _load_json(REFERENCE_ROOT / 'role_rules.json')


def load_keyword_rules() -> dict:
    path = REFERENCE_ROOT / 'keyword_rules.json'
    if not path.is_file():
        raise PaletteContractError(f'Missing keyword rules: {path}')
    return _load_json(path)


def palette_ids() -> tuple[str, ...]:
    return tuple(sorted(path.parent.name for path in PALETTE_ROOT.glob('P*/palette.json')))


def palette_path(palette_id: str) -> Path:
    return PALETTE_ROOT / palette_id / 'palette.json'


def normalize_text(value: Any) -> str:
    """NFKC + casefold + whitespace collapse; deterministic across inputs."""
    if value is None:
        return ''
    text = unicodedata.normalize('NFKC', str(value))
    text = text.casefold().strip()
    return re.sub(r'\s+', ' ', text)


def _has_value(value: Any) -> bool:
    if isinstance(value, str):
        return bool(normalize_text(value))
    return bool(value)


def validate_input(payload: Any) -> None:
    _validate(payload, 'input.schema.json', 'palette input')


def validate_decision(decision: Any) -> None:
    _validate(decision, 'decision.schema.json', 'palette decision')


def validate_palette_tags(tags: Any, taxonomy: dict | None = None) -> None:
    """Validate one tags object. Allowed values come from taxonomy.json."""
    _validate(tags, 'palette_tags.schema.json', 'palette tags')
    taxonomy = taxonomy or load_taxonomy()
    dimensions = taxonomy['dimensions']
    for dimension in ('mood', 'scene'):
        allowed = set(dimensions[dimension]['values'])
        for tag in tags[dimension]:
            if tag not in allowed:
                raise PaletteContractError(f'Unknown {dimension} tag: {tag!r}')
    for dimension in ('lightness', 'contrast', 'temperature', 'saturation'):
        allowed = set(dimensions[dimension]['values'])
        if tags[dimension] not in allowed:
            raise PaletteContractError(f'Unknown {dimension} tag: {tags[dimension]!r}')


def validate_keyword_rules(rules: Any, taxonomy: dict | None = None) -> None:
    _validate(rules, 'keyword_rules.schema.json', 'palette keyword rules')
    taxonomy = taxonomy or load_taxonomy()
    dims = taxonomy['dimensions']
    seen: set[str] = set()
    excluded = set(rules['excluded_fields'])
    required_excluded = {'copy.title', 'copy.body', 'copy.meta'}
    if not required_excluded.issubset(excluded):
        missing = ', '.join(sorted(required_excluded - excluded))
        raise PaletteContractError(f'Keyword rules must exclude copy fields: {missing}')
    for rule in rules['rules']:
        if rule['id'] in seen:
            raise PaletteContractError(f'Duplicate keyword rule id: {rule["id"]}')
        seen.add(rule['id'])
        dimension = rule['dimension']
        if rule['tag'] not in dims[dimension]['values']:
            raise PaletteContractError(
                f'{rule["id"]}: tag {rule["tag"]!r} is not in taxonomy dimension {dimension}'
            )
        if rule['negative'] and rule['weight'] >= 0:
            raise PaletteContractError(f'{rule["id"]}: negative rule needs a negative weight')
        if not rule['negative'] and rule['weight'] <= 0:
            raise PaletteContractError(f'{rule["id"]}: positive rule needs a positive weight')


def resolve_input(payload: dict) -> dict:
    """Normalize one input into the shared trigger/keyword fields.

    Contract highlights:
    - explicit palette/colors always win;
    - image beats description;
    - description is only a supplement when an image exists;
    - copy is never copied into keyword_text.
    """
    validate_input(payload)
    mode = payload['mode']
    image = payload.get('image') or None
    description = payload.get('description') or ''
    copy = payload.get('copy') or {}
    explicit = payload.get('explicit') or {}
    warnings: list[str] = []

    palette = explicit.get('palette') or None
    colors = list(explicit.get('colors') or [])
    if palette and colors:
        warnings.append('explicit.palette overrides explicit.colors')
        colors = []
    if palette and palette not in palette_ids():
        raise PaletteContractError(f'Unknown explicit palette: {palette!r}')

    description_text = normalize_text(description)
    if palette or colors:
        trigger = 'explicit'
    elif image:
        trigger = 'image'
    elif description_text:
        trigger = 'text'
    else:
        trigger = None

    keyword_text = description_text if trigger in ('image', 'text') else ''
    copy_present = bool(copy)
    if trigger is None:
        reason = 'copy_is_not_a_palette_trigger' if copy_present else 'no_palette_trigger'
    else:
        reason = None

    return {
        'mode': mode,
        'trigger': trigger,
        'palette_decision_allowed': trigger is not None,
        'keyword_source': 'description',
        'keyword_text': keyword_text,
        'copy_present': copy_present,
        'copy_excluded': True,
        'image': image,
        'description': description,
        'description_used_as_supplement': trigger == 'image' and bool(keyword_text),
        'explicit': {
            'palette': palette,
            'colors': colors,
            'font': explicit.get('font'),
            'layout': explicit.get('layout'),
        },
        'warnings': warnings,
        'reason': reason,
    }


def canonical_json(value: Any) -> str:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(',', ':'),
        allow_nan=False,
    )


def sha256_json(value: Any) -> str:
    digest = hashlib.sha256(canonical_json(value).encode('utf-8')).hexdigest()
    return f'sha256:{digest}'


def decision_hash(decision: dict) -> str:
    """Stable hash of a decision record (no timestamps or paths by contract)."""
    return sha256_json(decision)


def validate_all() -> dict:
    taxonomy = load_taxonomy()
    match_rules = load_match_rules()
    role_rules = load_role_rules()

    expected_dimensions = {'mood', 'scene', 'lightness', 'contrast', 'temperature', 'saturation'}
    if set(taxonomy.get('dimensions', {})) != expected_dimensions:
        raise PaletteContractError('taxonomy.json is missing one or more dimensions')
    if set(taxonomy.get('assignment', {})) != expected_dimensions:
        raise PaletteContractError('taxonomy.json assignment does not cover every dimension')

    if tuple(match_rules.get('priority', ())) != PRIORITY:
        raise PaletteContractError(f'match_rules priority must be {PRIORITY!r}')
    if match_rules.get('explicit', {}).get('allow_contrast_replacement') is not False:
        raise PaletteContractError('match_rules must forbid contrast-driven palette replacement')
    for key in ('triggers', 'mixed_input', 'scoring', 'thresholds', 'image_extraction', 'determinism'):
        if key not in match_rules:
            raise PaletteContractError(f'match_rules.json is missing {key!r}')

    preserve = role_rules.get('preserve', {})
    for key in ('palette_id', 'color_order', 'accent_hue', 'no_silent_swap'):
        if preserve.get(key) is not True:
            raise PaletteContractError(f'role_rules.preserve.{key} must be true')
    failure = role_rules.get('failure', {})
    if failure.get('status') != 'no_compliant_solution' or failure.get('exit_code') != 1:
        raise PaletteContractError('role_rules.failure must define no_compliant_solution/exit 1')
    if role_rules.get('derivation', {}).get('neutral_only') is not True:
        raise PaletteContractError('role_rules.derivation.neutral_only must be true')
    for role in ('accent', 'support', 'background'):
        if role not in role_rules.get('derivation', {}).get('forbidden_roles', []):
            raise PaletteContractError(f'role_rules must forbid deriving {role}')

    ids = palette_ids()
    if len(ids) != 56:
        raise PaletteContractError(f'Expected 56 palettes, found {len(ids)}')
    tagged = 0
    for palette_id in ids:
        palette = _load_json(palette_path(palette_id))
        if palette.get('id') != palette_id:
            raise PaletteContractError(f'{palette_id}: palette.json id mismatch')
        colors = palette.get('colors', [])
        if len(colors) != 5 or not all(HEX_PATTERN.fullmatch(color.get('hex', '')) for color in colors):
            raise PaletteContractError(f'{palette_id}: expected five #RRGGBB colors')
        tags = palette.get('tags')
        if tags is None:
            continue
        validate_palette_tags(tags, taxonomy)
        tagged += 1

    keyword_count = 0
    keyword_path = REFERENCE_ROOT / 'keyword_rules.json'
    if keyword_path.is_file():
        keyword_rules = load_keyword_rules()
        validate_keyword_rules(keyword_rules, taxonomy)
        keyword_count = len(keyword_rules['rules'])

    return {
        'ok': True,
        'palettes': len(ids),
        'tagged': tagged,
        'taxonomy_dimensions': len(taxonomy['dimensions']),
        'keyword_rules': keyword_count,
        'schemas': list(SCHEMA_NAMES),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--validate', action='store_true', help='Validate palettes, rules and schemas.')
    args = parser.parse_args(argv)
    try:
        summary = validate_all()
    except PaletteContractError as exc:
        print(f'Error: {exc}', file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    raise SystemExit(main())
