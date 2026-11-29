# 字体与字号规范

图片排版只用一个 **4 级字阶**；默认 2 类字体（宋 / 黑二选一 + 等宽），用户可点名覆盖。

字阶数据见 [type_hierarchy.json](type_hierarchy.json)，字体池见 [typography_index.json](typography_index.json)，自动选择规则见 [typography_rules.json](typography_rules.json)。

## 默认 4 级

| 层级 | 字号 | 字重 | 行高 |
| --- | ---: | --- | ---: |
| 标题 | 100% | 600 | 1.3 |
| 正文 | 40% | 400 | 1.3 |
| 标注 | 32% | 500 | 1.3 |
| 脚注 | 20% | 300 | 1.3 |

- 先定标题实际字号，其余按百分比换算；百分比与 px 同时写。
- 用户说「弱一点」→ 正文 55% / 标注 38% / 脚注 25%。
- 缺少、为空或只有空白的层级省略。标题省略时仍用标题基准字号推算其它层级。
- `sizes_px` 按层覆盖字号。全局或按层 `min_px` 是下限，默认 1 px，排版模板可传入所需的可读下限。标题先应用其下限，再作为其它层级的比例基准。其它层级独立应用下限，超出时由排版层处理。

## 默认字体

| 组 | 默认家族 | 回退 | 用途 |
| --- | --- | --- | --- |
| **宋** | 思源宋体 | Noto Serif SC / SimSun | 插画、纸感、通用 |
| **黑** | 思源黑体 | Noto Sans SC / Microsoft YaHei | 照片、现代、正文 |
| **等宽** | Consolas | Courier New | 数字、英文、标注 |

- 默认只读这 3 组；用户点名时从 [字体池](typography_index.json) 的 23 款里选。
- 按已知图片类别、描述关键词、图片启发式的顺序选宋或黑。图片只从缩略图的颜色数量、边缘和色度推断照片或插画。证据不足时采用数据里配置的默认组。
- 每个层级优先使用用户指定字体，其次使用模板当前字体栈，最后自动匹配。可点名登记 ID、中文名、族名，也可给本机字体名。全局指定瘦金、兰亭等 `title_only` 字体只覆盖标题。缺少标题或明确指定给其它层级时，API 抛出 `ValueError` 并指出限制。
- 根据本机 OpenType 字体元数据和 `cmap` 按栈顺序逐文字簇解析，再试思源宋体的栈。记录实际字体、替代字符和最终缺字。扩展字库上正文前须实排，`box_risk` 条目即使有字形也需核对方框。

## Python 接口

从仓库根目录运行：

```python
import json
from scripts.font_match import match_fonts, render_runs, scan_fonts

inventory = scan_fonts()
decision = match_fonts(
    texts={"title": "春日", "body": "图鉴正文", "label": "01 · 中文"},
    title_px=80,
    image_category="photo",
    min_px={"body": 18, "label": 12},
    inventory=inventory,
)
print(json.dumps(decision, ensure_ascii=False, indent=2))
label_runs = render_runs(decision, "label", inventory=inventory)
```

- `image` 接受路径、文件对象、图片字节或 Pillow 图片。`image_category` 接受 `photo`、`modern`、`illustration`、`paper` 和 `unknown`。`description` 可补充类别或请求弱对比。`weak=True/False` 显式覆盖描述。
- `texts`、`sizes_px`、`default_fonts` 和字典形式的 `explicit_font`、`min_px` 都用 `title`、`body`、`label`、`footnote` 为键。模板多个槽位共用一个层级时，可逐槽传入原有字号和字体栈。
- `logical.levels` 给出命中的来源、字体组、ID、请求族名、有序字体栈、文本、`ratio`、`nominal_px`、`size_px`、`min_px`、`clamped`、`weight` 和 `line_height`。`logical.content` 记录自动匹配的依据。
- `resolved[level]` 给出实际使用的首选族名 `family`、候选实际族、`coverage`、`fallbacks`、`missing`、`box_risk`、`warnings` 和 `runs`。覆盖率按文字簇计，换行、制表等控制符单独记录。每段有 Python 字符偏移 `[start, end)`、原文、实际族、`face_id`、实际字重及 `primary`、`fallback`、`missing` 或 `control` 状态。缺字段的族名为空。`cmap` 能确认映射及变体选择符覆盖，连写、字形视觉质量和实际宽度交由渲染或实排确认。
- `scan_fonts(font_dirs=())` 扫描系统及用户字体目录，可传入额外目录。默认调用使用进程缓存，变更字体后可重新扫描并传入新库存。`render_runs` 用同一份库存给每段补 `path` 和 `index`。决策 JSON 省略绝对路径。跨机器比较用 `logical`，`resolved` 和顶层 `warnings` 反映交付机器的字体环境。
- 图片排版用 `render_runs` 提供的 `path`、`index`、`weight` 测量和渲染。`weight_range` 有值时，将返回的字重用于可变字体的 `wght` 轴。现有 SVG 槽位可用 `default_fonts` 带入模板字体栈。只改字体族时读 `resolved[level].family`。同一槽里有多个实际族时，可按 `runs` 分段或保留 CSS 栈让渲染器继续回退。

## 输出

固定 3 行：

```text
版式：纵向诗式
配色：米白 + 墨蓝（#1E4E63）
字体：思源宋体 → Noto Serif SC / 等宽 Consolas
```

只要用户不点名，色卡和字体都不问；默认取图配色、按图片类型选宋或黑。
