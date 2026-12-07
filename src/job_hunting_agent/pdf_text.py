"""Reading order for two-column PDFs, and OCR for scanned PDFs.

Two-column resumes (a sidebar next to a main column) are the most common
design from resume builders. Many of them write text row by row across both
columns, so plain extraction mixes the sidebar into the experience bullets.
``column_page_text`` finds the empty vertical strip (gutter) between the
columns and reads the left column, then the right one. Lines that cross the
gutter, such as a full-width header, split the page into bands that keep their
place.

``ocr_page_text`` reads a page with Tesseract when the PDF has no text layer
(a scanned or photographed resume). Tesseract's page-layout analysis already
returns columns in reading order.

Both functions return an empty string when they cannot help, and the caller
falls back to the existing extraction.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from statistics import median

OCR_DPI = 300
OCR_TIMEOUT_SECONDS = 40
OCR_MAX_PAGES = 4
# Bullet glyphs that OCR reads as other characters at the start of a line.
_OCR_BULLET_RE = re.compile(r"^\s*(?:[•¢«»*·°©®]|e(?=\s+[A-Z])|o(?=\s+[A-Z])|-)\s+")


@dataclass
class Segment:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str
    height: float
    words: int


# ---------------------------------------------------------------- columns
def column_page_text(page, *, first_page: bool = False) -> str:
    """Text of a PyMuPDF page in column reading order, or "" when it is not multi-column."""
    try:
        words = page.get_text("words")
    except Exception:
        return ""
    width = float(page.rect.width)
    height = float(page.rect.height)
    segments = _segments(words)
    if len(segments) < 8 or width <= 0:
        return ""
    gutter = _find_gutter(segments, width)
    if gutter is None:
        return ""
    ordered = _column_order(segments, gutter)
    if first_page:
        ordered = _title_first(ordered, height)
    return "\n".join(segment.text for segment in ordered)


def _segments(words) -> list[Segment]:
    """Group words into rows by baseline, then split rows at wide horizontal gaps."""
    items = [(float(w[0]), float(w[1]), float(w[2]), float(w[3]), str(w[4])) for w in words if str(w[4]).strip()]
    if not items:
        return []
    items.sort(key=lambda w: ((w[1] + w[3]) / 2, w[0]))
    rows: list[list[tuple]] = []
    for word in items:
        centre = (word[1] + word[3]) / 2
        h = max(1.0, word[3] - word[1])
        if rows:
            row = rows[-1]
            row_centre = sum((w[1] + w[3]) / 2 for w in row) / len(row)
            if abs(centre - row_centre) <= 0.45 * h:
                row.append(word)
                continue
        rows.append([word])
    segments: list[Segment] = []
    for row in rows:
        row.sort(key=lambda w: w[0])
        heights = [w[3] - w[1] for w in row]
        h = max(1.0, median(heights))
        current = [row[0]]
        for word in row[1:]:
            gap = word[0] - current[-1][2]
            if gap > max(14.0, 1.6 * h):
                segments.append(_segment(current))
                current = [word]
            else:
                current.append(word)
        segments.append(_segment(current))
    return segments


def _segment(words) -> Segment:
    return Segment(
        x0=min(w[0] for w in words), y0=min(w[1] for w in words),
        x1=max(w[2] for w in words), y1=max(w[3] for w in words),
        text=" ".join(w[4] for w in words),
        height=median([w[3] - w[1] for w in words]),
        words=len(words),
    )


def _find_gutter(segments: list[Segment], width: float) -> float | None:
    """x position of an empty vertical strip with real content on both sides."""
    narrow = [s for s in segments if (s.x1 - s.x0) < 0.62 * width]
    if len(narrow) < 8:
        return None
    bins = int(width) + 1
    covered = [0] * bins
    for s in narrow:
        for x in range(max(0, int(s.x0)), min(bins, int(s.x1) + 1)):
            covered[x] += 1
    total_chars = sum(len(s.text) for s in segments) or 1
    best: tuple[float, float] | None = None
    x = int(0.15 * width)
    end = int(0.85 * width)
    while x < end:
        if covered[x]:
            x += 1
            continue
        start = x
        while x < end and not covered[x]:
            x += 1
        if x - start < 8:
            continue
        mid = (start + x) / 2
        left = [s for s in narrow if s.x1 <= mid]
        right = [s for s in narrow if s.x0 >= mid]
        left_chars = sum(len(s.text) for s in left)
        right_chars = sum(len(s.text) for s in right)
        # A real column holds prose or lists, not only right-aligned dates:
        # both sides need several lines, multi-word lines and a fair share of text.
        if (
            len(left) >= 5 and len(right) >= 5
            and left_chars >= 0.12 * total_chars and right_chars >= 0.12 * total_chars
            and sum(s.words >= 3 for s in left) >= 2 and sum(s.words >= 3 for s in right) >= 2
            and _overlaps_vertically(left, right)
        ):
            balance = min(left_chars, right_chars)
            if best is None or balance > best[1]:
                best = (mid, balance)
    return best[0] if best else None


def _overlaps_vertically(left: list[Segment], right: list[Segment]) -> bool:
    """Columns sit side by side: their vertical extents mostly overlap."""
    top = max(min(s.y0 for s in left), min(s.y0 for s in right))
    bottom = min(max(s.y1 for s in left), max(s.y1 for s in right))
    span = max(max(s.y1 for s in left), max(s.y1 for s in right)) - min(min(s.y0 for s in left), min(s.y0 for s in right))
    return span > 0 and (bottom - top) / span >= 0.4


def _column_order(segments: list[Segment], gutter: float) -> list[Segment]:
    ordered: list[Segment] = []
    left: list[Segment] = []
    right: list[Segment] = []

    def flush() -> None:
        ordered.extend(sorted(left, key=lambda s: (s.y0, s.x0)))
        ordered.extend(sorted(right, key=lambda s: (s.y0, s.x0)))
        left.clear()
        right.clear()

    for segment in sorted(segments, key=lambda s: (s.y0, s.x0)):
        if segment.x1 <= gutter:
            left.append(segment)
        elif segment.x0 >= gutter:
            right.append(segment)
        else:  # crosses the gutter: a full-width header or divider line
            flush()
            ordered.append(segment)
    flush()
    return ordered


def _title_first(segments: list[Segment], page_height: float) -> list[Segment]:
    """Move the candidate's name (largest text near the top) to the start."""
    if not segments:
        return segments
    typical = median([s.height for s in segments])
    candidates = [
        s for s in segments
        if s.y0 <= 0.3 * page_height and 2 <= s.words <= 5 and s.height >= 1.3 * typical
        and re.fullmatch(r"[A-Za-z][A-Za-z.' -]+", s.text.strip())
    ]
    if not candidates:
        return segments
    title = max(candidates, key=lambda s: s.height)
    # Keep a role line written right under the name (for example "Data Analyst").
    follower = next((s for s in segments if s is not title and 0 <= s.y0 - title.y1 <= 2.2 * title.height
                     and abs(s.x0 - title.x0) <= 12 and s.words <= 6), None)
    front = [title] + ([follower] if follower else [])
    return front + [s for s in segments if all(s is not f for f in front)]


# -------------------------------------------------------------------- OCR
def ocr_available() -> bool:
    if os.getenv("JOB_AGENT_RESUME_OCR", "on").strip().lower() in {"off", "false", "0", "disabled"}:
        return False
    return shutil.which("tesseract") is not None


def ocr_page_text(page, *, first_page: bool = False) -> str:
    """OCR one PyMuPDF page. Returns "" when OCR is unavailable or fails."""
    if not ocr_available():
        return ""
    try:
        import pymupdf

        pixmap = page.get_pixmap(dpi=OCR_DPI, colorspace=pymupdf.csGRAY, alpha=False)
        image = pixmap.tobytes("png")
        result = subprocess.run(
            [shutil.which("tesseract") or "tesseract", "stdin", "stdout", "--psm", "3", "-l", "eng", "tsv"],
            input=image, capture_output=True, timeout=OCR_TIMEOUT_SECONDS, check=False,
        )
    except (subprocess.TimeoutExpired, OSError, RuntimeError, ValueError):
        return ""
    if result.returncode != 0:
        return ""
    return _tsv_to_text(result.stdout.decode("utf-8", "replace"), page_height_px=pixmap.height, first_page=first_page)


def _tsv_to_text(tsv: str, *, page_height_px: int, first_page: bool) -> str:
    lines: dict[tuple[int, int, int], list[tuple[str, int, int, int, int]]] = {}
    order: list[tuple[int, int, int]] = []
    for row in tsv.splitlines()[1:]:
        parts = row.split("\t")
        if len(parts) < 12 or parts[0] != "5":
            continue
        text = parts[11].strip()
        try:
            confidence = float(parts[10])
        except ValueError:
            confidence = -1
        if not text or confidence < 20:
            continue
        key = (int(parts[2]), int(parts[3]), int(parts[4]))  # block, paragraph, line
        if key not in lines:
            lines[key] = []
            order.append(key)
        lines[key].append((text, int(parts[6]), int(parts[7]), int(parts[8]), int(parts[9])))
    segments: list[Segment] = []
    blocks: list[int] = []
    for key in order:
        words = lines[key]
        segments.append(Segment(
            x0=min(w[1] for w in words), y0=min(w[2] for w in words),
            x1=max(w[1] + w[3] for w in words), y1=max(w[2] + w[4] for w in words),
            text=_OCR_BULLET_RE.sub("• ", " ".join(w[0] for w in words)),
            height=median([w[4] for w in words]), words=len(words),
        ))
        blocks.append(key[0])
    if first_page and segments:
        reordered = _title_first(segments, page_height_px)
        if reordered[0] is not segments[0]:
            return "\n".join(s.text for s in reordered)
    output: list[str] = []
    previous_block = None
    for block, segment in zip(blocks, segments):
        if previous_block is not None and block != previous_block:
            output.append("")
        output.append(segment.text)
        previous_block = block
    return "\n".join(output)
