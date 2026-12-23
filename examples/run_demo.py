# -*- coding: utf-8 -*-
"""端到端演示：生成合成占位素材（不含任何个人笔迹）→ 渲染两页笔记 → 拼长卷 PDF。
运行：python examples/run_demo.py
输出：examples/out/demo_notes.pdf、demo_notes_long.pdf、demo_notes_preview.png
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hw_note_toolkit import NoteConfig, NoteRenderer, stitch_pdf  # noqa: E402
from hw_note_toolkit.notes_renderer import DEFAULT_LINES  # noqa: E402

FONT = ROOT / "assets" / "fonts" / "DemoKai-subset.ttf"
OUT = ROOT / "examples" / "out"
ASSETS = OUT / "demo_assets"


def make_bg(path):
    W, H = 2602, 1641
    im = Image.new("RGB", (W, H), (31, 35, 38))
    d = ImageDraw.Draw(im)
    for y in DEFAULT_LINES:
        d.rectangle([0, y - 1, W, y + 1], fill=(122, 122, 122))
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


def make_glyph_tile(ch, path):
    S = 224
    tmp = Image.new("L", (360, 360), 255)
    d = ImageDraw.Draw(tmp)
    f = ImageFont.truetype(str(FONT), 200)
    d.text((180, 180), ch, font=f, fill=0, anchor="mm")
    import numpy as np
    a = np.asarray(tmp)
    ys, xs = np.nonzero(a < 128)
    if len(xs) == 0:
        return
    crop = tmp.crop((xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))
    w, h = crop.size
    s = 196.0 / max(w, h)
    nw, nh = max(1, int(round(w * s))), max(1, int(round(h * s)))
    crop = crop.resize((nw, nh), Image.LANCZOS)
    out = Image.new("L", (S, S), 255)
    out.paste(crop, ((S - nw) // 2, (S - nh) // 2))
    out.save(path)


def make_connector(ch, path, rotate=0):
    tmp = Image.new("L", (240, 420), 0)
    d = ImageDraw.Draw(tmp)
    f = ImageFont.truetype(str(FONT), 260)
    d.text((120, 210), ch, font=f, fill=255, anchor="mm")
    import numpy as np
    a = np.asarray(tmp)
    ys, xs = np.nonzero(a > 40)
    m = Image.fromarray(a[ys.min():ys.max() + 1, xs.min():xs.max() + 1])
    if rotate:
        m = m.rotate(rotate, resample=Image.BICUBIC, expand=True)
    rgba = Image.new("RGBA", m.size, (235, 235, 235, 0))
    rgba.putalpha(m)
    rgba.save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    bg = ASSETS / "bg.png"
    make_bg(bg)
    vocab = json.loads((ROOT / "hw_note_toolkit" / "data" / "vocab_cet.json").read_text(encoding="utf-8"))
    groups = vocab[:12]  # 前 12 组 → 2 页
    chars = sorted(set("".join(g["zh"] for g in groups)))
    gdir = ASSETS / "glyphs"
    gdir.mkdir(parents=True, exist_ok=True)
    man = {"source": "synthetic demo from DemoKai-subset.ttf", "glyphs": []}
    for ch in chars:
        fn = "U+%04X.png" % ord(ch)
        make_glyph_tile(ch, gdir / fn)
        man["glyphs"].append({"file": fn, "code": "U+%04X" % ord(ch), "char": ch})
    (gdir / "manifest.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")

    cdir = ASSETS / "connectors"
    cdir.mkdir(parents=True, exist_ok=True)
    for i, (ch, rot) in enumerate([("{", 0), ("{", -4), ("[", 0), ("(", 2)]):
        make_connector(ch, cdir / f"b{i + 1:02d}.png", rotate=rot)

    cfg = NoteConfig(bg_path=str(bg), font_paths=[str(FONT)] * 3,
                     glyph_dirs=[str(gdir)], connectors_dir=str(cdir), target_w=5.6)
    r = NoteRenderer(cfg, seed=20261223)
    pdf = OUT / "demo_notes.pdf"
    pages = r.render_document(groups, out_pdf=str(pdf),
                              out_preview_png=str(OUT / "demo_notes_preview.png"))
    print("rendered pages:", len(pages), "->", pdf)
    W, H = stitch_pdf(pdf, OUT / "demo_notes_long.pdf")
    print("long pdf:", f"{W}x{H}px ->", OUT / "demo_notes_long.pdf")


if __name__ == "__main__":
    main()
