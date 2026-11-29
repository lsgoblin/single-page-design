---
layout_id: process_gantt
kind: layout
layout_scope: page
category: process
summary: 左列任务配顶端时间轴，条带在同一尺度上表达先后与重叠。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [process]
placeholders:
  01_process: ["{{TITLE}}","{{TASK_HEADING}}","{{PERIOD_0}}","{{PERIOD_1}}","{{PERIOD_2}}","{{PERIOD_3}}","{{TASK_0}}","{{TASK_1}}","{{TASK_2}}","{{TASK_3}}"]
---

# 甘特进度

## IV. Signature Design Elements

- 左栏任务、上栏时间刻度，下方条长按共同时间单位。替换任务与周期时，同步调整条的 x/width；勿只换文字。
- 该版式为可编辑原生形状组合，不连接项目表。可填四项任务和四个等距时间标签。
- 参考结构：07_流程/01_甘特进度.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#F5EDE1 / #2B3A55 / #5E6678 / #C8443A / #DDCDB4 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_process.svg | process_gantt_master / process_gantt_main | TITLE、TASK_HEADING、PERIOD_0、PERIOD_1、PERIOD_2、PERIOD_3、TASK_0、TASK_1、TASK_2、TASK_3 |
