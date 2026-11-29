---
layout_id: team_review_grid
kind: layout
layout_scope: page
category: team
summary: 五条署名短评用上三下二的栅格呈现，评级点只作一层提示。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [team]
placeholders:
  01_team: ["{{TITLE}}","{{NAME_0}}","{{QUOTE_A_0}}","{{QUOTE_B_0}}","{{NAME_1}}","{{QUOTE_A_1}}","{{QUOTE_B_1}}","{{NAME_2}}","{{QUOTE_A_2}}","{{QUOTE_B_2}}","{{NAME_3}}","{{QUOTE_A_3}}","{{QUOTE_B_3}}","{{NAME_4}}","{{QUOTE_A_4}}","{{QUOTE_B_4}}"]
---

# 人物评价组

## IV. Signature Design Elements

- 每条评价含等级点、署名和两行原话。五点为离散等级，换分值须同时修改相应点的填充，不以颜色区分不同类别。
- 最近一次演示为虚构评价，使用时换成经授权的采访原话。
- 参考结构：09_人物团队/05_评价页.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#182431 / #F5EEE2 / #BAC6D2 / #E4A55E / #425469 / #243647。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_team.svg | team_review_grid_master / team_review_grid_main | TITLE、NAME_0、QUOTE_A_0、QUOTE_B_0、NAME_1、QUOTE_A_1、QUOTE_B_1、NAME_2、QUOTE_A_2、QUOTE_B_2、NAME_3、QUOTE_A_3、QUOTE_B_3、NAME_4、QUOTE_A_4、QUOTE_B_4 |
