"""personal-handwriting-note-toolkit
采集模板生成 → 字迹切格 → 手写笔记排版 → 长卷 PDF 的无个人数据工具链。
"""

__version__ = "0.1.0"

from .template_gen import build_template, load_chars  # noqa: F401
from .extract_glyphs import extract_from_pdf  # noqa: F401
from .notes_renderer import NoteConfig, NoteRenderer  # noqa: F401
from .long_pdf import stitch_pdf  # noqa: F401

__all__ = [
    "build_template", "load_chars", "extract_from_pdf",
    "NoteConfig", "NoteRenderer", "stitch_pdf",
]
