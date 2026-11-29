---
layout_id: toc_quadrants
kind: layout
layout_scope: page
category: toc
summary: 四组编号、主题和说明对齐成 2×2，适合四段并重的叙事。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [toc]
placeholders:
  01_toc: ["{{TITLE}}","{{NUMBER_0}}","{{TOPIC_0}}","{{DETAIL_0}}","{{NUMBER_1}}","{{TOPIC_1}}","{{DETAIL_1}}","{{NUMBER_2}}","{{TOPIC_2}}","{{DETAIL_2}}","{{NUMBER_3}}","{{TOPIC_3}}","{{DETAIL_3}}"]
---

# 四格主题目录

## IV. Signature Design Elements

- 四组在各自区内居中，分隔线只定义阅读区域。主标题独立；主题行建议不超过 23 字符。
- 参考结构：02_目录/01_四宫格目录.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#F5EDE1 / #2B3A55 / #5E6678 / #C8443A / #DDCDB4 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_toc.svg | toc_quadrants_master / toc_quadrants_main | TITLE、NUMBER_0、TOPIC_0、DETAIL_0、NUMBER_1、TOPIC_1、DETAIL_1、NUMBER_2、TOPIC_2、DETAIL_2、NUMBER_3、TOPIC_3、DETAIL_3 |
