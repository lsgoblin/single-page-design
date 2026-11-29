# 配色自动匹配契约

- 版本：1（2026-11-28）
- 状态：共享契约，供匹配器、渲染器和后续 worker 使用
- 适用：单页 PPT-layout、图片改造、图片排版的配色决策
- 调用与输出示例见[共用配色说明](README.md)；执行入口是 `scripts/palette_match.py`。

## 1. 文件职责

| 文件 | 作用 |
| --- | --- |
| `taxonomy.json` | 可评审的情绪/场景/明暗/对比度/冷暖/饱和度词表与初判阈值 |
| `match_rules.json` | 触发优先级、混合输入策略、评分权重、模式默认值、图片取色参数与确定性约定 |
| `role_rules.json` | 五色到背景/正文/强调/线条/辅助的角色约束、对比度门、派生公式与失败策略 |
| `keyword_rules.json` | 描述关键词到标签的规则（B04） |
| `input.schema.json` | 输入契约 |
| `decision.schema.json` | 决策记录契约 |
| `palette_tags.schema.json` | 单组色卡标签契约 |
| `keyword_rules.schema.json` | 关键词规则契约 |
| `../../scripts/palette_contract.py` | 上述契约的加载、校验、输入归一化与规范化 JSON |

## 2. 输入契约

```json
{
  "mode": "ppt-layout | image-layout | image-transform",
  "image": "包外图片路径或 null",
  "description": "自然语言描述或 null",
  "copy": {"title": "", "body": "", "meta": []},
  "explicit": {"palette": "P01", "colors": ["#RRGGBB"], "font": "黑体", "layout": "auto"}
}
```

- `mode` 必填。它只影响默认策略，不改变触发优先级。
- `image`、`description`、`explicit` 至少一项才能产生配色决策。
- `copy` 只用于排版；**任何 copy 字段都不进入关键词匹配**。
- `explicit.palette` 与 `explicit.colors` 同时出现时，色卡编号优先，颜色被忽略并记录警告 `explicit.palette overrides explicit.colors`。
- `explicit.colors` 接受 1–5 个 HEX；成功至少需要两种不同的原色承担背景和强调，其余角色只允许派生中性文字或线条。

## 3. 触发与优先级

```text
显式点名（色卡 / HEX）
  > 图片
  > 描述
  > 模式默认
```

| 输入组合 | trigger | 行为 |
| --- | --- | --- |
| 只有显式色卡/HEX | `explicit` | 直接锁定；不因对比度换卡 |
| 图 + 描述 | `image` | 图按量化 CIE76 ΔE 排序；描述只在 ΔE 同档时补充标签 |
| 图 + 显式 | `explicit` | 显式锁定；配色工具不读取图，可由外部流程另用 |
| 只有描述（有关键词命中） | `text` | 描述关键词检索；可以只返回配色决策 |
| 只有描述（非空但无关键词命中） | `default` | 走模式默认色卡；不伪造关键词证据 |
| 只有文案（copy） | `null` | 不产生配色决策，原因 `copy_is_not_a_palette_trigger` |
| 什么都没有 | `null` | 不产生配色决策，原因 `no_palette_trigger` |

说明：

- **关键词匹配**：中文按子串匹配；拉丁词按词边界匹配（`latin_word_boundary`），避免 `art` 命中 `start`、`tan` 命中 `standard`。同一标签的权重求和后 clamp 到 `[-1, 1]`；否定短语优先于同位置的肯定词。描述非空但没有命中时，决策记录的 `trigger` 用 `default`，而不是 `text`。
- **图片与描述同时存在**：图片取色先按量化 CIE76 ΔE 升序排序；描述只在 ΔE 同档时补充，不改变图片的基础排序。
- **图片取色参数**：`rgb-grid-v1`、最长边 128px、4-bit 量化、5 色、CIE76、EXIF transpose、ICC 转 sRGB、alpha 加权、BOX 缩放；可调参数在 `match_rules.image_extraction`。全透明图没有颜色证据，可降级到描述或模式默认；无法读取的图像报错。
- **模式默认**：`match_rules.default.palettes_by_mode` 明列 `ppt-layout=P03`、`image-layout=P07`、`image-transform=P09`；色卡不可用时按 ID 升序取首个合规色卡。
- **配色决策不要求先有图。** 纯文本或显式色卡都能返回色卡、角色和对比度。
- **完整 PPT 仍需要明确结构与文案**：参考图和模板来源可以由同一已选模板提供。配色可以先行，不能用配色决策冒充完整成品。见[单页工作流](../../workflows/single-page.md)。
- 图片排版成图仍需要图片或可读的画面描述；只有点名色卡、没有图/描述时，只返回配色决策，不生成整图。

## 4. 显式指定

- `explicit.palette` 必须是已登记色卡（`P01`–`P56`）。
- 显式指定是硬覆盖：**不因为对比度不达标而替换色卡**。
- 对比度不足时按 `role_rules.json` 处理：
  - 只派生中性灰阶正文或线条；
  - 强调色相保持原色，不调暗/调亮色相来“凑”对比度；
  - 没有合规方案时返回 `status: no_compliant_solution`，退出码 1，不产出半成品。

## 5. 五色角色与对比度

角色顺序：

```text
background → body_text → accent → divider → support
```

- 五个颜色优先各占一个角色；允许按对比和视觉权重少用颜色。
- `support` 是第五色，用作第二强调/图表系列；不强制使用。
- 对比度门（按 WCAG 2.2 相对亮度，使用未舍入对比度）：
  - 正文 ≥ 4.5:1
  - 大字（≥24px）≥ 3:1
  - 强调作文字 ≥ 4.5:1；作色块/线条 ≥ 3:1
  - 分隔线 ≥ 1.5:1
- 背景、强调、辅助禁止派生。正文、线条仅派生 R=G=B 的中性灰：在 `#000000` 到 `#FFFFFF` 间选达到阈值的最低对比度灰阶，记录 `role / base / toward / t / formula / hex`，角色项另记对背景对比度。
- 色卡编号、五色顺序、强调色相均不得因对比度被改写。

## 6. 决策记录

`decision.schema.json` 定义了完整字段。最低要求：

```json
{
  "schema_version": 1,
  "input_hash": "sha256:...",
  "mode": "image-layout",
  "status": "ok",
  "trigger": "text",
  "palette": {"id": "P22", "colors": ["..."], "source": "palette"},
  "roles": {
    "background": {"hex": "#...", "source": "palette"},
    "body_text": {"hex": "#...", "source": "palette"},
    "accent": {"hex": "#...", "source": "palette"},
    "divider": {"hex": "#...", "source": "palette"}
  },
  "candidates": [{"id": "P22", "score": 0.87, "matched_tags": ["warm", "editorial"]}],
  "rules": [{"id": "PAL-PRIORITY-01", "result": "description selected text trigger"}],
  "warnings": [],
  "determinism": {"algorithm": "rgb-grid-v1", "rounding": "half_up", "canonicalization": "sorted-keys-utf8"}
}
```

- `status`：`ok` / `no_compliant_solution` / `invalid_input`。
- `trigger`：`explicit` / `image` / `text` / `default` / `null`。描述非空但未命中关键词时用 `default`，并走 `match_rules.default.palettes_by_mode`。
- `candidates` 最多 3 个；文字/默认分数降序，图像按量化 ΔE 升序和描述补充分降序，最终以 ID 升序破平。
- `rules` 记录实际生效的规则 ID 与结果，保证“为什么是这张色卡”可回答。
- `derived` 记录每一个派生色；没有派生时为空数组。
- 不允许写入时间戳、随机数、绝对路径或未排序的集合。

## 7. 确定性

- 规范化 JSON：`sort_keys=True`、UTF-8、分隔符 `,`/`:`、`allow_nan=False`。
- 浮点：分数保留 4 位，对比度保留 2 位，统一 half-up 舍入。
- 输入哈希：`sha256` over canonical semantic input；参与配色的图片按内容哈希，不按路径。显式覆盖不读取被覆盖的图。
- 候选排序按第 6 节执行；禁止依赖字典/集合的偶然顺序。
- 规则文件按稳定顺序读取；新增规则只追加，不重排既有 ID。
- 同一输入、同一规则、同一环境 → 同一决策记录与同一 `decision_hash`。

## 8. Python 接口

```python
from palette_contract import (
    resolve_input,          # -> trigger/keyword_text/explicit/warnings
    validate_input,         # 抛 PaletteContractError
    validate_decision,      # 抛 PaletteContractError
    validate_palette_tags,  # tags + taxonomy
    validate_keyword_rules, # 规则 + taxonomy
    canonical_json,         # 稳定 JSON 字符串
    sha256_json,            # "sha256:..."
    decision_hash,          # 决策记录哈希
    load_taxonomy,
    load_match_rules,
    load_role_rules,
    load_keyword_rules,
    validate_all,           # CLI 用总校验
)
```

`resolve_input()` 返回的稳定字段：

| 字段 | 含义 |
| --- | --- |
| `trigger` | `explicit` / `image` / `text` / `None`；决策记录在描述非空但无命中时写 `default` |
| `palette_decision_allowed` | 是否允许返回配色决策 |
| `keyword_source` | 固定 `description` |
| `keyword_text` | 已归一化的描述；copy 永不进入 |
| `copy_present` | 是否提供了文案 |
| `copy_excluded` | 固定 `true` |
| `description_used_as_supplement` | 图为触发时，描述是否作为补充 |
| `explicit.palette` / `explicit.colors` | 硬覆盖值 |
| `warnings` | 如 `explicit.palette overrides explicit.colors` |
| `reason` | 无触发时的原因 |

## 9. 本地校验

```text
python scripts/palette_contract.py --validate
python -m pytest -q tests/test_palette_contract.py
```

`--validate` 检查 56 组色卡、标签、关键词规则、taxonomy 与规则表；缺标签时 `tagged` 会小于 56。
