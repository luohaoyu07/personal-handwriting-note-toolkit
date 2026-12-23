# 作者本人手写素材（assets/haoyu）

本目录是仓库作者（GitHub: `luohaoyu07`）本人的手写样本，用于让读者直接看到“用自己的字写笔记”的真实效果，也可作为工具链的示例输入。

| 路径 | 内容 | 说明 |
| --- | --- | --- |
| `handwriting_en/HaoyuHand*.ttf` | 英文手写三套 TTF（v1 / v2 / v3） | 从作者手写字母表模板切字重建，三个文件是同一书写者不同遍的字母变体，排版时逐字母随机抽一套 |
| `handwriting_zh/glyphs/U+*.png` + `manifest.json` | 中文真迹字形库 | 931 个 224×224 白底黑字字形（641 个不同字符：535 个汉字 + 标点/英文/数字/符号），由作者按采集模板手写后切格得到；同一字有多遍时为 `U+XXXX.png`、`U+XXXX_v2.png` |
| `connectors/b01~b21.png` | 21 个手写连接符（透明 PNG） | 作者手写的分组括号/连接符号，排版时随机选用并拉伸旋转 |
| `bg.png` | 黑底横线纸背景 2602×1641 | 已清理底部白条，与 `hw_note_toolkit` 默认几何（12 条行带、125px 行距、两列）配套 |
| `preview.png` | 卷 1 首页预览 | 成品效果缩略图 |

用法：

```bash
python examples/run_with_haoyu.py
# 输出 examples/out/haoyu_notes.pdf、haoyu_notes_long.pdf、haoyu_notes_preview.png
```

脚本只会挑选中文释义全部能由真迹字形覆盖的词组，画面里不掺生成字。

完整 6 卷成品长卷 PDF 见仓库 `samples/haoyu/`（每卷 28 页内容无缝拼成单页，约 6MB）。

## 使用许可与边界

- 本目录手写素材与 `samples/haoyu/` 成品由作者本人提供，随本仓库以 **CC BY 4.0** 授权，可自由用于学习、研究、演示与个人笔记。
- **不得**用于伪造签名、冒用身份、制作虚假信件/凭证等违法用途。
- 这些素材是作者个人的字形与笔迹样本，不代表任何机构；按 CC BY 署名时请标注 `luohaoyu07 / personal-handwriting-note-toolkit`。
