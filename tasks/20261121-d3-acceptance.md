# D3 · 27 个版式验收

- 收尾日期：2026-11-22（Asia/Shanghai）。九类各 3 个；6 个原有版式复验，21 个新增版式验收。每版均通过替换文案与色板验证；带图片槽的版式同时验证换图或纸层换色。
- 每个替换版经 CLI 产出 1 页 PPTX 与 PNG；最大 PPTX 为弧形目录的 4,503,679 字节。实际打开 PowerPoint 渲染，复核主体、文字边界和有意遮挡；表内文字数含组内原生文本，不计零宽占位符。数值、图例或评级点变化同步反映到原生形状上；不宣称连接数据表。
- 弧形目录与前景穿插封面先对复验工作区内的图片副本降尺寸，再导出至 5 MB 以内；没有改动库内素材。转盘和弧形目录验收的是静态单页结构，不包含历史样张的 Morph、三维相机或倒影。
- `python -X utf8 -m pytest -q`：22 项通过，包括九类计数、模板文件和样张一致性、展厅 27 张 PNG 可达、CLI 全库初始化及导出冒烟。

证据根目录：`D:/test/single-page-1121-d3/`。六个旧版的相对路径为 `closing/<版式 ID>/variant/`；21 个新增版式为 `<版式 ID>/variant/`（同级 `main/` 保留默认样张）。目录内有 `input/`、`cli.log`、`page.pptx`、`page.png`、`page-powerpoint.png`、`checks.json`。原样/替换样对照联系表位于 `closing/contact-{1,2,3}-{main,variant}.png`。

| 类别 | 版式 ID | 替换版文案及实质变化（节选） | 原生文字数 | 结果 |
| --- | --- | --- | ---: | --- |
| 封面 | `type_foreground_cover` | WILD；深绿/暖白；整页背景与透明前景成对换为河谷 | 2 | 通过 |
| 封面 | `cover_serif_frame` | A Place | 4 | 通过 |
| 封面 | `cover_geometric_offset` | A better visit | 4 | 通过 |
| 目录 | `arc_perspective_cards` | RIVER ROUTES；深紫/淡粉；换整页背景、五张图卡和徽标 | 5 | 通过 |
| 目录 | `toc_quadrants` | Inside the proposal | 13 | 通过 |
| 目录 | `toc_notebook_spread` | Program map | 14 | 通过 |
| 章节 | `chapter_centered` | The final review | 3 | 通过 |
| 章节 | `chapter_left_index` | After | 5 | 通过 |
| 章节 | `chapter_number_plate` | The decision | 3 | 通过 |
| 金句 | `quote_centered` | Good records make room | 4 | 通过 |
| 金句 | `quote_highlight_split` | Leave room | 3 | 通过 |
| 金句 | `quote_notebook_note` | “Notice what visitors | 5 | 通过 |
| 数据 | `single_big_number` | 96,480；深绿/浅绿；96,480 与新说明 | 2 | 通过 |
| 数据 | `four_metric_rings` | Participation by channel；82%／31%／63%／47%，同步换弧长 | 13 | 通过 |
| 数据 | `kpi_dashboard` | Reading program pulse；26,900／100%／+8%，同步换明细、柱和目标线 | 43 | 通过 |
| 对比 | `comparison_matrix` | Delivery options | 21 | 通过 |
| 对比 | `comparison_two_lanes` | Two ways to see the collection | 9 | 通过 |
| 对比 | `comparison_swot` | Community events: SWOT | 17 | 通过 |
| 流程 | `process_gantt` | Preparing the public tour；换任务、日期及甘特条 | 10 | 通过 |
| 流程 | `process_vertical_timeline` | From invitation to arrival | 16 | 通过 |
| 流程 | `process_year_milestones` | How the service changed；换年份与四个里程碑 | 13 | 通过 |
| 图文 | `city_wheel` | 伦敦；深蓝/奶白；巴黎换伦敦，弧字改 LONDON | 17 | 通过 |
| 图文 | `image_fade_profile` | RIVER TERRACES；深绿/浅绿；城市图换河谷图，改四组图文 | 19 | 通过 |
| 图文 | `torn_paper_diagonal` | CITY AT DUSK；蓝灰/浅纸色；河谷换城市，纸层保持裁边并换色 | 3 | 通过 |
| 人物团队 | `team_org_chart` | Who runs the program | 15 | 通过 |
| 人物团队 | `team_duo_editorial` | Meet the program leads；换两位示例人物、姓名和岗位 | 7 | 通过 |
| 人物团队 | `team_review_grid` | What visitors noticed；换姓名、评价和评级点 | 16 | 通过 |
