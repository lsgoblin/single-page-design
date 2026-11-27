---
layout_id: single_big_number
kind: layout
layout_scope: page
category: data
summary: 单一大数字数据页：中央一个可编辑指标、一行说明，两端细线与对角弧线框住留白。
keywords: [data, metric, big-number, editable]
canvas_format: ppt169
canvas_width: 1280
canvas_height: 720
canvas_viewbox: "0 0 1280 720"
source_canvas_width: 1600
source_canvas_height: 900
source_viewbox: "0 0 1600 900"
replication_mode: standard
native_structure_mode: structured
page_count: 1
page_types: [data]
placeholders:
  01_data: ["{{METRIC}}", "{{CAPTION}}"]
---

# 单一大数字 — Layout Design Specification

## IV. Signature Design Elements

- 只呈现一个指标和一行说明，均沿画布中轴居中。指标基线在 y=405，说明基线在 y=486；大数字承担视觉焦点，说明补充口径或时间。不加图表、页眉或图片。
- 上下边线距离画布边缘约 5%；短弧分布在右上、左下，中央留白贯通。底色、边线与弧线都是矢量形状，无外部图片依赖。
- 默认以 FieldNotes 第 6 页为视觉来源：近似纸底 `#F5EDE1`、指标及边线 `#2B3A55`、说明 `#5E6678`、弧线 `#C8443A`；仅取色彩与字体角色，不移植图表或方格纹理。样张显式以 Georgia 和 Courier New 替代本机未安装的 DM Serif Display 和 Courier Prime，不依赖应用自动回退。
- 替换指标和说明时各保持一行，指标建议不超过 7 个字形（含逗号），说明建议不超过 46 个等宽拉丁字符。更长内容先缩短文案；换字体或使用其他文字系统后须重新测量并渲染核对。换色只更新底色、指标/边线、说明和弧线，不移动分区。

## V. Page Roster

| SVG | Master | Layout / Picker | Content Shape | Slot Behavior |
|---|---|---|---|---|
| `01_data.svg` | `single_big_number_master` | `single_big_number_main` / 单一大数字 | 居中指标 + 单行说明 | `METRIC` 框 `(140,200,1000,240)`，`CAPTION` 框 `(140,445,1000,62)`，各自居中、独立可编辑 |
