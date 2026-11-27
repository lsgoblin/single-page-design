---
layout_id: chapter_number_plate
kind: layout
layout_scope: page
category: chapter
summary: 深色底托浅纸，独立编号牌横跨纸张边缘，标题与导语置于右栏。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [chapter]
placeholders:
  01_chapter: ["{{NUMBER}}","{{TITLE}}","{{LEDE}}"]
---

# 独立编号牌章节

## IV. Signature Design Elements

- 编号牌跨版但不压到文字，右栏标题建议 20 字符以内；页脚点列为固定装饰，勿当作步骤数。
- 参考结构：03_章节/04_暗色编号章节页.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#182431 / #F5EEE2 / #BAC6D2 / #E4A55E / #425469 / #243647。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_chapter.svg | chapter_number_plate_master / chapter_number_plate_main | NUMBER、TITLE、LEDE |
