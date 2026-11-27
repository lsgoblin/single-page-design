---
layout_id: quote_centered
kind: layout
layout_scope: page
category: quote
summary: 居中多行引文、分隔线与署名，适合需要来源的长句。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [quote]
placeholders:
  01_quote: ["{{MARK}}","{{QUOTE_LINE_1}}","{{QUOTE_LINE_2}}","{{ATTRIBUTION}}"]
---

# 居中署名引言

## IV. Signature Design Elements

- 引文行拆成两个对齐字段，保持中轴；署名在分隔线下面，不与引文抢占视觉。每行建议不超过 35 个拉丁字符。
- 参考结构：04_金句/01_极简引言页.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#F5EDE1 / #2B3A55 / #5E6678 / #C8443A / #DDCDB4 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_quote.svg | quote_centered_master / quote_centered_main | MARK、QUOTE_LINE_1、QUOTE_LINE_2、ATTRIBUTION |
