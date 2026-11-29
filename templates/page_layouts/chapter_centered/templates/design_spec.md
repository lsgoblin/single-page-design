---
layout_id: chapter_centered
kind: layout
layout_scope: page
category: chapter
summary: 大编号、章节标题与一行导语在中轴依次排列，一页只承担一次转场。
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

# 居中编号章节

## IV. Signature Design Elements

- 数字、标题与说明沿同一中轴；上下细线框住转场留白。建议两位章节号、24 字符以内标题。
- 参考结构：03_章节/01_编号章节页.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#F5EDE1 / #2B3A55 / #5E6678 / #C8443A / #DDCDB4 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_chapter.svg | chapter_centered_master / chapter_centered_main | NUMBER、TITLE、LEDE |
