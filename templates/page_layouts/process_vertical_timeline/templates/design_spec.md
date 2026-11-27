---
layout_id: process_vertical_timeline
kind: layout
layout_scope: page
category: process
summary: 中心纵轴串联五个阶段，节点说明左右交替，突出跨屏仍连续的读序。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [process]
placeholders:
  01_process: ["{{TITLE}}","{{STEP_0}}","{{TITLE_0}}","{{DETAIL_0}}","{{STEP_1}}","{{TITLE_1}}","{{DETAIL_1}}","{{STEP_2}}","{{TITLE_2}}","{{DETAIL_2}}","{{STEP_3}}","{{TITLE_3}}","{{DETAIL_3}}","{{STEP_4}}","{{TITLE_4}}","{{DETAIL_4}}"]
---

# 竖向交替时间线

## IV. Signature Design Elements

- 从上至下依次为五个节点，奇数项在左、偶数项在右。说明按左/右锚点填写，不宜跨过轴线或伸出画幅。
- 参考结构：07_流程/02_五步时间线.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#E9F1F6 / #182A45 / #455976 / #3B56C2 / #C8D7E7 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_process.svg | process_vertical_timeline_master / process_vertical_timeline_main | TITLE、STEP_0、TITLE_0、DETAIL_0、STEP_1、TITLE_1、DETAIL_1、STEP_2、TITLE_2、DETAIL_2、STEP_3、TITLE_3、DETAIL_3、STEP_4、TITLE_4、DETAIL_4 |
