# -*- coding: utf-8 -*-
"""生成 A4 手写采集字帖 PDF + 坐标 JSON。

每格 1 个汉字，左上角印浅灰提示字与 U+ 码；坐标 JSON 与 tuple_gen 配套，
可直接交给 extract_glyphs.py 切字。

用法（默认使用包内 350 个常用汉字示例字表）：
  python -m hw_note_toolkit.template_gen \
      --chars-file hw_note_toolkit/data/chars_350.txt \
      --out-pdf output/template.pdf --out-coords output/template_coords.json
"""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PKG_DIR = Path(__file__).resolve().parent
REPO_ROOT = PKG_DIR.parent
DEFAULT_LABEL_FONT = REPO_ROOT / "assets" / "fonts" / "DemoKai-subset.ttf"
DEFAULT_CHARS = PKG_DIR / "data" / "chars_350.txt"

# 与官方 HandwritingGenerator 模板同规格（A4 @300dpi 像素坐标）
PAGE_W, PAGE_H = 2480, 3508
COLS, ROWS = 7, 10
CELL, GAP = 260, 47
X0, Y0 = 142, 331


def load_chars(path):
    """读取字表文件：所有 CJK 字符按出现顺序去重。"""
    text = Path(path).read_text(encoding="utf-8")
    out = []
    seen = set()
    for ch in text:
        if 0x4E00 <= ord(ch) <= 0x9FFF and ch not in seen:
            out.append(ch)
            seen.add(ch)
    return out


def _font(path, size):
    return ImageFont.truetype(str(path), size)


def build_template(chars, out_pdf, out_coords, out_preview=None,
                   label_font=DEFAULT_LABEL_FONT, title="手写采集字帖",
                   cols=COLS, rows=ROWS, cell=CELL, gap=GAP, x0=X0, y0=Y0,
                   page_size=(PAGE_W, PAGE_H), dpi=300):
    """渲染字帖 PDF 并写出坐标 JSON；返回坐标 dict。

    chars: 字符列表（CJK 优先），每个字符占一格，每格 1 遍。
    label_font: 印提示小字的中文字体；默认包内子集字体仅覆盖示例字表，
                自定义字表请传系统/自带中文字体（如 --label-font simkai.ttf）。
    """
    chars = [c for c in chars if c.strip()]
    if not chars:
        raise ValueError("chars is empty")
    w_page, h_page = page_size
    step = cell + gap
    per_page = cols * rows
    f_title = _font(label_font, 48)
    f_note = _font(label_font, 28)
    f_char = _font(label_font, 46)
    f_code = _font(label_font, 22)
    n_pages = (len(chars) + per_page - 1) // per_page
    pages, coords = [], {"dpi": dpi, "cols": cols, "rows": rows,
                         "cell_px": cell, "gap_px": gap, "pages": []}
    for pi in range(n_pages):
        page = Image.new("RGB", (w_page, h_page), (255, 255, 255))
        d = ImageDraw.Draw(page)
        d.text((x0, 96), f"{title} · 第 {pi + 1}/{n_pages} 页 · 每字写 1 遍",
               font=f_title, fill=(35, 35, 35))
        d.text((x0, 178),
               "每格用黑笔写一个大字，写满格、别压框；角落浅灰小字是提示字，照着写即可。写错/没写留空，不用涂改。",
               font=f_note, fill=(110, 110, 110))
        cells = []
        for k in range(per_page):
            idx = pi * per_page + k
            if idx >= len(chars):
                break
            ch = chars[idx]
            r, c = divmod(k, cols)
            x = x0 + c * step
            y = y0 + r * step
            d.rectangle([x, y, x + cell - 1, y + cell - 1], outline=(214, 214, 214), width=2)
            d.text((x + 12, y + 6), ch, font=f_char, fill=(205, 205, 205))
            d.text((x + 14, y + 70), "U+%04X" % ord(ch), font=f_code, fill=(208, 208, 208))
            cells.append({"char": ch, "code": "U+%04X" % ord(ch), "copy": 0,
                          "rect": [x, y, x + cell, y + cell]})
        pages.append(page)
        coords["pages"].append({"page": pi, "cells": cells})

    out_pdf = Path(out_pdf)
    out_pdf.parent.mkdir(parents=True, exist_ok=True)
    pages[0].save(out_pdf, "PDF", resolution=dpi, save_all=True, append_images=pages[1:])
    if out_coords:
        Path(out_coords).parent.mkdir(parents=True, exist_ok=True)
        Path(out_coords).write_text(json.dumps(coords, ensure_ascii=False), encoding="utf-8")
    if out_preview:
        pages[0].save(out_preview)
    return coords


def main():
    ap = argparse.ArgumentParser(description="生成 A4 手写采集字帖 PDF + 坐标 JSON")
    ap.add_argument("--chars-file", default=str(DEFAULT_CHARS),
                    help="字表文本文件（只取其中的 CJK 汉字，按顺序去重）")
    ap.add_argument("--out-pdf", default="template.pdf")
    ap.add_argument("--out-coords", default="template_coords.json")
    ap.add_argument("--out-preview", default="")
    ap.add_argument("--label-font", default=str(DEFAULT_LABEL_FONT),
                    help="印浅灰提示字的字体；自定义字表请用覆盖这些字的字体")
    ap.add_argument("--title", default="手写采集字帖")
    ap.add_argument("--cols", type=int, default=COLS)
    ap.add_argument("--rows", type=int, default=ROWS)
    ap.add_argument("--cell", type=int, default=CELL)
    ap.add_argument("--gap", type=int, default=GAP)
    ap.add_argument("--x0", type=int, default=X0)
    ap.add_argument("--y0", type=int, default=Y0)
    args = ap.parse_args()
    chars = load_chars(args.chars_file)
    coords = build_template(chars, args.out_pdf, args.out_coords,
                            out_preview=args.out_preview or None,
                            label_font=args.label_font, title=args.title,
                            cols=args.cols, rows=args.rows, cell=args.cell,
                            gap=args.gap, x0=args.x0, y0=args.y0)
    print(f"chars={len(chars)} pages={len(coords['pages'])} -> {args.out_pdf}")


if __name__ == "__main__":
    main()
