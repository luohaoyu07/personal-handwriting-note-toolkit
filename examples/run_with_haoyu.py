# -*- coding: utf-8 -*-
"""用作者本人的手写素材（assets/haoyu/）渲染示例笔记：
英文手写三套 TTF + 中文真迹字形库 + 21 个连接符 + 横线纸背景。
运行：python examples/run_with_haoyu.py
输出：examples/out/haoyu_notes.pdf、haoyu_notes_long.pdf、haoyu_notes_preview.png
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from hw_note_toolkit import NoteConfig, NoteRenderer, stitch_pdf  # noqa: E402

HAOYU = ROOT / "assets" / "haoyu"
OUT = ROOT / "examples" / "out"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    vocab = json.loads((ROOT / "hw_note_toolkit" / "data" / "vocab_cet.json").read_text(encoding="utf-8"))
    gdir = HAOYU / "handwriting_zh" / "glyphs"
    man = json.loads((gdir / "manifest.json").read_text(encoding="utf-8"))
    have = {g["char"] for g in man["glyphs"]}
    # 只取中文释义全部有真迹字形的词组，保证画面里不掺生成字
    groups = [g for g in vocab if all(c in have for c in g["zh"])][:12]

    cfg = NoteConfig(
        bg_path=str(HAOYU / "bg.png"),
        font_paths=[str(HAOYU / "handwriting_en" / f) for f in ("HaoyuHand.ttf", "HaoyuHand_v2.ttf", "HaoyuHand_v3.ttf")],
        glyph_dirs=[str(gdir)],
        connectors_dir=str(HAOYU / "connectors"),
        target_w=5.6,
    )
    r = NoteRenderer(cfg, seed=20261223)
    pdf = OUT / "haoyu_notes.pdf"
    pages = r.render_document(groups, out_pdf=str(pdf), out_preview_png=str(OUT / "haoyu_notes_preview.png"))
    print("rendered pages:", len(pages), "->", pdf)
    for g in groups:
        print(" ", g["word"], g["pos"], g["zh"])
    W, H = stitch_pdf(pdf, OUT / "haoyu_notes_long.pdf")
    print("long pdf:", f"{W}x{H}px ->", OUT / "haoyu_notes_long.pdf")


if __name__ == "__main__":
    main()
