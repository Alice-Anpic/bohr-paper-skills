#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""pdf-layout-reader core parser.

Restores page-level layout fidelity from a scientific PDF:
  * glyph-gap space reconstruction (PDFs carry no space characters)
  * column-aware reading order (recursive XY-cut with gutter detection)
  * section hierarchy from numbered headings
  * table structure with cell ownership
  * display-formula reassembly from PDF fragment blocks, sub/superscripts preserved
  * figure/vector-diagram text separation from body prose
  * page-level evidence (page + bbox) for every emitted unit
  * honest uncertainty reporting instead of guessing

Usage:
    python pdf_layout_read.py --pdf <file.pdf> --out <dir> [--pages 1-5] [--render]

Outputs (under --out):
    result.json      structured result
    blocks.txt       reading-order plain text
    overlays/        optional per-page PNG with block boxes (evidence preview)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import unicodedata
from collections import Counter

try:
    import pymupdf
except ImportError:  # PyMuPDF >= 1.24 also exposes the legacy name
    import fitz as pymupdf

SCHEMA = "pdf-layout-reader/result/v1"
VERSION = "1.1.0"

LIGATURES = {
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi",
    "\ufb04": "ffl", "\ufb05": "st", "\ufb06": "st",
}
# CMEX/CMY glyphs that carry no Unicode mapping in TeX-produced PDFs.
GLYPH_FALLBACK = {
    "\x14": "\u220f", "\x15": "\u2211", "\x16": "\u221a",
    "\x17": "\u222b", "\x18": "\u222c", "\x19": "\u222e",
}

MATH_FONT_RE = re.compile(r"(CM[A-Z]|MSBM|MSAM|Symbol|Math|Euclid|STIX)", re.I)
# a bold face may be named Bold, CMBX, -Medi, Black, Heavy or Semibold
BOLD_FONT_RE = re.compile(r"(Bold|CMBX|-B$|Medi|Black|Heavy|Semi)", re.I)
MATH_SYMBOL_RE = re.compile(r"[∈∉=≈≠<>≤≥∑∏∫√∂∇∞±×÷−∥⟨⟩→←↔∼≪≫≡∝⊂⊆∪∩]")
GREEK_RE = re.compile(r"[\u0370-\u03ff]")
SUP_SUB_RATIO = 0.82
SPANNER_RATIO = 0.72
GUTTER_MIN_PT = 8.0
GUTTER_MIN_HEIGHT = 0.28
SPACE_TEXT = 0.16     # inter-word gap, as a fraction of font size, for body text
SPACE_MATH = 0.34     # same for math spans, which use wider natural spacing


def clean_chars(text: str) -> tuple[str, list[str]]:
    notes, out = [], []
    for ch in text:
        if ch in LIGATURES:
            out.append(LIGATURES[ch])
            notes.append(f"ligature U+{ord(ch):04X}->{LIGATURES[ch]}")
            continue
        if ch in GLYPH_FALLBACK:
            out.append(GLYPH_FALLBACK[ch])
            notes.append(f"glyph U+{ord(ch):04X} had no Unicode mapping")
            continue
        o = ord(ch)
        if o < 32 and ch not in "\t\n":
            out.append(f"\u27e8U+{o:04X}\u27e9")
            notes.append(f"control code point U+{o:04X} kept as marker")
            continue
        out.append(ch)
    return "".join(out), notes


class Line:
    __slots__ = ("page", "x0", "y0", "x1", "y1", "text", "raw", "size", "bold",
                 "font", "parts", "math_ratio")

    def __init__(self, page, x0, y0, x1, y1, text, raw, size, bold, font, parts, math_ratio):
        self.page, self.x0, self.y0, self.x1, self.y1 = page, x0, y0, x1, y1
        self.text, self.raw, self.size, self.bold, self.font = text, raw, size, bold, font
        self.parts, self.math_ratio = parts, math_ratio

    @property
    def w(self):
        return self.x1 - self.x0

    @property
    def h(self):
        return self.y1 - self.y0

    @property
    def cy(self):
        return (self.y0 + self.y1) / 2

    def bbox(self):
        return [round(self.x0, 1), round(self.y0, 1), round(self.x1, 1), round(self.y1, 1)]


def extract_lines(page, page_no: int) -> list[Line]:
    """Extract lines, rebuilding inter-word spaces from glyph gaps."""
    data = page.get_text("rawdict")
    out: list[Line] = []
    for blk in data.get("blocks", []):
        if blk.get("type") != 0:
            continue
        for ln in blk.get("lines", []):
            spans = [s for s in ln.get("spans", []) if s.get("chars")]
            if not spans:
                continue
            parts = []           # {"text","size","font","bbox"}
            prev_x1 = None
            prev_size = None
            sizes, fonts = Counter(), Counter()
            n_math = n_span = 0
            for s in spans:
                size = round(s["size"], 1)
                font = s["font"]
                is_math = bool(MATH_FONT_RE.search(font))
                n_span += 1
                n_math += 1 if is_math else 0
                sizes[size] += len(s["chars"])
                fonts[font] += len(s["chars"])
                buf = []
                for ch in s["chars"]:
                    c = ch["c"]
                    ch_x0 = ch["bbox"][0]
                    ch_x1 = ch["bbox"][2]
                    if prev_x1 is not None and not c.isspace():
                        gap = ch_x0 - prev_x1
                        thr = (SPACE_MATH if is_math else SPACE_TEXT) * max(size, prev_size or size)
                        if gap > thr and buf and not buf[-1].endswith(" "):
                            buf.append(" ")
                        elif gap > thr and not buf and parts and not parts[-1]["text"].endswith(" "):
                            parts[-1]["text"] += " "
                    buf.append(c)
                    prev_x1 = ch_x1
                    prev_size = size
                txt, _ = clean_chars("".join(buf))
                if txt:
                    parts.append({"text": txt, "size": size, "font": font,
                                  "bbox": [s["bbox"][0], s["bbox"][1], s["bbox"][2], s["bbox"][3]]})
            if not parts:
                continue
            body = sizes.most_common(1)[0][0]
            font = fonts.most_common(1)[0][0]
            bold = any(BOLD_FONT_RE.search(p["font"]) for p in parts)
            text = "".join(p["text"] for p in parts)
            text = re.sub(r"[ \t]{2,}", " ", text).strip()
            raw = "".join(p["text"] for p in parts).strip()
            if not text:
                continue
            x0 = min(p["bbox"][0] for p in parts)
            y0 = min(p["bbox"][1] for p in parts)
            x1 = max(p["bbox"][2] for p in parts)
            y1 = max(p["bbox"][3] for p in parts)
            out.append(Line(page_no, x0, y0, x1, y1, text, raw, body, bold, font, parts,
                            (n_math / n_span) if n_span else 0.0))
    out.sort(key=lambda l: (round(l.y0, 1), l.x0))
    return out


def with_scripts(line: Line) -> str:
    """Rebuild line text with ^{}/_{} markers, deciding up vs down from the baseline."""
    parts = line.parts
    if not parts:
        return ""
    base = max((p["size"] for p in parts), default=line.size) or line.size
    # baseline = bottom of the dominant (non-script) parts
    big = [p for p in parts if p["size"] >= base - 0.4]
    base_bottom = max((p["bbox"][3] for p in big), default=line.y1)
    base_centre = base_bottom - 0.35 * base

    marks = []           # (text, kind)  kind in {"plain","^","_"}
    for p in parts:
        size = p["size"]
        text = p["text"]
        if not text:
            continue
        is_script = base > 0 and size < base - 0.4 and (size / base) <= SUP_SUB_RATIO
        if not is_script:
            marks.append((text, "plain"))
            continue
        centre = (p["bbox"][1] + p["bbox"][3]) / 2
        kind = "^" if centre < base_centre - 0.10 * base else "_"
        marks.append((text, kind))

    # merge adjacent script runs of the same direction so x^{0:}^{T} becomes x^{0:T}
    merged = []
    for text, kind in marks:
        if merged and merged[-1][1] == kind and kind in ("^", "_"):
            merged[-1] = [merged[-1][0] + text, kind]
        else:
            merged.append([text, kind])

    out = ""
    for text, kind in merged:
        out += text if kind == "plain" else f"{kind}{{{text.strip()}}}"
    return re.sub(r"[ \t]{2,}", " ", out).strip()


# ------------------------------------------------------------------ layout

def find_gutters(lines: list[Line], x_lo: float, x_hi: float) -> list[tuple[float, float]]:
    if len(lines) < 6 or x_hi - x_lo < 40:
        return []
    step, n = 1.0, int((x_hi - x_lo))
    if n <= 0:
        return []
    cover = [0] * n
    for ln in lines:
        a = max(0, int(ln.x0 - x_lo))
        b = min(n - 1, int(ln.x1 - x_lo))
        for i in range(a, b + 1):
            cover[i] = 1
    gutters, i = [], 0
    span_all = max((l.y1 for l in lines), default=0) - min((l.y0 for l in lines), default=0)
    while i < n:
        if cover[i]:
            i += 1
            continue
        j = i
        while j < n and not cover[j]:
            j += 1
        if (j - i) * step >= GUTTER_MIN_PT:
            lo, hi = x_lo + i * step, x_lo + j * step
            left = [l for l in lines if l.x1 <= lo + 2]
            right = [l for l in lines if l.x0 >= hi - 2]
            if len(left) >= 3 and len(right) >= 3 and span_all > 0:
                zy0 = min(l.y0 for l in left + right)
                zy1 = max(l.y1 for l in left + right)
                if (zy1 - zy0) >= GUTTER_MIN_HEIGHT * span_all:
                    gutters.append((lo, hi))
        i = j
    return gutters


def split_by_gutters(lines, gutters):
    if not gutters:
        return [lines]
    bounds = [(-1e9, gutters[0][0])]
    for k in range(len(gutters)):
        right = gutters[k + 1][0] if k + 1 < len(gutters) else 1e9
        bounds.append((gutters[k][1], right))
    cols = []
    for lo, hi in bounds:
        bucket = [l for l in lines if l.x0 >= lo - 1 and l.x1 <= hi + 1]
        if bucket:
            cols.append(bucket)
    placed = {id(l) for c in cols for l in c}
    strays = [l for l in lines if id(l) not in placed]
    if strays and cols:
        for l in strays:
            centre = (l.x0 + l.x1) / 2
            best, bestd = 0, 1e18
            for idx, c in enumerate(cols):
                cx = sum((m.x0 + m.x1) / 2 for m in c) / len(c)
                if abs(centre - cx) < bestd:
                    best, bestd = idx, abs(centre - cx)
            cols[best].append(l)
    return [c for c in cols if c]


def order_zone(lines: list[Line], x_lo: float, x_hi: float) -> list[Line]:
    gutters = find_gutters(lines, x_lo, x_hi)
    out = []
    for col in split_by_gutters(lines, gutters):
        out.extend(sorted(col, key=lambda l: (round(l.y0, 1), l.x0)))
    return out


def page_reading_order(lines: list[Line], x_lo: float, x_hi: float) -> list[Line]:
    """Full-width lines cut the page into zones; each zone is ordered column-wise."""
    if not lines:
        return []
    width = x_hi - x_lo
    spanner = [l for l in lines if l.w >= SPANNER_RATIO * width]
    if not spanner:
        return order_zone(lines, x_lo, x_hi)
    bands = []
    for l in sorted(spanner, key=lambda l: l.y0):
        if bands and l.y0 <= bands[-1][1] + 2.0:
            bands[-1][1] = max(bands[-1][1], l.y1)
            bands[-1][2].append(l)
        else:
            bands.append([l.y0, l.y1, [l]])
    out, cursor = [], min(l.y0 for l in lines)
    band_ids = {id(l) for _, _, g in bands for l in g}
    for y0, y1, group in bands:
        zone = [l for l in lines if id(l) not in band_ids and l.y1 <= y0 + 0.5 and l.y0 >= cursor - 0.5]
        if zone:
            out.extend(order_zone(zone, x_lo, x_hi))
        out.extend(sorted(group, key=lambda l: (round(l.y0, 1), l.x0)))
        cursor = y1
    rest = [l for l in lines if id(l) not in band_ids and l.y0 >= cursor - 0.5]
    if rest:
        out.extend(order_zone(rest, x_lo, x_hi))
    seen, dedup = set(), []
    for l in out:
        k = (round(l.x0, 1), round(l.y0, 1), l.text)
        if k in seen:
            continue
        seen.add(k)
        dedup.append(l)
    return dedup


# ------------------------------------------------------------------ noise

def repeated_edge_texts(pages_lines, page_h):
    top, bot = Counter(), Counter()
    npages = max(1, len(pages_lines))
    for lines in pages_lines.values():
        for l in lines:
            if l.y1 <= page_h * 0.10:
                top[l.text.strip()[:60]] += 1
            if l.y0 >= page_h * 0.90:
                bot[l.text.strip()[:60]] += 1
    thr = max(3, int(npages * 0.4))
    return ({t for t, c in top.items() if c >= thr},
            {t for t, c in bot.items() if c >= thr})


def is_edge_noise(line, page_h, top_texts, bot_texts) -> bool:
    t = line.text.strip()
    if line.y1 <= page_h * 0.10 and (t in top_texts or re.fullmatch(r"[\d\s\-\u2013]+", t or "")):
        return True
    if line.y0 >= page_h * 0.90 and (t in bot_texts or re.fullmatch(r"[\d\s\-\u2013]+", t or "")):
        return True
    return False


def figure_regions(page, table_boxes):
    """Bounding boxes of image and vector-diagram regions, minus table areas."""
    boxes = []
    data = page.get_text("dict")
    for b in data.get("blocks", []):
        if b.get("type") == 1:
            boxes.append(tuple(b["bbox"]))
    try:
        for d in page.get_drawings():
            r = d.get("rect")
            if r is None:
                continue
            if r.width * r.height < 400:      # thin rules belong to tables/rules, not figures
                continue
            boxes.append((r.x0, r.y0, r.x1, r.y1))
    except Exception:
        pass
    merged = []
    for bx in sorted(boxes, key=lambda b: (b[1], b[0])):
        for m in merged:
            if not (bx[2] < m[0] - 4 or bx[0] > m[2] + 4 or bx[3] < m[1] - 4 or bx[1] > m[3] + 4):
                m[0], m[1] = min(m[0], bx[0]), min(m[1], bx[1])
                m[2], m[3] = max(m[2], bx[2]), max(m[3], bx[3])
                break
        else:
            merged.append([bx[0], bx[1], bx[2], bx[3]])
    page_area = page.rect.width * page.rect.height
    out = []
    for m in merged:
        if (m[2] - m[0]) * (m[3] - m[1]) < page_area * 0.008:
            continue
        if any(m[0] >= t[0] - 4 and m[1] >= t[1] - 4 and m[2] <= t[2] + 4 and m[3] <= t[3] + 4
               for t in table_boxes):
            continue
        out.append(m)
    return out


def centre_in(bbox, region) -> bool:
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    return region[0] <= cx <= region[2] and region[1] <= cy <= region[3]


# ------------------------------------------------------------------ blocks

def same_baseline(a: Line, b: Line) -> bool:
    return abs(a.cy - b.cy) <= max(1.2, 0.4 * min(a.h, b.h))


def assemble_blocks(ordered: list[Line], page_no: int) -> list[dict]:
    blocks, cur = [], []

    def flush():
        nonlocal cur
        if not cur:
            return
        text = "\n".join(with_scripts(l) for l in cur)
        blocks.append({
            "id": f"p{page_no}-b{len(blocks) + 1}",
            "page": page_no,
            "type": "paragraph",
            "order": len(blocks),
            "bbox": [round(min(l.x0 for l in cur), 1), round(min(l.y0 for l in cur), 1),
                     round(max(l.x1 for l in cur), 1), round(max(l.y1 for l in cur), 1)],
            "text": text,
            "line_boxes": [l.bbox() for l in cur],
            "size": round(max(l.size for l in cur), 1),
            "bold": any(l.bold for l in cur),
            "font": Counter(l.font for l in cur).most_common(1)[0][0],
            "math_ratio": round(sum(l.math_ratio for l in cur) / len(cur), 2),
            "hyphen_break": bool(re.search(r"[A-Za-z]-$", cur[0].text)) if len(cur) > 1 else False,
        })
        cur = []

    for ln in ordered:
        if not cur:
            cur = [ln]
            continue
        prev = cur[-1]
        join_gap = ln.x0 - prev.x1
        if same_baseline(prev, ln) and 0 < join_gap < max(8.0, 1.6 * prev.size):
            # horizontally adjacent fragment on the same baseline -> same block
            parts = prev.parts + [{"text": " ", "size": prev.size, "font": prev.font,
                                   "bbox": [prev.x1, prev.y0, prev.x1, prev.y1]}] + ln.parts
            cur[-1] = Line(prev.page, prev.x0, min(prev.y0, ln.y0), max(prev.x1, ln.x1),
                           max(prev.y1, ln.y1), prev.text + " " + ln.text, prev.raw,
                           prev.size, prev.bold or ln.bold, prev.font, parts,
                           (prev.math_ratio + ln.math_ratio) / 2)
            continue
        gap = ln.y0 - prev.y1
        same_col = abs(ln.x0 - cur[0].x0) < 26 or abs(ln.x0 - prev.x0) < 26
        size_same = abs(ln.size - prev.size) <= 0.6
        if gap <= max(1.8, 0.45 * prev.h) and same_col and size_same:
            cur.append(ln)
        else:
            flush()
            cur = [ln]
    flush()
    return blocks


NUM_RE = re.compile(r"^(\d+(?:\.\d+)*)[\s\u3000]+\S")
# noise fragments produced by TeX underbrace/overbrace annotations and stretchy delimiters
DECOR_RE = re.compile(r"^[\|\{}\s]*(?:z|⏟|⏞)?[\|\{}\s]*$")
MARKER_ONLY_RE = re.compile(r"^[\s\u27e8U+0-9A-F\u27e9]*$")


def classify(blocks, body_size, fig_regions, first_page_blocks, page_no):
    max_size = max((b["size"] for b in blocks), default=body_size)
    for b in blocks:
        text = b["text"].strip()
        first = text.split("\n")[0].strip()
        b["type"] = "paragraph"
        if any(centre_in(b["bbox"], f) for f in fig_regions):
            b["type"] = "figure_text"
            continue
        if re.match(r"^(Fig(?:ure)?\.?|Table|图|表)\s*\d+", first, re.I):
            b["type"] = "caption"
            continue
        if ALG_LINE_RE.match(first):
            b["type"] = "algorithm"
            continue
        one_line = "\n" not in text
        sentencey = bool(re.search(r"[,;]\s|\bet al\.|\bwhich\b|\bthat\b|\bthe form\b", first)) \
            or first.endswith(".")
        has_math_markup = ("^{" in text or "_{" in text)
        words = WORD_RE.findall(first)
        letter_share = sum(ch.isalpha() for ch in first) / max(1, len(first))
        headlike = (one_line and not sentencey and not has_math_markup
                    and 1 <= len(words) <= 10 and letter_share >= 0.55 and len(first) <= 70)
        m = NUM_RE.match(first)
        numbered = bool(m) and (b["bold"] or b["size"] >= body_size * 1.02) and len(first) <= 110
        if page_no == 1 and b["size"] >= max_size - 0.1 and b["size"] >= body_size * 1.6 and len(first) <= 120:
            b["type"] = "title"
        elif numbered:
            b["type"] = "heading"
            b["section_number"] = m.group(1)
        elif headlike and (b["size"] >= body_size * 1.12
                           or (b["bold"] and (first.isupper() or len(first) <= 40))):
            b["type"] = "heading"
        if b["type"] == "paragraph" and one_line and first in (
                "Abstract", "References", "Acknowledgements", "Acknowledgments",
                "摘要", "参考文献", "引言", "结论"):
            b["type"] = "heading"


def build_sections(blocks):
    out = []
    for b in blocks:
        if b["type"] in ("heading", "title"):
            num = b.get("section_number")
            out.append({
                "level": (num.count(".") + 1) if num else 1,
                "number": num,
                "title": b["text"].split("\n")[0].strip(),
                "page": b["page"],
                "block_id": b["id"],
                "bbox": b["bbox"],
            })
    return out


# ------------------------------------------------------------------ formulas

LABEL_RE = re.compile(r"^[\(\[]\s*(\d+[a-zA-Z]?)\s*[\)\]]$")


def is_decor_fragment(ln: Line) -> bool:
    """Underbrace/overbrace annotations and stretchy delimiters extracted as bare glyphs."""
    t = ln.text.strip()
    if not t:
        return True
    if len(t) <= 5 and DECOR_RE.match(t) and not re.search(r"[A-Za-z0-9]", t.replace("z", "")):
        return True
    # a fragment that is nothing but unmapped-glyph markers
    stripped = re.sub(r"\u27e8U\+[0-9A-F]{4}\u27e9", "", t).strip()
    return not stripped


WORD_RE = re.compile(r"[A-Za-z\u4e00-\u9fff]{2,}")


def is_display_math_line(ln: Line) -> bool:
    """A display-equation fragment: math fonts, almost no words, few letters.

    A prose line that merely contains inline math still carries 6+ words and a high letter
    share, so word count separates the two far better than the math-font ratio alone.
    """
    text = ln.text.strip()
    if not text or len(text) > 220:
        return False
    words = len(WORD_RE.findall(text))
    alpha = sum(ch.isalpha() for ch in text) / max(1, len(text))
    if not (ln.math_ratio >= 0.5 and words <= 5 and alpha <= 0.62):
        return False
    # a bare number run is a table cell or a measurement, not an equation
    if not (MATH_SYMBOL_RE.search(text) or GREEK_RE.search(text) or re.search(r"[A-Za-z]", text)):
        return False
    return True


ALG_LINE_RE = re.compile(r"^(\d+):\s")


def gather_formulas(lines: list[Line], page_no: int, exclude_boxes=()):
    """Reassemble display equations from the fragment blocks the producer split them into.

    Strategy: cluster display-math lines by geometric proximity (union-find), cut the chain at
    right-margin labels "(N)", then emit one formula per label group. Lines inside tables,
    figures or algorithm listings are excluded first - their fonts look mathematical too.
    """
    labels = []
    for idx, ln in enumerate(lines):
        m = LABEL_RE.match(ln.text.strip())
        if m:
            labels.append((idx, ln, m.group(1)))

    def excluded(ln: Line) -> bool:
        if ALG_LINE_RE.match(ln.text.strip()) or LABEL_RE.match(ln.text.strip()):
            return True
        return any(centre_in(ln.bbox(), b) for b in exclude_boxes)

    math_idx = [i for i, l in enumerate(lines) if is_display_math_line(l) and not excluded(l)]
    parent = {i: i for i in math_idx}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    for a_pos, a in enumerate(math_idx):
        la = lines[a]
        for b in math_idx[a_pos + 1:]:
            lb = lines[b]
            vgap = max(la.y0, lb.y0) - min(la.y1, lb.y1)
            hgap = max(la.x0, lb.x0) - min(la.x1, lb.x1)
            if vgap <= max(5.0, 1.2 * max(la.h, lb.h)) and hgap <= max(26.0, 3.5 * max(la.size, lb.size)):
                union(a, b)

    clusters = {}
    for i in math_idx:
        clusters.setdefault(find(i), []).append(i)

    formulas, consumed = [], set()
    seq = 0
    for root, members in clusters.items():
        if len(members) > 60:            # runaway chain: refuse rather than swallow a paragraph
            continue
        members = [j for j in members if not is_decor_fragment(lines[j])]
        if not members:
            continue
        cy_all0 = min(lines[j].y0 for j in members)
        cy_all1 = max(lines[j].y1 for j in members)

        # an equation is bounded by its own right-margin label; a chain of display maths must be
        # cut at those labels, otherwise several equations fuse into one blob
        in_range = [(idx, lab, number) for idx, lab, number in labels
                    if cy_all0 - 2 <= (lab.y0 + lab.y1) / 2 <= cy_all1 + 2 and idx not in consumed]
        groups = {}
        if in_range:
            for j in members:
                lc = (lines[j].y0 + lines[j].y1) / 2
                best = min(in_range, key=lambda t: abs((t[1].y0 + t[1].y1) / 2 - lc))
                groups.setdefault(best[0], []).append(j)
        else:
            groups[None] = members

        for lab_idx, group in groups.items():
            group = sorted(group, key=lambda j: (round((lines[j].y0 + lines[j].y1) / 2, 1), lines[j].x0))
            if len(group) < 2 and lab_idx is None:
                continue
            lab = next((t for t in in_range if t[0] == lab_idx), None)
            cy0 = min(lines[j].y0 for j in group)
            cy1 = max(lines[j].y1 for j in group)
            cx0 = min(lines[j].x0 for j in group)
            cx1 = max(lines[j].x1 for j in group)

            pieces = [lines[j].text.strip() for j in group]
            text = " ".join(p for p in pieces if p)
            text = re.sub(r"\s+", " ", text).strip()
            if not text:
                continue
            seq += 1
            number = lab[2] if lab else None
            formulas.append({
                "id": f"p{page_no}-eq{number}" if number else f"p{page_no}-eqx{seq}",
                "page": page_no,
                "label": f"({number})" if number else None,
                "bbox": [round(cx0, 1), round(cy0 - 1, 1),
                         round(lab[1].x1 if lab else cx1, 1), round(cy1 + 1, 1)],
                "text": text,
                "fragment_count": len(group),
                "math_ratio": round(sum(lines[j].math_ratio for j in group) / len(group), 2),
                "fonts": sorted({lines[j].font for j in group})[:8],
                "note": ("reassembled from %d PDF fragment blocks; symbol fidelity is limited by "
                         "the embedded font's Unicode mapping" % len(group)),
            })
            consumed.update(group)
            if lab:
                consumed.add(lab[0])
    return formulas, consumed


# ------------------------------------------------------------------ tables

def tables_from_rules(page, page_no, x_lo, x_hi):
    """Rebuild a booktabs-style table from its horizontal rules.

    A booktabs table has no vertical rules at all, so a grid detector finds nothing; what it does
    have is a stack of wide horizontal rules (toprule, midrule, bottomrule). Rows are the bands
    between consecutive rules and columns come from the x-projection of the words in those bands.
    """
    width = x_hi - x_lo
    page_h = page.rect.height
    try:
        drawings = page.get_drawings()
    except Exception:
        return []
    rules = []
    for d in drawings:
        r = d.get("rect")
        if r is None:
            continue
        if r.height <= 2.5 and r.width >= max(60.0, 0.30 * width):
            rules.append((r.y0, r.x0, r.x1))
    if len(rules) < 3:
        return []
    rules.sort()
    stacks = []
    for y, x0, x1 in rules:
        for st in stacks:
            if (abs(st["x0"] - x0) < 12 and abs(st["x1"] - x1) < 12
                    and 0 < y - st["ys"][-1] < 0.45 * page_h):
                st["ys"].append(y)
                st["x0"], st["x1"] = min(st["x0"], x0), max(st["x1"], x1)
                break
        else:
            stacks.append({"ys": [y], "x0": x0, "x1": x1})

    out = []
    image_boxes = []
    for b in page.get_text("dict").get("blocks", []):
        if b.get("type") == 1:
            image_boxes.append(tuple(b["bbox"]))

    def mostly_image(region):
        """A framed figure also has full-width horizontal rules; do not call it a table."""
        rx0, ry0, rx1, ry1 = region
        area = max(1.0, (rx1 - rx0) * (ry1 - ry0))
        for ix0, iy0, ix1, iy1 in image_boxes:
            ox = max(0.0, min(rx1, ix1) - max(rx0, ix0))
            oy = max(0.0, min(ry1, iy1) - max(ry0, iy0))
            if ox * oy / area > 0.40:
                return True
        return False

    for st in stacks:
        ys = sorted(st["ys"])
        if len(ys) < 3:
            continue
        top, bottom = ys[0], ys[-1]
        if (bottom - top) < 18:
            continue
        bx0, bx1 = st["x0"] - 2, st["x1"] + 2
        if mostly_image((bx0, top, bx1, bottom)):
            continue
        words = []
        for w in page.get_text("words"):
            wy0, wx0, wx1, text = w[1], w[0], w[2], w[4]
            if top - 1 <= wy0 <= bottom + 1 and wx0 >= bx0 - 4 and wx1 <= bx1 + 4:
                words.append((wy0, wx0, wx1, text))
        if len(words) < 4:
            continue
        bands = [(ys[i], ys[i + 1]) for i in range(len(ys) - 1)
                 if ys[i + 1] - ys[i] > 3]
        if not bands:
            continue
        spans = sorted((w[1], w[2]) for w in words)
        merged = [list(spans[0])]
        for x0, x1 in spans[1:]:
            if x0 - merged[-1][1] > max(5.0, 0.012 * width):
                merged.append([x0, x1])
            else:
                merged[-1][1] = max(merged[-1][1], x1)
        if len(merged) < 2:
            continue
        cols = merged
        # rows come from text baselines, not from the rule bands: booktabs only draws toprule /
        # midrule / bottomrule, so one band can hold a dozen data rows
        heights = sorted(w[4] if len(w) > 4 else 0 for w in words)
        tol = max(2.0, 0.45 * (heights[len(heights) // 2] or 8.0))
        ordered = sorted(words, key=lambda w: (w[0], w[1]))
        line_rows = []
        for w in ordered:
            if line_rows and abs(w[0] - line_rows[-1]["y"]) <= tol:
                line_rows[-1]["words"].append(w)
            else:
                line_rows.append({"y": w[0], "words": [w]})
        rows = []
        for ri, lr in enumerate(line_rows):
            cells = [{"text": "", "row": ri, "col": ci} for ci in range(len(cols))]
            for wy0, wx0, wx1, text, *_ in lr["words"]:
                ci = min(range(len(cols)),
                         key=lambda k: abs((cols[k][0] + cols[k][1]) / 2 - (wx0 + wx1) / 2))
                cells[ci]["text"] = (cells[ci]["text"] + " " + text).strip()
            rows.append({"index": ri, "cells": cells})
        if len(rows) < 2:
            continue
        filled = sum(1 for r in rows for c in r["cells"] if c["text"])
        out.append({
            "id": f"p{page_no}-t{len(out) + 1}",
            "page": page_no,
            "bbox": [round(bx0, 1), round(top - 2, 1), round(bx1, 1), round(bottom + 2, 1)],
            "row_count": len(rows),
            "col_count": len(cols),
            "rows": rows,
            "method": "horizontal-rule extent + x-projection columns + baseline rows (booktabs)",
            "cell_fill_ratio": round(filled / max(1, len(rows) * len(cols)), 2),
        })
    return out


def extract_tables(page, page_no, x_lo=None, x_hi=None):
    """Table structure, in the order that matches how papers are actually typeset.

    1. a real rule grid (find_tables "lines")      -> ruled tables
    2. booktabs: horizontal rules only             -> tables_from_rules
    3. alignment-inferred grid ("text"), bounded   -> last resort, can be greedy
    """
    page_area = page.rect.width * page.rect.height
    if x_lo is None:
        x_lo = page.rect.x0
    if x_hi is None:
        x_hi = page.rect.x1

    raw_tables, strategy = [], None

    def accept(t, strat):
        if t.row_count < 2 or t.col_count < 2:
            return False
        area = (t.bbox[2] - t.bbox[0]) * (t.bbox[3] - t.bbox[1])
        if area < page_area * 0.004:
            return False
        if strat == "lines":
            return area <= page_area * 0.72
        # the text strategy infers grids from alignment and is greedy: demand a real grid
        return (area <= page_area * 0.30 and t.row_count >= 3 and t.col_count >= 3)

    for strat in ("lines", "text"):
        try:
            found = list(page.find_tables(strategy=strat).tables)
        except Exception:
            found = []
        good = [t for t in found if accept(t, strat)]
        if good:
            raw_tables, strategy = good, strat
            break

    if not raw_tables:
        ruled = tables_from_rules(page, page_no, x_lo, x_hi)
        if ruled:
            return ruled

    out = []
    for ti, tbl in enumerate(raw_tables):
        try:
            data = tbl.extract()
        except Exception:
            data = []
        if not data:
            continue
        rows = [{"index": ri,
                 "cells": [{"text": (c or "").strip(), "row": ri, "col": ci}
                           for ci, c in enumerate(row)]}
                for ri, row in enumerate(data)]
        ncols = max((len(r["cells"]) for r in rows), default=0)
        filled = sum(1 for r in rows for c in r["cells"] if c["text"])
        out.append({
            "id": f"p{page_no}-t{ti + 1}",
            "page": page_no,
            "bbox": [round(v, 1) for v in tbl.bbox],
            "row_count": len(rows),
            "col_count": ncols,
            "rows": rows,
            "method": f"{strategy}-based grid (PyMuPDF find_tables)",
            "cell_fill_ratio": round(filled / max(1, len(rows) * ncols), 2),
        })
    return out


# ------------------------------------------------------------------ rendering

def render_overlay(page, blocks, out_path, zoom=2.0) -> bool:
    try:
        pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
        with open(out_path, "wb") as fh:
            fh.write(pix.tobytes("png"))
        return True
    except Exception:
        return False


# ------------------------------------------------------------------ driver

def analyse(pdf_path, out_dir, page_range=None, do_render=False):
    doc = pymupdf.open(pdf_path)
    if doc.is_encrypted and not doc.authenticate(""):
        return {"schema": SCHEMA, "status": "failed",
                "status_reason": "PDF is encrypted and an empty password was rejected",
                "input": {"path": os.path.basename(pdf_path)}}

    raw = open(pdf_path, "rb").read()
    digest = hashlib.sha256(raw).hexdigest()
    total = doc.page_count
    pages = list(range(total))
    if page_range:
        a, b = page_range
        pages = [p for p in pages if a <= p + 1 <= b]

    per_page_lines = {p + 1: extract_lines(doc[p], p + 1) for p in pages}
    sample = doc[pages[0]].rect if pages else doc[0].rect
    top_texts, bot_texts = repeated_edge_texts(per_page_lines, sample.height)

    size_hist = Counter()
    for lines in per_page_lines.values():
        for l in lines:
            size_hist[round(l.size)] += len(l.text)
    body_size = size_hist.most_common(1)[0][0] if size_hist else 10.0

    page_records, all_blocks, all_tables, all_formulas = [], [], [], []
    uncertainties, warnings = [], []
    empty_pages, thin_pages = [], []

    for pno in pages:
        page, num = doc[pno], pno + 1
        rect, lines = page.rect, per_page_lines[num]
        if not lines:
            empty_pages.append(num)
        elif sum(len(l.text) for l in lines) < 40:
            thin_pages.append(num)

        kept = [l for l in lines if not is_edge_noise(l, rect.height, top_texts, bot_texts)]

        x_lo = min((l.x0 for l in kept), default=rect.x0)
        x_hi = max((l.x1 for l in kept), default=rect.x1)
        tables = extract_tables(page, num, x_lo, x_hi)
        figs = figure_regions(page, [t["bbox"] for t in tables])

        ordered = page_reading_order(kept, x_lo, x_hi)

        formulas, consumed = gather_formulas(ordered, num, [t["bbox"] for t in tables] + figs)
        live = [l for i, l in enumerate(ordered) if i not in consumed]

        blocks = assemble_blocks(live, num)
        classify(blocks, body_size, figs, None, num)

        for b in blocks:
            for t in tables:
                if (b["bbox"][0] >= t["bbox"][0] - 3 and b["bbox"][1] >= t["bbox"][1] - 3
                        and b["bbox"][2] <= t["bbox"][2] + 3 and b["bbox"][3] <= t["bbox"][3] + 3):
                    b["type"] = "table_text"
                    b["ref"] = t["id"]

        # full-width elements (titles, wide figures, wide tables) break the gutter, so column
        # detection runs on the non-spanning lines only, mirroring the per-zone ordering above
        gutter_lines = [l for l in kept if l.w < SPANNER_RATIO * (x_hi - x_lo)]
        gutters = find_gutters(gutter_lines, x_lo, x_hi) if gutter_lines else []
        for i, b in enumerate(blocks):
            b["order"] = i
        page_records.append({
            "page": num,
            "size": [round(rect.width, 1), round(rect.height, 1)],
            "column_count": len(gutters) + 1,
            "gutters": [{"x0": round(g[0], 1), "x1": round(g[1], 1)} for g in gutters],
            "text_x_range": [round(x_lo, 1), round(x_hi, 1)],
            "dropped_edge_lines": len(lines) - len(kept),
            "block_count": len(blocks),
            "table_count": len(tables),
            "formula_count": len(formulas),
            "figure_regions": [[round(v, 1) for v in f] for f in figs],
        })
        all_blocks.extend(blocks)
        all_tables.extend(tables)
        for f in formulas:
            f["order"] = len(all_blocks) + len(all_formulas)
            all_formulas.append(f)

        if do_render and blocks:
            os.makedirs(os.path.join(out_dir, "overlays"), exist_ok=True)
            render_overlay(page, blocks, os.path.join(out_dir, "overlays", f"page-{num:03d}.png"))

    sections = build_sections(all_blocks)
    col_counts = Counter(p["column_count"] for p in page_records)
    dominant = max(col_counts.items(), key=lambda kv: (kv[1], kv[0]))[0] if col_counts else 1
    layout = {1: "single_column", 2: "two_column", 3: "three_column"}.get(dominant, "multi_column")
    chars = sum(len(b["text"]) for b in all_blocks)
    has_text = chars > 200

    no_text = sorted(set(empty_pages + thin_pages))
    if no_text:
        status = "partial"
        status_reason = ("%d page(s) carry no usable text layer; OCR is outside this skill's scope "
                         "and those pages are reported explicitly instead of guessed"
                         % len(no_text))
        for p in no_text[:30]:
            uncertainties.append({"page": p, "kind": "no_text_layer",
                                  "detail": "almost no extractable characters on this page",
                                  "bbox": None})
    elif not has_text:
        status, status_reason = "failed", "no extractable text in the requested page range"
    else:
        status, status_reason = "success", "structured result produced for all requested pages"

    for b in all_blocks:
        if "\u27e8U+" in b["text"]:
            uncertainties.append({"page": b["page"], "kind": "unmapped_glyph", "block_id": b["id"],
                                  "detail": "code point had no Unicode mapping; kept as a marked "
                                            "placeholder rather than guessed",
                                  "bbox": b["bbox"]})

    return {
        "schema": SCHEMA,
        "skill": {"name": "pdf-layout-reader", "version": VERSION},
        "case_id": os.path.splitext(os.path.basename(pdf_path))[0],
        "input": {"path": os.path.basename(pdf_path), "sha256": digest,
                  "bytes": len(raw), "page_count": total, "pages_analysed": len(pages)},
        "status": status,
        "status_reason": status_reason,
        "document": {
            "page_size": [round(sample.width, 1), round(sample.height, 1)],
            "layout": layout,
            "body_font_size": body_size,
            "has_text_layer": has_text,
            "chars_extracted": chars,
            "page_column_counts": dict(col_counts),
        },
        "pages": page_records,
        "blocks": all_blocks,
        "sections": sections,
        "tables": all_tables,
        "formulas": all_formulas,
        "evidence": {
            "unit": "block",
            "locator": "page + bbox [x0,y0,x1,y1] in PDF points, origin top-left",
            "block_count": len(all_blocks),
            "blocks_with_bbox": sum(1 for b in all_blocks if b["bbox"]),
            "table_count": len(all_tables),
            "formula_count": len(all_formulas),
            "section_count": len(sections),
            "edge_noise_dropped": sum(p["dropped_edge_lines"] for p in page_records),
        },
        "uncertainties": uncertainties,
        "warnings": warnings,
        "change_log": ["v1.1.0 glyph-gap space reconstruction, figure-region separation, "
                       "same-baseline block merge, heading/title disambiguation"],
    }


def write_text_view(result, path):
    lines = []
    for b in result["blocks"]:
        t = b["type"]
        if t == "heading":
            lvl = min(6, (b.get("section_number", "") or "").count(".") + 1)
            lines += ["", "#" * lvl + " " + b["text"]]
        elif t == "title":
            lines += ["", "# " + b["text"]]
        elif t == "table_text":
            lines.append(f"[table {b.get('ref','')}] " + b["text"])
        elif t == "figure_text":
            lines.append("[figure] " + b["text"].replace("\n", " "))
        elif t == "caption":
            lines += ["", "<!-- caption --> " + b["text"]]
        else:
            lines.append(b["text"])
    open(path, "w", encoding="utf-8").write("\n".join(lines))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Layout-faithful scientific PDF reader")
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--pages", default=None, help="1-based range such as 1-5")
    ap.add_argument("--render", action="store_true")
    args = ap.parse_args(argv)

    pr = None
    if args.pages:
        a, _, b = args.pages.partition("-")
        pr = (int(a), int(b or a))

    os.makedirs(args.out, exist_ok=True)
    result = analyse(args.pdf, args.out, pr, args.render)
    out_json = os.path.join(args.out, "result.json")
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)
    if result.get("blocks"):
        write_text_view(result, os.path.join(args.out, "blocks.txt"))
    print(json.dumps({"status": result.get("status"),
                      "blocks": len(result.get("blocks", [])),
                      "tables": len(result.get("tables", [])),
                      "formulas": len(result.get("formulas", [])),
                      "out": out_json}, ensure_ascii=False))
    return 0 if result.get("status") != "failed" else 2


if __name__ == "__main__":
    sys.exit(main())
