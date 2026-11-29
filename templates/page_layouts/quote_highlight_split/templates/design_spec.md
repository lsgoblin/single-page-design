---
layout_id: quote_highlight_split
kind: layout
layout_scope: page
category: quote
summary: 两行超大口号配首行高亮块，右下用原创几何构成平衡画面。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [quote]
placeholders:
  01_quote: ["{{KEY_LINE}}","{{FINAL_LINE}}","{{ATTRIBUTION}}"]
---

# 强调色大字金句

## IV. Signature Design Elements

- 适合短口号：第一行置于强调块上、第二行与其左对齐。每行建议不超过 16 个拉丁字符，不让文字进入右侧图形区。
- 参考结构：04_金句/03_手写大字页.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#FFF9EA / #292518 / #5D5234 / #F3CD56 / #E9DAB0 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_quote.svg | quote_highlight_split_master / quote_highlight_split_main | KEY_LINE、FINAL_LINE、ATTRIBUTION |
