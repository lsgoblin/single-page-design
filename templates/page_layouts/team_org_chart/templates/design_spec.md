---
layout_id: team_org_chart
kind: layout
layout_scope: page
category: team
summary: 从左到右展开负责人、两条职能线及四个分支岗位。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [team]
placeholders:
  01_team: ["{{TITLE}}","{{NAME_0}}","{{ROLE_0}}","{{NAME_1}}","{{ROLE_1}}","{{NAME_2}}","{{ROLE_2}}","{{NAME_3}}","{{ROLE_3}}","{{NAME_4}}","{{ROLE_4}}","{{NAME_5}}","{{ROLE_5}}","{{NAME_6}}","{{ROLE_6}}"]
---

# 横向组织架构

## IV. Signature Design Elements

- 从左至右为负责人、两位负责人和四个职能岗位；矩形和分支线分别原生可编辑，填角色而非整段简介。
- 姓名建议不超过 18 个拉丁字符，职责描述一行以内。
- 参考结构：09_人物团队/01_组织架构.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#E9F1F6 / #182A45 / #455976 / #3B56C2 / #C8D7E7 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_team.svg | team_org_chart_master / team_org_chart_main | TITLE、NAME_0、ROLE_0、NAME_1、ROLE_1、NAME_2、ROLE_2、NAME_3、ROLE_3、NAME_4、ROLE_4、NAME_5、ROLE_5、NAME_6、ROLE_6 |
