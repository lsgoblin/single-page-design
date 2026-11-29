# Single Page Design

`single-page-design` 是独立技能：用参考图和现成模板做一页可编辑 PPTX，也支持图片改造和图文排版。首次使用读 [SKILL.md](SKILL.md)，按任务只打开对应流程。

| 模式 | 准备什么 | 交付 / 唯一工作流 |
| --- | --- | --- |
| 单页 PPT-layout | 结构参考、模板来源、上页文案；已选模板可提供结构参考，可选配色与字体 | 一页可编辑 PPTX、PNG 和版式／配色／字体说明；[单页工作流](workflows/single-page.md) |
| 图片改造 | 用户原图；可指定风格、用途和修改边界 | 按原图制作改造结果；[图片改造工作流](workflows/image-transform.md) |
| 图片排版 | 一张图（可附文案），或画面描述加文案；仅描述可做设计建议 | 3:4 PNG、可编辑 SVG 和三行说明；[图片排版工作流](workflows/image-layout.md) |

配色可由图、描述或显式色卡自动匹配。完整单页 PPT 还需要结构参考、模板来源与实际上页的文案；明确选好模板时可直接使用它的结构，不用额外上传图片。不注册模板、不编辑源 PPTX、不生成多页演示。图片模式不制作可交互网页。

受支持的模板可以用 `python scripts/single_page.py compose request.json <包外新目录>` 生成 PPTX、同源 PNG、可修改的 SVG 源工作区和决策记录；模板范围与请求示例见[单页工作流](workflows/single-page.md#从设计输入生成整页)。

图片排版可用 `python scripts/image_layout.py input.json --output-dir <新目录>`。模板、文案字段和焦点框见[图片排版工作流](workflows/image-layout.md)。

只做配色决策时，无需先有图：`python scripts/palette_match.py --mode image-layout --text "温暖复古" --json -`。参数、失败行为与上色约定见 [共用配色说明](references/color_palettes/README.md)。

## 安装

将目录放入 DSH 用户级技能目录 `~/.dsh/skills/single-page-design/` 或项目级目录 `.dsh/skills/single-page-design/`；也可使用技能根目录 `~/.agents/skills/` 或 `.agents/skills/`。入口是 `SKILL.md`，不需要构建。

Windows 可链接本地副本：

```bat
mklink /J "%USERPROFILE%\.dsh\skills\single-page-design" "<本包绝对路径>"
```

macOS / Linux：

```bash
ln -s "<本包绝对路径>" ~/.dsh/skills/single-page-design
```

从技能包根目录运行 `python -m pip install -r requirements.txt`。渲染器与其他工具见 [工具说明](scripts/README.md)。发布技能时不复制 Git 元数据、项目台账 `tasks/`、测试或下列本机目录。

## 展厅与导出

`python scripts/gallery.py --session <包外任务目录>` 启动可选的本机展厅。展厅只负责浏览、筛选、选用和预览；选用写入 `selection.json`。可追加 `--workspace <包外作品目录>` 预览已排好的单页。反馈和内容修改在对话中完成。

**单页的唯一导出入口是 `single_page.py export`，不依赖展厅，也不设分阶段审批。** `page.png` 是源 SVG 的预览，不是 PowerPoint 截图；交付前按单页工作流检查实际版面。

## 资源

- [版式库](templates/page_layouts/README.md)：九类各 3 个，共 27 个单页版式。原型在 `templates/page_layouts/`，样张在 `references/page_layouts/`。历史三维或多状态样张不改变单页交付范围。
- [模板索引与契约](templates/README.md)：还包含 36 个图片改造风格和共用配色的发现入口；样张只作参考，不替代用户素材或文案。
- [样张及来源](references/README.md)：包括配色和字体资料。可直接查看 [56 组色卡](references/color_palettes/overview.svg) 和 [字体与字号规范](references/typography.md)。

## 本地输入与工作目录

`drafts/` 按加工阶段分四类，不是任务工作区：

| 目录 | 内容 |
| --- | --- |
| `01-版式制作/` | 版式参考图库、拆图和试排中间件 |
| `02-图片风格/` | 风格样张候选和原始提示词 |
| `03-配色提取/` | 色卡采样、核对记录 |
| `04-效果实验/` | 未入库的动效与排版探索 |

`reference-drafts/` 保存原始素材与历史设计笔记，`output/` 保存本机输出。这些目录由 Git 忽略，不随技能包发布；正式作品工作区与 CLI 输出须在包外。

上游来源和许可见 [provenance.json](provenance.json) 与 [LICENSE](LICENSE)。发布示例素材前按对应样张的来源及授权说明核对。
