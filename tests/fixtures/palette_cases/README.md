# 配色契约固定输入

六组输入与期望不变量，用于锁定 A01/A04/A05 的共享行为。契约测试验证输入归一化；匹配器测试为图片场景生成合成色块，验证使用实际引擎时的触发、锁卡与失败行为。

| 文件 | 场景 | 必须成立 |
| --- | --- | --- |
| `case-01-text-only.json` | 只有描述 | `trigger=text`；允许返回配色决策；不要求有图 |
| `case-02-image-only.json` | 只有图片 | `trigger=image`；无描述也能决策 |
| `case-03-explicit-beats-image-and-text.json` | 图 + 描述 + 点名 P07 | `trigger=explicit`；色卡锁定 P07 并成功；描述不进关键词 |
| `case-04-mixed-description-supplements-copy-excluded.json` | 图 + 描述 + 文案 | 图定基调；描述只补充；`copy` 中的词不出现 |
| `case-05-explicit-low-contrast-policy.json` | 点名低对比 P11 | 不换卡；只派生中性文字/线条；强调色相锁定；无解明确失败 |
| `case-06-copy-only.json` | 只有文案 | 不产生配色决策；原因 `copy_is_not_a_palette_trigger` |

## 字段

- `input` 必须通过 `references/color_palettes/input.schema.json`。
- `expect.trigger`：`explicit` / `image` / `text` / `null`。
- `expect.palette_decision_allowed`：是否允许返回配色决策。
- `expect.keyword_text_contains` / `keyword_text_excludes`：对 `resolve_input()['keyword_text']` 的断言。
- `expect.palette_locked`：非空时必须等于 `resolve_input()['explicit']['palette']`。
- `expect.contrast_policy`：与 `role_rules.json` 的 `preserve` / `derivation` / `failure` 对照。
- `expect.palette_tags`：对色卡标签的抽查（如 P11 必须是低对比）。

## 运行

```text
python -m pytest -q tests/test_palette_data.py tests/test_palette_match.py
```
