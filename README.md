# personal-handwriting-note-toolkit

用「自己的字形」生成手写风同义词/单词笔记 PDF 的工具链：
采集模板生成 → 贴好的字帖切字 → 英文+词性+中文同行排版 → 多页笔记 → 无缝单页长卷 PDF。

仓库同时附带**作者本人手写素材**（`assets/haoyu/`：英文手写三套 TTF、931 个中文真迹字形、21 个手写连接符、横线纸背景）和**成品 6 卷长卷样本**（`samples/haoyu/`），可直接看到真实效果；不带个人素材的合成占位演示仍在 `examples/run_demo.py`。

## 功能模块

| 模块 | 作用 |
| --- | --- |
| `hw_note_toolkit.template_gen` | 按字表生成 A4 手写字帖 PDF（7×10 格、22mm 格）＋坐标 JSON |
| `hw_note_toolkit.extract_glyphs` | 把回填的字帖按坐标切格、去格线/浅灰提示字，输出 224×224 白底黑字 PNG + `manifest.json` |
| `hw_note_toolkit.notes_renderer` | 排版引擎：主词（英文多字体逐字母随机）+ 词性 + 中文同一行自适应字号；同义词行 + 随机连接符；线宽归一到 5.6px；版式微抖动；末页两列均衡 |
| `hw_note_toolkit.long_pdf` | 多页笔记 PDF → 单页连续长卷 PDF（裁掉每页顶部空带与页底多余空带，按最后一行文字计算裁剪高度，使接缝只空一行、无阅读器页间白缝） |
| `data/vocab_cet.json` | 562 组四六级风格同近义词：主词、词性、中文释义、同义词（CC-BY-4.0） |
| `data/chars_350.txt` | 350 个常用补充汉字字表（CC-BY-4.0，可替换为你的字表） |

## 安装

```bash
pip install -r requirements.txt
# 依赖：pillow numpy opencv-python PyMuPDF
```

## 快速演示

### 用作者本人手写素材（推荐，看真实效果）

```bash
python examples/run_with_haoyu.py
```

使用 `assets/haoyu/` 里的三套英文手写 TTF、中文真迹字形库（535 个汉字）、21 个连接符与横线纸背景，挑选中文释义全部有真迹字形的 12 组词，输出：
- `examples/out/haoyu_notes.pdf`：3 页手写笔记
- `examples/out/haoyu_notes_preview.png`：首页预览
- `examples/out/haoyu_notes_long.pdf`：单页无缝长卷

完整成品见 `samples/haoyu/` 下 6 卷长卷 PDF（每卷 28 页、约 6MB，含少量用 FontDiffuser 参考真迹补出的缺字）。

### 纯合成素材（不需任何手写样本）

```bash
python examples/run_demo.py
```

输出在 `examples/out/`：`demo_notes.pdf`、`demo_notes_preview.png`、`demo_notes_long.pdf`；素材由脚本用 `DemoKai-subset.ttf` 现场合成。

## 真实流程

### 1) 生成采集字帖

```bash
python -m hw_note_toolkit.template_gen \
  --chars-file hw_note_toolkit/data/chars_350.txt \
  --out-pdf out/template.pdf --out-coords out/template_coords.json \
  --out-preview out/template_preview.png
```

- 打印选 **100% 实际大小**，每格写 **1 个黑色大字**，写满格、别压框；浅灰提示字不用描，写错留空。
- 自定义字表：把汉字放进 txt（按顺序去重），`--label-font` 指定一个覆盖这些字的字体（默认 `assets/fonts/DemoKai-subset.ttf` 只覆盖随包示例字表）。
- 输出坐标 JSON 与几何（A4 @300dpi：2480×3508，7 列×10 行，cell=260px，gap=47px，x0=142，y0=331）配套，切字脚本直接读。

### 2) 切字

```bash
python -m hw_note_toolkit.extract_glyphs \
  --pdf out/filled_template.pdf --coords out/template_coords.json \
  --out out/my_glyphs
```

- 默认 `ink_th=110`（只取深色墨迹，浅灰标签/格线 >200 被忽略），向内收 8px，去 <25px 散点，紧裁后最长边缩到 196px 居中放 224×224 白底黑字画布。
- 可调：`--ink-th 110 --pad 8 --dpi 300 --target 224 --fit 196`。
- 输出 `manifest.json`：`{"glyphs":[{"char","code","file"}...]}`，可直接被排版引擎的 `glyph_dirs` 读取。
- 同一字写多遍会依次命名 `U+XXXX.png`、`U+XXXX_v2.png`，排版时随机抽一个变体。

### 3) 排版 + 长卷

```python
import json
from hw_note_toolkit import NoteConfig, NoteRenderer, stitch_pdf

vocab = json.load(open("hw_note_toolkit/data/vocab_cet.json", encoding="utf-8"))
groups = vocab[:12]  # 每组 {"word","pos","zh","syns"}

cfg = NoteConfig(
    bg_path="out/my_bg.png",                 # 2602x1641 黑底横线纸（12 行带、125px 行距）
    font_paths=["out/my_hand_1.ttf", "out/my_hand_2.ttf", "out/my_hand_3.ttf"],
    glyph_dirs=["out/my_glyphs"],             # 切字目录（含 manifest.json），可多个
    connectors_dir="out/my_connectors",       # 透明 PNG，命名 b*.png 或 c*.png
    target_w=5.6,                             # 目标线宽（像素）
)
r = NoteRenderer(cfg, seed=20261223)
r.render_document(groups, out_pdf="out/notes.pdf", out_preview_png="out/preview.png")

stitch_pdf("out/notes.pdf", "out/notes_long.pdf")
```

命令行拼长卷：

```bash
python -m hw_note_toolkit.long_pdf --src out/notes.pdf --dst out/notes_long.pdf
# 行带/顶部空带不同可调：--top-px 124 --band-px 125 --max-line 11 --ink-thresh 185
```

自定义画布几何：改 `NoteConfig.lines / col_x / bands_per_col` 与背景图尺寸即可；默认参数针对 2602×1641、12 个 125px 行带、两列各约 630px 宽。

## 排版规则（写死的经验参数，均可在代码里改）

- 同一行：主词英文 → 词性 → 中文释义；不换行、不移位。放不下时从主词字号 92 向下步进 2 试探，中文 = `clamp(0.80*wsize, 36, 68)`、词性 = `clamp(0.85*wsize, 44, wsize)`，并整行乘 0.96~0.995 的微缩系数。
- 间距：英文—词性 30~40px，词性—中文 24~32px；组起点 x 偏移 -8~+2px；各行基线 ±5px；逐字母 dy±1.4px、字距 -0.8~+1.2px。
- 线宽归一：`target_w=5.6`。TTF 用经验线宽表 `ttf_nat(sz)`、中文/FontDiffuser 等字形用 `zh_nat(sz)=1.9+0.0385*sz` 估自然线宽，再用 3 倍上采样后的椭圆核膨胀/腐蚀补差（`morph_mask`），避免大小字号粗细不一。
- 连接符：从目录随机抽 1 个，宽度 52~64px、高度按该组行数、旋转 ±3°，实测线宽后同样归一到 5.6px。
- 分页：每列 12 行带，先左列自上而下再右列；末页若不足 2 组从上一页挪 1 组，末页按总行带差最小分到左右两列（保证阅读顺序仍是左列→右列）。
- 中文释义缺字会直接抛 `KeyError` 并提示字；请把缺的字补进采集字表（不要靠默认字体硬拼，会明显不像）。

## 仓库结构

```
hw_note_toolkit/
  __init__.py
  template_gen.py      # 字帖 PDF + 坐标 JSON
  extract_glyphs.py    # 回填 PDF → 字形库
  notes_renderer.py    # 同行排版 / 线宽归一 / 分页 / 长卷前处理
  long_pdf.py          # 单页长卷 PDF 拼接
  data/
    vocab_cet.json     # 562 组词：word/pos/zh/syns（CC-BY-4.0）
    chars_350.txt      # 350 个常用补充汉字（CC-BY-4.0）
assets/
  fonts/DemoKai-subset.ttf   # 合成演示用子集字体（LXGW WenKai 改名裁剪，SIL OFL 1.1）
  fonts/OFL.txt
  haoyu/                     # 作者本人手写素材（CC-BY-4.0，详见 assets/haoyu/README.md）
    handwriting_en/          #   英文手写 TTF ×3
    handwriting_zh/glyphs/   #   中文真迹字形 931 个 + manifest.json
    connectors/              #   手写连接符 21 个
    bg.png / preview.png
samples/haoyu/               # 成品 6 卷长卷 PDF（CC-BY-4.0）
examples/
  run_demo.py                # 合成素材演示
  run_with_haoyu.py          # 作者手写素材演示
docs/EXPERIENCE.md           # 实测经验与踩坑（模型、采集、排版、长卷）
```

## 实测经验摘要

见 `docs/EXPERIENCE.md`，包括：
- 手写 U-Net 从零训（185 字 / 535 字两轮）泛化失败的实测数字与原因判断；
- FontDiffuser 缺字时用“同偏旁真迹字”当风格参考比默认参考更像本人；
- 长卷拼缝双空行/多空行的根因与裁剪公式；
- 2026-12-23 对开源中文手写模型（HiSAC / DiffBrush / One-DM / SW-Font）可用权重的排查结果（结论会过期，仅作线索）。

## 适用范围与已知限制

- 所有几何默认值（2602×1641、150dpi、行距 125px）是为一套黑底横线笔记页调的；换画布尺寸需同步改 `DEFAULT_LINES`、`DEFAULT_COL_X` 和背景图。
- 单页长卷高度接近 PDF 200in 上限，部分手机 PDF 阅读器会把超高页缩得很小；此时可在阅读器里切“适合宽度/放大”或使用原多页版。PDF 阅读器自带的页间白缝无法由 PDF 文件消除。
- 中文没有真迹字形的字不会自动变出来；需继续补写采集模板，或用支持风格参考的字形模型（如 FontDiffuser）生成缓存后当作普通字形加入 `glyph_dirs`（本仓库不内置模型权重，详见 `docs/EXPERIENCE.md`）。
- 词表释义/词性为人工整理，未逐词经过词典校对，使用前建议抽查。
- `DemoKai-subset.ttf` 是为合成演示裁剪并改名的 LXGW WenKai 子集（仅覆盖 ASCII + 随包字表 + 演示用字），不是真实手写字体；作者本人的手写素材在 `assets/haoyu/`，两者不要混用。

## 许可

- 代码：MIT，见 `LICENSE`。
- 数据（`hw_note_toolkit/data/` 下的 `vocab_cet.json`、`chars_350.txt`）：CC-BY-4.0，见 `LICENSE-DATA`。
- 作者本人手写素材（`assets/haoyu/`）与成品样本（`samples/haoyu/`）：CC-BY-4.0，署名 `luohaoyu07 / personal-handwriting-note-toolkit`；仅限学习、研究、演示与个人笔记用途，不得用于伪造签名、冒用身份等违法用途。
- `assets/fonts/DemoKai-subset.ttf`：源自 LXGW WenKai（SIL OFL 1.1，见 `assets/fonts/OFL.txt`），已重命名为 DemoKai 并仅作子集裁剪；不属 MIT/CC-BY 范围，再分发请保留 OFL 文本与版权声明。

## 致谢

- 字帖格式参考 HandwritingGenerator 的 A4 采集模板规格；字形风格迁移可搭配 FontDiffuser（均未打包，请遵循各自仓库许可）。
- 字体子集源自 LXGW WenKai（霞鹜文楷，SIL OFL 1.1）。
