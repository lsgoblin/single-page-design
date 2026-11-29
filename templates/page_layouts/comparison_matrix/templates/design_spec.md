---
layout_id: comparison_matrix
kind: layout
layout_scope: page
category: comparison
summary: 矩阵逐行对齐比较维度，突出不同选项间的同项差异。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [comparison]
placeholders:
  01_comparison: ["{{TITLE}}","{{COL_0}}","{{COL_1}}","{{COL_2}}","{{COL_3}}","{{CELL_0_0}}","{{CELL_0_1}}","{{CELL_0_2}}","{{CELL_0_3}}","{{CELL_1_0}}","{{CELL_1_1}}","{{CELL_1_2}}","{{CELL_1_3}}","{{CELL_2_0}}","{{CELL_2_1}}","{{CELL_2_2}}","{{CELL_2_3}}","{{CELL_3_0}}","{{CELL_3_1}}","{{CELL_3_2}}","{{CELL_3_3}}"]
---

# 功能对比矩阵

## IV. Signature Design Elements

- 矩阵先扫列标题，再按同一行比较。左列为维度，右侧三列为方案；单元格建议不超过 15 个拉丁字符。
- 网格为原生矢量；文字分格独立编辑，不链接工作簿。
- 参考结构：06_对比/01_功能对比表.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#E9F1F6 / #182A45 / #455976 / #3B56C2 / #C8D7E7 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_comparison.svg | comparison_matrix_master / comparison_matrix_main | TITLE、COL_0、COL_1、COL_2、COL_3、CELL_0_0、CELL_0_1、CELL_0_2、CELL_0_3、CELL_1_0、CELL_1_1、CELL_1_2、CELL_1_3、CELL_2_0、CELL_2_1、CELL_2_2、CELL_2_3、CELL_3_0、CELL_3_1、CELL_3_2、CELL_3_3 |
