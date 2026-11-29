---
layout_id: toc_notebook_spread
kind: layout
layout_scope: page
category: toc
summary: 中央书脊拆分书册两页，左侧列主题、右侧列执行内容。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [toc]
placeholders:
  01_toc: ["{{TITLE}}","{{OPPOSITE}}","{{INDEX_0}}","{{TOPIC_0}}","{{NOTE_0}}","{{INDEX_1}}","{{TOPIC_1}}","{{NOTE_1}}","{{INDEX_2}}","{{TOPIC_2}}","{{NOTE_2}}","{{INDEX_3}}","{{TOPIC_3}}","{{NOTE_3}}"]
---

# 跨页手帐目录

## IV. Signature Design Elements

- 纸页中缝是版心，左右页面各两组。分组标签在上，阅读项目由左右栏目分区而不是一个连续列表。
- 参考结构：02_目录/05_手帐跨页目录.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#E8F1DE / #243F32 / #4B6251 / #A44842 / #A8BE99 / #FAF8EB。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_toc.svg | toc_notebook_spread_master / toc_notebook_spread_main | TITLE、OPPOSITE、INDEX_0、TOPIC_0、NOTE_0、INDEX_1、TOPIC_1、NOTE_1、INDEX_2、TOPIC_2、NOTE_2、INDEX_3、TOPIC_3、NOTE_3 |
