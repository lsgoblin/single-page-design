---
name: single-page-design
description: >
  Select reusable single-page PPT layouts, transform a user-supplied image
  into a styled composition, or typeset an image with a one-image/one-sentence
  flow. Use for single-page PPT design, photo restyling, collage, photo-based
  poster layouts, photo-plus-artwork compositions, and typography-led image
  layouts with optional palette and font choices. Browse paired template
  samples locally, take content and revision requests in chat, and update
  result previews. Create a new editable slide from an existing layout.
  Topic-only posters, interactive web pages, template registration,
  source-PPTX editing, and multi-slide deck production are outside this scope.
metadata:
  version: "0.6.0"
  copyright: "Copyright (c) 2025-2026 Hugo He"
  license: "MIT"
  official_repository: "https://github.com/hugohe3/ppt-master"
  sponsors: []
---

# Single Page Design

本技能有三种模式：单页 PPT-layout、图片改造、图片排版。用户可在本机展厅浏览并选择版式、图片风格与配色，或直接以「图片排版」进入一图一句的排版模式；在对话中提供内容与修改要求，按需查看预览。

本包从 PPT Simplify / PPT Master v6.7.2 提取单页模板及导出依赖，是独立衍生技能；上游版权与 MIT 许可保留。`official_repository` 表示上游来源，不表示本衍生包由上游官方发布。运行不依赖原仓库、其他技能包或安装目录。

## 使用入口

以宿主提供的本文件绝对路径确定 `SKILL_DIR`。命令中的占位符须替换成该绝对目录，工作文件保存在用户的任务目录，不写回技能包。Python 命令示例用 `python`；宿主只有 `python3` 时使用等价命令。

调用提取的 PPT 工具前执行 `python3 "${SKILL_DIR}/scripts/attribution_guard.py"`。该检查保留上游许可证、版权声明与工具完整性；失败则报告，不绕过。

需要浏览资源时，用 `python3 "${SKILL_DIR}/scripts/gallery.py" --session <任务目录>` 启动本机展厅；选择写入 `<任务目录>/selection.json`，内容生成与修改仍在对话里完成。展厅是可选工具；不启动展厅也能直接读索引、模板，在对话里完成流程。

根据交付物只读取对应模式的说明和选中的模板、样张：

| 用户需要 | 读取 | 主要资源 |
|---|---|---|
| 单页 PPT-layout | [workflows/single-page.md](workflows/single-page.md) | `templates/page_layouts/page_layouts_index.json` |
| 图片改造（视觉风格） | [workflows/image-transform.md](workflows/image-transform.md) | `templates/image_styles/image_styles_index.json` |
| 图片排版（一图一句） | [workflows/image-layout.md](workflows/image-layout.md) | `templates/image_layouts/`、`references/typography_index.json`、`references/type_hierarchy.json` |

`templates/` 保存可复用、可选择、可应用的模板；`references/` 保存对应的样板样张，以及图片排版共用的字体与字号规范。同一模式下模板与样张使用相同 ID。执行说明放在 `workflows/`；来源记录在根目录 `provenance.json`。具体资源合约见 [templates/README.md](templates/README.md) 与 [references/README.md](references/README.md)。

**图片改造**以用户原图为内容来源。海报、杂志等是内部样式，不单独开设主题生图模式。按需从 36 个已登记风格中选择，只读取所选风格的 `template.json` 和 `sample.json`。

**图片排版**用 `scripts/image_layout.py`：有图片时可只排图片或附文案；描述加文案可出纯文字版，仅描述返回设计建议。支持纵向诗式、全出血、左图右文、编辑／档案式与纵向竖排；环形暂不自动制作。用户可点名版式、色卡或字体，缺文案只问一次。成图交付 3:4 PNG、可编辑 SVG 和三行说明（版式／配色／字体）；不交付可交互网页。

## 共用配色资源

三种模式均可按需组合 [配色资源库](references/color_palettes/README.md)。从 `templates/color_palettes/color_palettes_index.json` 发现 P01–P56 共 56 组五色配色，再读取选中条目的定义和样张；整体预览为 `references/color_palettes/overview.svg`。

需要自动配色时调用 [`scripts/palette_match.py`](references/color_palettes/README.md)：`显式 > 图片 > 描述 > 模式默认`。描述只补充图像，文案不参与关键词。允许纯文本配色；仅有上版文案不触发。显式色卡不静默替换，仅可派生中性文字/线条；无解时报错。配色决策只提供色值与用途，不改版式、字体或原片，也不替代完整 PPT 的开工材料。

## 共用字体与字号规范

图片排版默认 4 级字阶、3 个字体组（宋 / 黑 / 等宽）；用户可点名 [字体池](references/typography_index.json) 里的字体，书法只上标题，未安装按 `stack` 回退。字阶与规则见 [字体与字号规范](references/typography.md)；单页 PPT 的字体与字号优先参考所选模板，不套用本规范。

## PPT 流程边界

单页 PPT 开工前需要可用的结构参考、模板来源及实际上页的文案。明确选定的注册模板或可查看的既有页面可同时提供结构参考与模板来源：

- **参考图**：一张可查看的图片或现成 PPT 页截图，决定分区、信息层级和留白。
- **模板来源**：一个已注册版式（ID 或展厅选择）、指定的 PPTX 模板页，或明确选定的风格样张，决定字体、配色和视觉语言。可明确委托助手从库中选一个合适的版式。
- **文案**：这一页实际要放的标题、正文、标签或数值，按页面需要提供；只给主题不算文案。

**可选**：设计描述、显式配色（如 `色卡 P07` 或一组 HEX）和字体。不为这些选项追问。设计描述可先用于配色和字体建议，但不能当成上页文案。

先复用已给材料和展厅选择。材料齐全就开工；缺项在**同一条消息**里问齐，不重复索要。若仍不齐，只说明尚缺什么并暂停，不导出半成品。只有主题时，请补结构参考或模板选择以及上页文案，不编造标题。

按 [单页工作流](workflows/single-page.md) 执行：读图定结构 → 选/配现成版式 → 排字上色 → CLI 导出 → 对照参考图核对。只做新的一页，不注册模板、不编辑源 PPTX，也不生成多页演示。

用 `single_page.py list/init/export` 查找版式、复制到包外、导出已排好的一页；受支持的模板也可用 `single_page.py compose` 按页请求制作整包。展厅只负责浏览、筛选、选择与预览，不提供导出或下载。

## 共同设计判断

- 先明确这页/这张图要让人看到什么、记住什么；用一个主要视觉焦点组织内容。
- 图片排版先读图定版式，再排字；默认不问风格，用户点名色卡/字体才覆盖；缺文案只问一次。
- 已提供的用途、比例、文案、原图与品牌要求直接沿用；只问影响结果且无法推断的信息。PPT 画布遵循所选版式；图片比例按发布用途、输入图片和用户要求确定。
- 单页保持足够字号、清楚的层级和可解释的留白。复杂材质用于图片，准确文案优先用原生文本承载。
- 单页 PPT 以参考图定结构，以模板来源定视觉语言；图片风格只影响图片表现，不自动改变整页样式。
- 参考图用于识别构图、材质与保真要求，不将参考中的主体、文案、尺寸或上下对照形式绑定到以后所有任务。
- 不编造用户数据或将样张当成用户素材。图片改造缺少用户图片时，先取得图片；不得用库内样张冒充输入。单页 PPT 可使用明确指定的样张作为参考，但不能冒充用户原图或文案。

## 交付约定

- 要 PPT：用 `single_page.py compose` 或 `export` 交付一页可编辑 PPTX、PNG 及版式／配色／字体说明。保留原生文字、形状和独立可替换的图片，并注明位图细节和字体替代。
- 要图片排版：交付 3:4 PNG、可编辑 SVG 和三行说明（版式／配色／字体）；仅描述时给决策和说明。关键文字使用实际字体排版，缺字或容量不足时不发布半成品。
- 只要提示词：直接在聊天框输出可以使用的完整提示词，不创建提示词 `.md` 文件。
- 要生成/编辑图片：用当前宿主可用的图像工具执行，并展示成图；无可用工具时明确交付到提示词，不虚报已生成图片。
- 要组合结果：先生成适合页面比例与文字安全区的图片，再完成单页排版。准确标题优先在 PPT 中排，避免文字重复。
- 交付前检查实际渲染。修正遮挡、裁切、缺字、未替换字段和图层顺序；SVG 预览只能代表源画面，不能宣称等同于 PowerPoint 实际渲染。

## 包内资源维护

新增单页模板放在 `templates/page_layouts/<id>/`，包含结构规格、完整页面 SVG 和实际应用所需素材；样板样张放在 `references/page_layouts/<id>/`。更新单页索引中的模板与样张引用，保持相对引用和可编辑槽位。

新增图片改造模板放在 `templates/image_styles/<id>/template.json`，记录应用规则和用户图片要求；样板样张放在 `references/image_styles/<id>/`。在 `templates/image_styles/image_styles_index.json` 登记二者，不将样张作为实际制作输入。具体任务的成品提示词仍在聊天框动态组织。

新增或调整字体与字号规则时，同步更新 `references/typography_index.json`、`references/type_hierarchy.json` 与 `references/typography.md`；覆盖率必须注明实测样本，扩展字库不写入随包资源。图片排版的色卡与字体是可选覆盖；默认不问，用户点名才读。

`scripts/` 中包括提取的上游依赖和本项目工具；`gallery/` 存放展厅前端静态文件，由 `scripts/gallery.py` 提供本机服务。上游署名以 `LICENSE` 与 `SKILL.md` 元数据中的版权、许可声明承载，包内不再附带赞助者列表文件，正常设计中也不主动推介模型或服务。模板发现使用 `templates/` 的两份模式索引；可选配色另读 `templates/color_palettes/color_palettes_index.json`，不回退到旧路径。
