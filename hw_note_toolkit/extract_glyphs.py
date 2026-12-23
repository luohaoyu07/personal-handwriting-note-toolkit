# -*- coding: utf-8 -*-
"""从回填的手写采集字帖 PDF 切出单字字形（白底黑字 224×224 PNG + manifest.json）。

用法：
  python -m hw_note_toolkit.extract_glyphs \
      --pdf filled.pdf --coords template_coords.json --out out/glyphs
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np
import pymupdf
from PIL import Image

DESIGN_W, DESIGN_H = 2480, 3508  # 300dpi A4，与 template_gen 一致


def _cell_ink(gray, rect, kx, ky, ink_th=110, pad=8):
    """在单格内取深色墨迹（灰度 < ink_th），剔除格线边缘与 <25px 散点。"""
    x1, y1, x2, y2 = [int(v) for v in (rect[0] * kx, rect[1] * ky, rect[2] * kx, rect[3] * ky)]
    sub = gray[y1 + pad:y2 - pad, x1 + pad:x2 - pad]
    m = (sub < ink_th).astype(np.uint8)
    m[:4, :] = 0
    m[-4:, :] = 0
    m[:, :4] = 0
    m[:, -4:] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, 8)
    clean = np.zeros_like(m)
    for i in range(1, n):
        if st[i][4] >= 25:
            clean[lab == i] = 1
    ys, xs = np.nonzero(clean)
    if len(xs) < 40:
        return None, 0
    bbox = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
    return clean[bbox[1]:bbox[3], bbox[0]:bbox[2]], int(clean.sum())


def _place(glyph_mask, target=224, fit=196):
    """ink=1 的紧裁 mask → 等比缩放（最长边 fit）居中贴到 target 白底黑字 L 图。"""
    h, w = glyph_mask.shape
    s = fit / max(h, w)
    nw, nh = max(1, int(round(w * s))), max(1, int(round(h * s)))
    g = cv2.resize((1 - glyph_mask).astype(np.float32), (nw, nh), interpolation=cv2.INTER_AREA)
    canvas = np.ones((target, target), np.float32)
    x0 = (target - nw) // 2
    y0 = (target - nh) // 2
    canvas[y0:y0 + nh, x0:x0 + nw] = g
    return Image.fromarray(np.clip(canvas * 255, 0, 255).astype(np.uint8), "L")


def extract_from_pdf(pdf_path, coords_path, out_dir, dpi=300, ink_th=110, pad=8,
                     target=224, fit=196, clean_old=True):
    """渲染 PDF 每页，按 coords 的 rect 切格；返回 manifest dict。

    同一字符出现多次时命名 U+XXXX.png、U+XXXX_v2.png…；空白/太小格记入 skipped。
    """
    coords = json.loads(Path(coords_path).read_text(encoding="utf-8"))
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if clean_old:
        for old in out.glob("U+*.png"):
            old.unlink()
    doc = pymupdf.open(str(pdf_path))
    meta = {"source": Path(pdf_path).name, "glyphs": [], "skipped": [], "pages": []}
    counts = {}
    n_pages = min(doc.page_count, len(coords.get("pages", [])))
    for pi in range(n_pages):
        pix = doc[pi].get_pixmap(dpi=dpi)
        rgb = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)[:, :, :3]
        gray = rgb.astype(np.float32).mean(axis=2)
        H, W = gray.shape
        kx, ky = W / DESIGN_W, H / DESIGN_H
        cells = coords["pages"][pi]["cells"]
        meta["pages"].append({"page": pi + 1, "w": W, "h": H, "cells": len(cells)})
        for c in cells:
            glyph, area = _cell_ink(gray, c["rect"], kx, ky, ink_th=ink_th, pad=pad)
            if glyph is None:
                meta["skipped"].append({"page": pi + 1, "code": c["code"],
                                        "char": c["char"], "reason": "blank_or_tiny"})
                continue
            n = counts.get(c["code"], 0)
            counts[c["code"]] = n + 1
            fname = f"{c['code']}.png" if n == 0 else f"{c['code']}_v{n + 1}.png"
            _place(glyph, target=target, fit=fit).save(out / fname)
            meta["glyphs"].append({"file": fname, "code": c["code"], "char": c["char"],
                                   "page": pi + 1, "ink": area,
                                   "w": int(glyph.shape[1]), "h": int(glyph.shape[0])})
    (out / "manifest.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1),
                                       encoding="utf-8")
    return meta


def main():
    ap = argparse.ArgumentParser(description="从回填的字帖 PDF 切出 224×224 手写字形")
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--coords", required=True)
    ap.add_argument("--out", default="out/glyphs")
    ap.add_argument("--dpi", type=int, default=300)
    ap.add_argument("--ink-th", type=int, default=110)
    ap.add_argument("--pad", type=int, default=8)
    ap.add_argument("--target", type=int, default=224)
    ap.add_argument("--fit", type=int, default=196)
    args = ap.parse_args()
    meta = extract_from_pdf(args.pdf, args.coords, args.out, dpi=args.dpi,
                            ink_th=args.ink_th, pad=args.pad,
                            target=args.target, fit=args.fit)
    print(f"pages={len(meta['pages'])} glyphs={len(meta['glyphs'])} skipped={len(meta['skipped'])} -> {args.out}")


if __name__ == "__main__":
    main()
