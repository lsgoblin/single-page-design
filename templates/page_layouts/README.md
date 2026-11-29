# 单页版式库

从 [page_layouts_index.json](page_layouts_index.json) 发现可用版式；`template` 指向工作区原型，`reference` 指向样张。样张只供浏览，不写入交付。

每个版式包包含 `templates/design_spec.md`、一个完整页面 SVG，以及按需携带的 `images/` 和 `icons/`。规格保留布局 ID、单页范围、画布和占位符说明。应用时用 `single_page.py init` 复制到技能包外，只修改副本，再导出新页。详细步骤见 [单页工作流](../../workflows/single-page.md)。
