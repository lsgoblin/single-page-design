---
layout_id: four_metric_rings
kind: layout
layout_scope: page
category: data
summary: 四环指标：四枚圆环在两列两行中独立编码百分比，外侧图形、内侧注解。
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [data]
placeholders:
  01_data: ["{{TITLE}}","{{VALUE_1}}","{{LABEL_1}}","{{NOTE_1}}","{{VALUE_2}}","{{LABEL_2}}","{{NOTE_2}}","{{VALUE_3}}","{{LABEL_3}}","{{NOTE_3}}","{{VALUE_4}}","{{LABEL_4}}","{{NOTE_4}}"]
---

# 四环指标

## IV. Signature Design Elements

- 标题居中。四个指标两行两列、左右镜像，标签和注解保留朝内的对齐方向。
- 百分比为各自独立的 0–100% 指标，不加总。修改数值时，将对应进度路径的终点沿半径 52 的轨道移动到 12 点起顺时针 3.6° × 百分点；过半切换大弧标志。0% 隐藏进度弧，100% 改用完整描边圆。
- 四个进度弧用原生可编辑路径，不连接表格；同时替换数字、注解和弧长。标签建议不超过 19 个拉丁字符，注解不超过 22。
- 参考结构：05_数据/02_四环百分比.jpg。几何与样张为独立重绘，未分发参考图。
- 色彩依次为底色、主字、辅字、强调、分隔、纸面：#F5EDE1 / #2B3A55 / #5E6678 / #C8443A / #DDCDB4 / #FFFFFF。替换对应语义色，不移动分区。
- 各字段为单行原生文字；需要更长文案时拆到已有说明行或缩短。固定装饰不是内容槽。

## V. Page Roster

| SVG | Master / Layout | 内容槽 |
| --- | --- | --- |
| 01_data.svg | four_metric_rings_master / four_metric_rings_main | TITLE、VALUE_1、LABEL_1、NOTE_1、VALUE_2、LABEL_2、NOTE_2、VALUE_3、LABEL_3、NOTE_3、VALUE_4、LABEL_4、NOTE_4 |
