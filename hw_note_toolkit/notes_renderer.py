# -*- coding: utf-8 -*-
"""手写笔记排版核心：
- 主词（英文，多套手写 TTF 逐字母随机）+ 词性 + 中文释义 同一行自适应字号，不换行不移位
- 同义词行 + 随机连接符
- 全部元素线宽归一到 TARGET_W（3x 上采样形态学膨胀/腐蚀）
- 版式微抖动；分页时末页两列均衡

数据使用调用者自备的字体/字形/背景；包内 assets/haoyu/ 另附作者本人手写素材用于演示。
"""
import json
import math
import random
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# 默认画布几何（2602x1641 @150dpi；12 个 125px 行带；两列各约 630px 宽）
DEFAULT_LINES = [124, 249, 374, 499, 624, 748, 873, 999, 1122, 1247, 1372, 1497, 1628]
DEFAULT_COL_X = [(60, 690, 760), (1400, 2030, 2100)]  # (word_x, connector_x, synonym_x)
BANDS_PER_COL = 12


@dataclass
class NoteConfig:
    page_w: int = 2602
    page_h: int = 1641
    dpi: int = 150
    bg_path: str = ""                       # 背景图路径（2602x1641 黑底横线纸）
    lines: list = field(default_factory=lambda: list(DEFAULT_LINES))
    col_x: list = field(default_factory=lambda: list(DEFAULT_COL_X))
    bands_per_col: int = BANDS_PER_COL
    font_paths: list = field(default_factory=list)   # 1~3 个手写 TTF
    glyph_dirs: list = field(default_factory=list)   # 每目录一个 manifest.json（extract_glyphs 输出）
    connectors_dir: str = ""                # 连接符透明 PNG 目录（b*.png / c*.png）
    target_w: float = 5.6                   # 目标线宽（像素）
    ink: tuple = (235, 235, 235)


class NoteRenderer:
    def __init__(self, cfg: NoteConfig, seed: int = 20261223):
        self.cfg = cfg
        self.rng = random.Random(seed)
        self.jr = random.Random(seed + 1)   # 版式抖动独立随机源
        if not cfg.font_paths:
            raise ValueError("NoteConfig.font_paths 不能为空（至少 1 个 TTF）")
        self._fonts = {}
        self.fonts = [ImageFont.truetype(str(p), 72) for p in cfg.font_paths]  # 占位，按尺寸缓存
        self.glyphs = self._load_glyphs(cfg.glyph_dirs)
        self.connectors = self._load_connectors(cfg.connectors_dir)
        self._bg = Image.open(cfg.bg_path).convert("RGB") if cfg.bg_path else None
        if self._bg is None:
            raise ValueError("NoteConfig.bg_path 不能为空（背景图）")
        if self._bg.size != (cfg.page_w, cfg.page_h):
            raise ValueError(f"背景图尺寸 {self._bg.size} 与 page_w/page_h 不一致")

    # ---------- assets ----------
    @staticmethod
    def _load_glyphs(dirs):
        out = {}
        for d in dirs:
            mf = Path(d) / "manifest.json"
            if not mf.exists():
                continue
            man = json.loads(mf.read_text(encoding="utf-8"))
            for g in man.get("glyphs", []):
                out.setdefault(g["char"], []).append(Path(d) / g["file"])
        return out

    @staticmethod
    def _load_connectors(d):
        if not d:
            return []
        files = sorted(list(Path(d).glob("b*.png")) + list(Path(d).glob("c*.png")))
        return [Image.open(f).convert("RGBA") for f in files]

    def fonts_at(self, size):
        size = max(12, int(round(size)))
        if size not in self._fonts:
            self._fonts[size] = [ImageFont.truetype(str(p), size) for p in self.cfg.font_paths]
        return self._fonts[size]

    # ---------- thickness normalization ----------
    @staticmethod
    def _lerp(x, pts):
        if x <= pts[0][0]:
            return pts[0][1]
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            if x <= x1:
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return pts[-1][1]

    def ttf_nat(self, sz):
        """经验线宽表：TTF 字号 sz 对应的自然笔画粗细（px）。"""
        return self._lerp(sz, [(40, 3.25), (52, 3.39), (60, 3.69), (68, 4.13),
                               (76, 4.48), (84, 4.9), (92, 5.29)])

    @staticmethod
    def zh_nat(sz):
        return 1.9 + 0.0385 * sz

    @staticmethod
    def morph_mask(mask, delta):
        """mask: PIL L（255=墨迹）；delta>0 加粗 / <0 变细，单位 px（总线宽变化）。"""
        if abs(delta) < 0.3:
            return mask
        arr = np.asarray(mask)
        if arr.max() == 0:
            return mask
        w, h = mask.size
        s = 3
        up = cv2.resize(arr, (w * s, h * s), interpolation=cv2.INTER_CUBIC)
        up = (up > 127).astype(np.uint8)
        k = int(round(abs(delta) * s / 2.0))
        if k >= 1:
            kern = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * k + 1, 2 * k + 1))
            up = cv2.dilate(up, kern) if delta > 0 else cv2.erode(up, kern)
        up = (up * 255).astype(np.uint8)
        down = cv2.resize(up, (w, h), interpolation=cv2.INTER_AREA)
        return Image.fromarray(down)

    @staticmethod
    def stroke_thickness(mask):
        m = (np.asarray(mask) > 127).astype(np.uint8)
        if m.sum() == 0:
            return 5.6
        d = cv2.distanceTransform(m, cv2.DIST_L2, 5)
        dil = cv2.dilate(d, np.ones((3, 3), np.uint8))
        v = d[(d >= dil - 1e-6) & (d > 0)]
        return float(2 * v.mean()) if len(v) else 5.6

    # ---------- measuring ----------
    def measure_text(self, text, sz):
        return int(max(sum(f.getlength(c) for c in text) for f in self.fonts_at(sz))) + int(len(text) * 0.6) + 3

    @staticmethod
    def measure_zh(text, sz):
        return int(len(text) * sz * 1.03)

    # ---------- drawing ----------
    def draw_text(self, page, x, y, text, sz, color=None):
        """在基线 (x,y) 写 text（逐字母随机选字体 + 微抖动），线宽归一到 target_w；返回结束 x。"""
        fonts = self.fonts_at(sz)
        wsum = int(sum(max(f.getlength(c) for f in fonts) for c in text)) + int(len(text) * 4) + 32
        asc = int(sz * 1.6) + 20
        desc = int(sz * 1.0) + 20
        mask = Image.new("L", (wsum, asc + desc), 0)
        md = ImageDraw.Draw(mask)
        cx = 14
        for ch in text:
            fi = self.rng.randrange(len(fonts)) if ch.islower() and len(fonts) > 1 else 0
            f = fonts[fi]
            dy = self.jr.uniform(-1.4, 1.4)
            md.text((cx, asc + dy), ch, font=f, fill=255, anchor="ls")
            cx += f.getlength(ch) + self.jr.uniform(-0.8, 1.2)
        mask = self.morph_mask(mask, self.cfg.target_w - self.ttf_nat(sz))
        page.paste(Image.new("RGB", mask.size, color or self.cfg.ink),
                   (int(round(x)) - 14, int(round(y)) - asc), mask)
        return x + cx - 14

    def draw_text_fit(self, page, x, y, text, sz, max_w):
        """若超宽则逐步缩字号至 ≤ max_w。"""
        while sz > 24 and self.measure_text(text, sz) > max_w:
            sz -= 2
        return self.draw_text(page, x, y, text, sz)

    def draw_zh(self, page, x, baseline, text, sz, color=None):
        """沿基线画中文（每字来自真迹字形库）；返回结束 x。缺字抛 KeyError。"""
        cur = x
        for ch in text:
            files = self.glyphs.get(ch)
            if not files:
                raise KeyError(f"字形库缺字：{ch}（请把它补进采集模板并切字合并）")
            g = Image.open(self.rng.choice(files)).convert("L").resize((sz, sz), Image.LANCZOS)
            arr = np.asarray(g)
            mask = Image.fromarray((255 - arr).astype(np.uint8))
            mask = self.morph_mask(mask, self.cfg.target_w - self.stroke_thickness(mask))
            yy = baseline - sz + int(sz * 0.06) + self.jr.randint(-1, 1)
            page.paste(Image.new("RGB", g.size, color or self.cfg.ink), (cur, yy), mask)
            cur += int(sz * 1.03)
        return cur

    def draw_connector(self, page, xc, y1, y_last, rng=None):
        if not self.connectors:
            return
        rng = rng or self.jr
        conn = rng.choice(self.connectors)
        conn_h = (y_last - y1) + 70
        conn_w = rng.randint(52, 64)
        conn2 = conn.resize((conn_w, conn_h), Image.LANCZOS).rotate(
            rng.uniform(-3, 3), resample=Image.BICUBIC, expand=True)
        cy = (y1 + y_last) // 2 - conn2.height // 2
        arr = np.array(conn2)[:, :, 3]
        mask = Image.fromarray(((arr > 127).astype(np.uint8)) * 255)
        cm = self.morph_mask(mask, self.cfg.target_w - self.stroke_thickness(mask))
        page.paste(Image.new("RGB", cm.size, self.cfg.ink),
                   (xc + (58 - cm.width) // 2, cy), cm)

    # ---------- layout ----------
    def render_group(self, page, d, idx, col, band, group):
        """group: {"word":str, "pos":str, "zh":str, "syns":[str,...]}"""
        w, pos, zh, syns = group["word"], group.get("pos", ""), group.get("zh", ""), group["syns"]
        n = len(syns)
        lines, bpc = self.cfg.lines, self.cfg.bands_per_col
        xw, xc, xs = self.cfg.col_x[col]
        syn_max_w = 520 if col == 0 else 445
        dxg = self.jr.randint(-8, 2)
        x0 = xw + dxg
        y1 = lines[band + 1] - 4 + self.jr.randint(-5, 5)
        g1 = self.jr.randint(30, 40)
        g2 = self.jr.randint(24, 32)
        sf = self.jr.uniform(0.96, 0.995)
        avail = (xc - 12) - x0
        best = None
        if zh:
            for wsize in range(92, 26, -2):
                zsize = int(min(68, max(36, round(wsize * 0.80))))
                psize = int(min(wsize, max(44, round(wsize * 0.85))))
                pos_w = self.measure_text(pos, psize) if pos else 0
                ww = self.measure_text(w, wsize)
                total = ww + (g1 + pos_w if pos else 0) + (g2 if pos else 0) + self.measure_zh(zh, zsize)
                if total <= avail:
                    best = (wsize, zsize, psize)
                    break
            if best is None:
                best = (34, 32, 32)
            wsize, zsize, pos_size = best
            wsize = max(32, round(wsize * sf))
            zsize = int(min(68, max(34, round(wsize * 0.80))))
            pos_size = int(min(wsize, max(40, round(wsize * 0.85))))
        else:
            wsize, pos_size = 92, 60

        box = (max(0, x0 - 30), max(0, y1 - 120), xc - 10, min(page.height, y1 + 30))
        before = np.asarray(page.crop(box)).astype(np.int16)
        end_x = self.draw_text(page, x0, y1, w, wsize)
        after = np.asarray(page.crop(box)).astype(np.int16)
        cols = np.where((np.abs(after - before).sum(axis=2) > 12).any(axis=0))[0]
        vis_end = box[0] + int(cols.max()) if len(cols) else int(end_x)
        cur = vis_end
        if zh and pos:
            cur = self.draw_text(page, cur + g1, y1, pos, pos_size)
            self.draw_zh(page, int(cur + g2), y1, zh, zsize)
        elif zh:
            self.draw_zh(page, int(cur + g1), y1, zh, zsize)
        for k, s in enumerate(syns):
            yy = lines[band + 1 + k] - 4 + self.jr.randint(-5, 5)
            xx = xs + self.jr.randint(-7, 9)
            ssz = int(round(72 * self.jr.uniform(0.94, 1.03)))
            self.draw_text_fit(page, xx, yy, s, ssz, syn_max_w - abs(xx - xs))
        y_last = lines[band + n] - 4
        self.draw_connector(page, xc, y1, y_last)

    def paginate(self, groups):
        """按行带容量分页（左列写满再右列）；末页两列均衡，仅 1 组时从上一页挪 1 组。"""
        bpc = self.cfg.bands_per_col
        raw, cur = [], []
        col = band = 0
        for g in groups:
            need = len(g["syns"]) + 1
            if band + need > bpc:
                col += 1
                band = 0
                if col >= 2:
                    raw.append(cur)
                    cur = []
                    col = 0
            cur.append(g)
            band += need
        if cur:
            raw.append(cur)
        if len(raw) >= 2 and len(raw[-1]) < 2 and len(raw[-2]) >= 2:
            raw[-1].insert(0, raw[-2].pop())
        out_pages = []
        for i, gs in enumerate(raw):
            balanced = (i == len(raw) - 1)
            needs = [len(g["syns"]) + 1 for g in gs]
            if not balanced or len(gs) < 2:
                lay, col, band = [], 0, 0
                for g, need in zip(gs, needs):
                    if band + need > bpc:
                        col += 1
                        band = 0
                    lay.append((col, band, g))
                    band += need
                out_pages.append(lay)
                continue
            total = sum(needs)
            best = None
            for k in range(1, len(gs)):
                hl = sum(needs[:k])
                hr = total - hl
                if hl <= bpc and hr <= bpc:
                    score = (abs(hl - hr), -hl)
                    if best is None or score < best[0]:
                        best = (score, k)
            if best is None:
                lay, col, band = [], 0, 0
                for g, need in zip(gs, needs):
                    if band + need > bpc:
                        col += 1
                        band = 0
                    lay.append((col, band, g))
                    band += need
                out_pages.append(lay)
                continue
            k = best[1]
            lay, band = [], 0
            for g, need in zip(gs[:k], needs[:k]):
                lay.append((0, band, g))
                band += need
            band = 0
            for g, need in zip(gs[k:], needs[k:]):
                lay.append((1, band, g))
                band += need
            out_pages.append(lay)
        return out_pages

    def render_document(self, groups, out_pdf=None, out_preview_png=None, max_pages=None):
        """渲染多页 PDF；返回 PIL 页面列表。groups 为 group dict 列表。"""
        pages_meta = self.paginate(groups)
        if max_pages:
            pages_meta = pages_meta[:max_pages]
        imgs = []
        for pi, layout in enumerate(pages_meta):
            page = self._bg.copy()
            d = ImageDraw.Draw(page)
            for idx, (col, band, g) in enumerate(layout):
                self.render_group(page, d, idx, col, band, g)
            imgs.append(page)
        if out_pdf:
            Path(out_pdf).parent.mkdir(parents=True, exist_ok=True)
            imgs[0].save(out_pdf, "PDF", resolution=self.cfg.dpi,
                         save_all=len(imgs) > 1, append_images=imgs[1:])
        if out_preview_png:
            Path(out_preview_png).parent.mkdir(parents=True, exist_ok=True)
            imgs[0].save(out_preview_png)
        return imgs
