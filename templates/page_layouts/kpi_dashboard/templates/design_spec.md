---
layout_id: kpi_dashboard
kind: layout
layout_scope: page
category: data
summary: KPI 看板：左侧明细表，右侧三个核心指标和一张共享时间轴的趋势图。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [data]
placeholders:
  01_data: ["{{TITLE}}","{{PERIOD}}","{{TABLE_TITLE}}","{{COLUMN_1}}","{{COLUMN_2}}","{{COLUMN_3}}","{{COLUMN_4}}","{{CELL_1_1}}","{{CELL_1_2}}","{{CELL_1_3}}","{{CELL_1_4}}","{{CELL_2_1}}","{{CELL_2_2}}","{{CELL_2_3}}","{{CELL_2_4}}","{{CELL_3_1}}","{{CELL_3_2}}","{{CELL_3_3}}","{{CELL_3_4}}","{{CELL_4_1}}","{{CELL_4_2}}","{{CELL_4_3}}","{{CELL_4_4}}","{{CELL_5_1}}","{{CELL_5_2}}","{{CELL_5_3}}","{{CELL_5_4}}","{{METRIC_1}}","{{MEASURE_1}}","{{METRIC_2}}","{{MEASURE_2}}","{{METRIC_3}}","{{MEASURE_3}}","{{TREND}}","{{ACTUAL}}","{{TARGET}}","{{AXIS_0}}","{{AXIS_1}}","{{AXIS_2}}","{{AXIS_3}}","{{MONTH_1}}","{{MONTH_2}}","{{MONTH_3}}"]
---

# KPI 看板

## IV. Signature Design Elements

- 读序为标题 → 右栏三个核心指标 → 下方趋势与左栏明细。两栏宽度固定，细线表格不与趋势图叠放。
- 明细表、趋势柱和折线均是原生文本和形状，不连接工作簿；换数值应同步修改标签及图形。趋势为单一计量、零基线，柱为实绩、线为目标。
- 明细表建议每个单元格不超过 13 个拉丁字符；指标标签建议不超过 17，数值不超过 8。
- 参考结构：05_数据/03_KPI 看板.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#E9F1F6 / #182A45 / #455976 / #3B56C2 / #C8D7E7 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_data.svg | kpi_dashboard_master / kpi_dashboard_main | TITLE、PERIOD、TABLE_TITLE、COLUMN_1、COLUMN_2、COLUMN_3、COLUMN_4、CELL_1_1、CELL_1_2、CELL_1_3、CELL_1_4、CELL_2_1、CELL_2_2、CELL_2_3、CELL_2_4、CELL_3_1、CELL_3_2、CELL_3_3、CELL_3_4、CELL_4_1、CELL_4_2、CELL_4_3、CELL_4_4、CELL_5_1、CELL_5_2、CELL_5_3、CELL_5_4、METRIC_1、MEASURE_1、METRIC_2、MEASURE_2、METRIC_3、MEASURE_3、TREND、ACTUAL、TARGET、AXIS_0、AXIS_1、AXIS_2、AXIS_3、MONTH_1、MONTH_2、MONTH_3 |
