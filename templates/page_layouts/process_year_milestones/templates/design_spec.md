---
layout_id: process_year_milestones
kind: layout
layout_scope: page
category: process
summary: 年份标签沿水平时间轴排开，节点要点上下交错。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [process]
placeholders:
  01_process: ["{{TITLE}}","{{DATE_0}}","{{MILESTONE_0}}","{{DETAIL_0}}","{{DATE_1}}","{{MILESTONE_1}}","{{DETAIL_1}}","{{DATE_2}}","{{MILESTONE_2}}","{{DETAIL_2}}","{{DATE_3}}","{{MILESTONE_3}}","{{DETAIL_3}}"]
---

# 年度里程碑

## IV. Signature Design Elements

- 同一水平轴呈现四个时间点，说明交替位于轴线上下。若间距不代表实际时长，应把节点视为事件顺序。
- 参考结构：07_流程/03_年度演进.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#FFF9EA / #292518 / #5D5234 / #F3CD56 / #E9DAB0 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_process.svg | process_year_milestones_master / process_year_milestones_main | TITLE、DATE_0、MILESTONE_0、DETAIL_0、DATE_1、MILESTONE_1、DETAIL_1、DATE_2、MILESTONE_2、DETAIL_2、DATE_3、MILESTONE_3、DETAIL_3 |
