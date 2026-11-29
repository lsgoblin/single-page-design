# 共用配色资源

用于单页 PPT-layout、图片改造与图片排版的共用配色，共 56 组（P01–P56）、280 个色位。它们与版式、图片风格独立组合，不新增制作模式。

## 发现与读取

从 `templates/color_palettes/color_palettes_index.json` 查看编号与五色组合，再读取选中条目的 `template` 和 `reference`。也可在本机展厅的「配色」页直接浏览与选用。这些索引路径相对技能根目录；`sample.json` 的 `preview` 相对该样张目录。整体预览为同目录的 `overview.svg`。只加载选中的配色详情。

每组 `palette.json` 提供 `id`、`kind: color-palette`、`color_space: sRGB`、`applies_to` 和按原图从左到右排列的五个 `colors`。色位顺序不预设背景、标题等语义角色。每色保存正式采用的 `hex` / `rgb`，以及 `label_hex`、`sampled_hex` / `sampled_rgb`、`method` 和 `note`，便于追溯取值依据。

56 组还各带一个 `tags` 对象：`mood`、`scene`、`lightness`、`contrast`、`temperature`、`saturation`。标签只用于检索，不改变五色顺序、色值或角色含义；词表与初判阈值见 `taxonomy.json`。描述关键词规则见 `keyword_rules.json`，只读 `description`，不读 `copy`。

## 自动配色 CLI

在技能根目录运行（依赖见 `requirements.txt`）：

```text
python scripts/palette_match.py --mode image-layout --text "温暖复古的编辑感" --json -
python scripts/palette_match.py --mode image-layout --palette P07 --json -
python scripts/palette_match.py --mode image-layout --color "#FFFFFF" --color "#222222" --json -
```

- 图像取色用 `--image "参考图.png"`；可加 `--text`，但只在图片距离相同的候选间补充。图片按内容哈希，不记录路径；显式覆盖时不读取图片。
- `--input 请求.json` 接受[输入契约](CONTRACT.md)，不能与其他输入选项并用；其中图片相对请求文件解析。上版文案只放在 `copy`，不参与匹配。
- `--json -` 输出规范决策 JSON；也可用 `--json 路径` 把 JSON 写入已有任务目录。不传 `--json` 时只打印三行说明。结果包含色卡、角色、对比度、前三候选和规则依据。
- 优先级为 `显式 > 图片 > 描述 > 模式默认`。显式优先，而且不能因对比度换卡。无可检索描述标签才走模式默认；只有文案或无输入不触发。至少要有两个可承担背景和强调的原色；例 `--palette P01` 因原色对比度不足而明确失败（退出 1），不创建或改写 JSON。

## 应用

- 图片排版按 `roles` 上色，不改变版式与字阶。正文 ≥4.5:1，大字与强调色块 ≥3:1；强调色若用作普通文字，检查 `usable_as_normal_text`。只可派生中性文字和线条，公式在 `derived`。
- 固定 SVG 可调用 `scripts/palette_svg.py` 的 `recolor_svg(svg_bytes, decision["roles"], bindings)`。例如 `bindings={"bg":{"fill":"background"}, "heading":{"fill":"body_text"}}`（键为已有元素 ID）。只替换指定属性中的原有十六进制颜色，其他字节不变；不改引用、CSS、文案或图层。
- PPT 可以独立生成配色建议；[单页工作流](../../workflows/single-page.md)中的 `compose` 能为审核过的模板应用这些角色。独立配色工具不修改原模板或 PPT 文件。
- 图片改造：将所选色值和用途写入任务提示词，区分主体、背景与文字用色。图像生成可能产生近似色；需要准确 HEX 的文字或色块采用后期排版。严格保留原片时只给外围排版或独立面板用色，未经允许不调整原片肤色、产品色或整片色调。
- 完成后检查实际画面的文字/背景对比与信息区分。配色本身不保证任意组合可读；需要调整颜色时遵循用户要求并记录变化。仅选择配色不改变模板或图片风格，也不触发重做整个作品。

## 来源与例外

本库采用已在 `drafts` 核对的色值，正式数据及预览均已随包保存。原图文件名、SHA-256 和可见署名保存在样张记录中，仅用于溯源，运行不依赖工作目录或原图。

主色值优先取原图 HEX 标注；像素采样是 JPG 解码 RGB 的近似值。P44 第 3 色的原标注重复为 `#E3E2D9`，与粉色色块不符，因此正式采用采样值 `#DEB9C1`；两个值均保留。P18、P41、P46 中的明显标注/像素差异也保留备注。RGB 按屏幕 sRGB 使用，不提供未经色彩管理转换的印刷 CMYK。

## 维护

`python scripts/palette_index.py` 从 56 份定义重算标签倒排、CIELAB D65 / LCh、相对亮度、明度分位和对比度指标。输出可用于查询或诊断，不另存为第二份色卡定义。评分、取色和角色阈值见 [配色自动匹配契约](CONTRACT.md)。

新增配色保留既有编号，使用新 ID；定义置于 `templates/color_palettes/<id>/palette.json`，对应样张和来源说明置于 `references/color_palettes/<id>/`，更新索引和整体预览。新增或调整标签时同步 `taxonomy.json` 与 `palette_tags.schema.json`；校验 HEX/RGB 一致、ID 对应、五色顺序及包内相对引用。任务中的临时配色放在任务工作区，只有用户要求入库时才登记。
