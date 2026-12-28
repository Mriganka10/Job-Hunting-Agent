"""Cover letters as PDF and Word files, laid out like a printed business letter."""

from __future__ import annotations

import io
import re
from xml.sax.saxutils import escape


def _paragraphs(text: str) -> list[str]:
    return [block.strip() for block in re.split(r"\n\s*\n", str(text or "").strip()) if block.strip()]


def _font() -> str:
    """Helvetica covers English and most Latin text; a Unicode font is used when one is installed."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    for path in ("/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            pdfmetrics.registerFont(TTFont("LetterFont", path))
            return "LetterFont"
        except Exception:
            continue
    return "Helvetica"


def pdf_bytes(text: str, title: str = "Cover letter") -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

    font = _font()
    style = ParagraphStyle("letter", fontName=font, fontSize=11, leading=15.5, spaceAfter=9)
    story = []
    for block in _paragraphs(text):
        story.append(Paragraph(escape(block).replace("\n", "<br/>"), style))
    story.append(Spacer(1, 2 * mm))
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=25 * mm, rightMargin=25 * mm, topMargin=25 * mm, bottomMargin=22 * mm,
                      title=title, author="").build(story)
    return buffer.getvalue()


def docx_bytes(text: str) -> bytes:
    from docx import Document
    from docx.shared import Pt

    document = Document()
    document.styles["Normal"].font.size = Pt(11)
    for block in _paragraphs(text):
        paragraph = document.add_paragraph()
        lines = block.split("\n")
        for index, line in enumerate(lines):
            run = paragraph.add_run(line.strip())
            if index < len(lines) - 1:
                run.add_break()
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()
