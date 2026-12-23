# -*- coding: utf-8 -*-
"""把多页手写 PDF 拼成单页连续长卷 PDF（无阅读器页间白缝、无拼页处多余空行）。

原理（针对固定行带的黑底横线笔记页）：
- 每页顶部裁掉 top_px（默认 124px）空带；
- 用文字亮像素（> ink_thresh）找最后一行墨迹 ymax，行号 m = floor((ymax-top_px)/band)（clamp 到 max_line）；
- 每页裁剪高度 = band*(m+1)（最后一行 + 1 个空行带），上下拼接后行距与页内一致；
- 整张长图存为单页 PDF，分辨率按页高不超 max_height_in 英寸（PDF 200in 上限内留余量）自动计算。

用法：
  python -m hw_note_toolkit.long_pdf --src notes.pdf --dst notes_long.pdf
"""
import argparse
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image


def stitch_pdf(src, dst, dpi=150, top_px=124, band_px=125, max_line=11,
               ink_thresh=185, max_height_in=195.0):
    """src 多页 PDF（黑底横线纸）→ dst 单页长卷 PDF；返回 (宽, 高) 像素。"""
    doc = pymupdf.open(str(src))
    tiles = []
    for pg in doc:
        pix = pg.get_pixmap(dpi=dpi)
        arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
        ys = np.nonzero((arr.mean(axis=2) > ink_thresh).any(axis=1))[0]
        if len(ys):
            ymax = int(ys.max())
            m = int(np.floor((ymax - top_px) / band_px))
            m = max(1, min(max_line, m))
        else:
            m = max_line
        tiles.append(arr[top_px:top_px + band_px * (m + 1)])
    H = sum(t.shape[0] for t in tiles)
    W = tiles[0].shape[1]
    tall = np.zeros((H, W, 3), np.uint8)
    y = 0
    for t in tiles:
        tall[y:y + t.shape[0]] = t
        y += t.shape[0]
    im = Image.fromarray(tall)
    res = max(150, int(H / (max_height_in * 0.975)) + 1)
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    im.save(dst, "PDF", resolution=res)
    return W, H


def main():
    ap = argparse.ArgumentParser(description="多页手写 PDF → 单页无缝长卷 PDF")
    ap.add_argument("--src", required=True)
    ap.add_argument("--dst", required=True)
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--top-px", type=int, default=124, help="每页顶部要裁掉的空带像素（150dpi 下 124）")
    ap.add_argument("--band-px", type=int, default=125, help="行带高度像素")
    ap.add_argument("--max-line", type=int, default=11, help="页面正文最后一行所在行号上限")
    ap.add_argument("--ink-thresh", type=int, default=185, help="文字亮度阈值（横线约146不计）")
    ap.add_argument("--max-height-in", type=float, default=195.0)
    args = ap.parse_args()
    W, H = stitch_pdf(args.src, args.dst, dpi=args.dpi, top_px=args.top_px,
                      band_px=args.band_px, max_line=args.max_line,
                      ink_thresh=args.ink_thresh, max_height_in=args.max_height_in)
    print(f"stitched {W}x{H} -> {args.dst}")


if __name__ == "__main__":
    main()
