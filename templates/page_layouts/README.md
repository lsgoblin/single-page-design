# 单页版式库

从 [page_layouts_index.json](page_layouts_index.json) 发现可用版式；`template` 指向工作区原型，`reference` 指向样张。样张只供浏览，不写入交付。

每个版式包包含 `templates/design_spec.md`、一个完整页面 SVG，以及按需携带的 `images/` 和 `icons/`。规格保留布局 ID、单页范围、画布和占位符说明。应用时用 `single_page.py init` 复制到技能包外，只修改副本，再导出新页。详细步骤见 [单页工作流](../../workflows/single-page.md)。

27 个版式按 Distillation 的规格和预览重建。每套规格标明采用的页码或放映状态，并记录原来的跨页平滑、页内路径、三维相机、音视频等效果。SVG 用独立文字、图形和裁切图片保留对应构图。包内占位图是原创示意素材，可在工作区换成用户图片。来源文件名和相对路径见各套 `sample.json`。

版式原型和占位素材约 1.09 MB，展厅样张及来源记录约 3.84 MB，连同索引和配色标注共 4.95 MB。旧版式及样张约 72.52 MB。按文件原始字节数统计，1 MB = 1,000,000 字节。
