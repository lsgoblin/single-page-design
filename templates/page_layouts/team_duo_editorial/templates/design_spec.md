---
layout_id: team_duo_editorial
kind: layout
layout_scope: page
category: team
summary: 两张正方形人像沿对角布置，姓名、岗位和说明贴近自己的肖像。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [team]
placeholders:
  01_team: ["{{TITLE}}","{{NAME_A}}","{{ROLE_A}}","{{BIO_A}}","{{NAME_B}}","{{ROLE_B}}","{{BIO_B}}"]
---

# 双人交错团队卡

## IV. Signature Design Elements

- 左上和右下各一组：第一组图左文右，第二组文左图右。人像槽固定 224×224，使用同尺寸不裁主体的方图；示例插画为原创虚构人物。
- 替图应从模板 images/ 中复制替换对应文件，或更新相对路径。两处说明各一行，建议最多 32 个拉丁字符。
- 参考结构：09_人物团队/02_双人团队卡.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#FFF9EA / #292518 / #5D5234 / #F3CD56 / #E9DAB0 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_team.svg | team_duo_editorial_master / team_duo_editorial_main | TITLE、NAME_A、ROLE_A、BIO_A、NAME_B、ROLE_B、BIO_B |
