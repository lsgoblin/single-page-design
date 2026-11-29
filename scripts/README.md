# 单页工具

- `single_page.py list`：列出已注册单页版式和图片风格。
- `single_page.py init <id> <包外工作区>`：复制一个现成单页版式。
- `single_page.py export <包外工作区> -o <包外路径>/page.pptx`：将已排好的 SVG 导出为原生可编辑 PPTX 和源 SVG 的 PNG 预览。
- `single_page.py compose request.json <包外新目录>`：填充注册版式，应用请求中的图片、配色和字体，再导出可编辑单页。[请求示例](../workflows/single-page.md#从设计输入生成整页)
- `gallery.py --session <包外目录>`：浏览、选择和预览资源。
- `render_check.py`：诊断 PNG 渲染器。
- `palette_contract.py --validate`：校验 56 组色卡标签、匹配/角色/关键词规则与输入/决策 schema。
- `attribution_guard.py`：检查上游署名、许可与本包执行门。

从仓库根运行 `python -m pip install -r requirements.txt`。CairoSVG 需要系统 Cairo 库；无可用 Cairo 时，可尝试 `python -m pip install svglib reportlab`，但部分 SVG 效果可能丢失。使用命令见 [单页工作流](../workflows/single-page.md)。
