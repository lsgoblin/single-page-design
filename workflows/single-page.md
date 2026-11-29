# 单页 PPT-layout 模式

用现成模板、新文案和参考图做一页新的可编辑 PPTX。参考图决定构图和留白，模板或指定样张提供视觉语言；已有 PPTX 可作为样式参考，不作为编辑或导入对象。展厅仅用于浏览、筛选、选择和预览；导出只走单页 CLI。

## 开工输入

按 [SKILL.md 的输入契约](../SKILL.md#ppt-流程边界) 核对**可用的结构参考、模板来源和实际上页的文案**。已选注册模板可提供结构参考，也可在用户授权后从库中选。颜色、字体可选覆盖；缺项一次问齐，若仍缺则暂停。设计描述可独立产生设计建议，但不能代替文案、模板或结构参考。

| 场景 | 处理方式 |
| --- | --- |
| 参考图、模板来源和文案齐全 | 直接开工，不再确认配色或字体。 |
| 只有竖版海报参考图（T2） | 保留该图作为构图参考，同一条消息请用户给文案及模板来源；也可请用户授权从已注册版式中代选。选定支持 16:9 的版式再重排，不拉伸或直接裁成横版。 |
| 一张指定的 PPTX 模板页 + 新文案，且要求沿用该页构图（T3） | 若该页可查看，用该页的渲染或截图读构图，同时取字体和配色。只另做一页，不改原文件。若页面未指定或无法查看，把「页码或可查看的截图」随其他缺项一次问齐。 |
| 只给主题（T4） | 可给设计建议；同一条消息请补结构参考或模板选择以及实际上页的文案，不把主题当成文案。 |

例（已给参考图，缺模板和文案）：「参考图已收到。请补上要放在页上的文案，以及想参考的模板（版式 ID、PPTX 页或风格样张）；也可以让我从库中代选。」

## 五步制作

输入齐全后直接开始。没有任务级规格、锁定文件、角色交接或分阶段审批；初始化时复制的版式级 `templates/design_spec.md` 是模板原有的结构说明，继续保留。

1. **读图定结构**：开工输入齐全后，从参考图确定分区、层级和留白。
2. **选/配版式**：从 [单页版式索引](../templates/page_layouts/page_layouts_index.json) 选一个合适的版式，读取其规格和样张。在包外建立工作区。
3. **排字上色**：修改工作区的完整页面 SVG，替换所有 `{{…}}` 文案。保留原生文本槽和画布；图片、图标放在工作区并相对引用。自动流程使用下方 `compose`；手工流程仍可按 [配色说明](../references/color_palettes/README.md) 单独选色。导出前检查文字溢出、缺字、意外遮挡及图片裁切。
4. **导出**：运行单页 CLI，输出一页原生可编辑 PPTX 和同名 PNG 源预览。没有可用渲染器、占位符未替换或图片越界时，报错退出，不发布不完整的一对文件。依版式有意超出画布的图片，应使用裁切区域把可见范围限制在画面内。
5. **对照参考图核对**：检查成品的内容、分区、层级和留白，交付 PPTX、PNG 及版式／配色／字体说明（含实际替代或回退）。PNG 是源 SVG 渲染，不是 PowerPoint 截图；能打开 PowerPoint 时也检查实际渲染。发现问题则回到排字上色调整，不重启确认流程。

## 命令

在技能包根目录运行。以下路径必须位于包外，且初始化目录不能已存在。安装依赖见 [工具说明](../scripts/README.md)。

```text
python scripts/single_page.py list
python scripts/single_page.py init single_big_number <包外工作区>
python scripts/single_page.py export <包外工作区> -o <包外路径>/page.pptx
```

导出只接受一个写完的 SVG；`--force` 允许覆盖已有 PPTX 与 PNG。保留当前 SVG 和本地素材，以便修改后重导。

## 从设计输入生成整页

`compose` 从已注册模板制作一页，再调用同一个 `export`。把以下内容保存为 `request.json`：

```json
{
  "template": "single_big_number",
  "description": "温暖复古的编辑感",
  "copy": {"METRIC": "28", "CAPTION": "实际发布数量"},
  "explicit": {"palette": "P07"}
}
```

```text
python scripts/single_page.py compose request.json <包外新目录>
```

- `template` 是注册 ID；若用户允许代选，省略它并设 `allow_template_selection: true`，只在已审核模板内按完整文案槽匹配。显式 ID 优先，不换卡、不换模板。
- `copy` 按 SVG 的 `{{SLOT}}` 键提供短单行文案，缺项或超出固定槽时停止。转盘模板还需 `ARC_TITLE`：六个大写拉丁字母，保留现有六个原生字框。不要从 `description` 填造文案。
- `image` 是可选的可读参考图，为版式判断和设计决策提供证据，默认不放到页上。用 `pictures` 按 SVG 的图片元素 ID 显式替换图片；路径相对请求文件。结构性纸层不自动替换。未替换的样例素材会列在记录中，不视为用户原图。
- `arc_perspective_cards` 与 `city_wheel` 的 `compose` 要求用 `pictures` 提供全部图片槽的自有或已授权图片。可交付源工作区只包含这些替换图片，版式库中的内部样张素材留在参考库中。
- `explicit.palette` 或 `explicit.colors` 锁定色卡或 HEX；`explicit.font` 锁定字族或字阶映射。自动配色遵循 `显式 > 图片 > 描述 > 默认`；没有配色输入时沿用模板。照片和渐变封面的部分原有文字色保留，以免改变叠图和渐隐效果。
- 输出包含一页 `page.pptx`、同源 `page.png`、可重编的 `source/` 和带版式理由、配色、实际字体回退与原生对象清单的 `decision.json`。输出目录不得已存在；不合规或渲染失败不会发布整包。PNG 是源 SVG 渲染；PowerPoint 到另一台机器可能使用替代字体。

自动范围：原五个基准 `arc_perspective_cards`、`city_wheel`、`image_fade_profile`、`torn_paper_diagonal`、`type_foreground_cover`，以及 `single_big_number`。其余注册模板仍使用 `init` 后手工排页并 `export`。
