"""The college's summary report as PDF and Excel: by programme and batch, then the yearly totals for NIRF."""

from __future__ import annotations

from typing import Any

from .readiness import LEVEL_NAMES, LEVELS


def _money(value: Any) -> str:
    if value is None:
        return ""
    amount = float(value)
    return f"₹{amount / 100000:.2f} lakh" if amount >= 100000 else f"₹{amount:,.0f}"


def _pct(value: Any) -> str:
    return "" if value is None else f"{value:g}%"


def _salary(line: dict[str, Any], basis: str) -> str:
    return _money(line["median_total"] if basis == "total" else line["median_fixed"])


def tables(data: dict[str, Any]) -> dict[str, list[list[Any]]]:
    basis = data.get("salary_basis") or "total"
    head = ["Programme", "Batch", "Students", *[LEVEL_NAMES[level] for level in LEVELS], "Average score", "Active in 7 days",
            "On follow-up", "Graduating", "Placed", "Placement %", "Higher studies", "Higher studies %", "Median fixed pay",
            "Median fixed + variable", "Offer conversion %"]
    lines = []
    for line in [*data["lines"], data["total"]]:
        lines.append([line["programme"], line["batch"], line["students"], *[line["levels"][level] for level in LEVELS],
                      "" if line["average_score"] is None else line["average_score"], line["active_7"], line["follow_up"],
                      line["graduating"], line["placed"], _pct(line["placement_percent"]), line["higher_studies"],
                      _pct(line["higher_studies_percent"]), _money(line["median_fixed"]), _money(line["median_total"]),
                      _pct(line["offer_conversion_percent"])])
    years = [["Year", "Programme", "Graduating", "Placed", "Placement %", "Higher studies", "Higher studies %",
              "Median salary (" + ("fixed + variable" if basis == "total" else "fixed") + ")", "NIRF placement and higher studies (of 40)", "Source"]]
    for item in data["years"]:
        years.append([item["year"], item["programme"], item["graduating"], item["placed"], _pct(item["placement_percent"]),
                      item["higher_studies"], _pct(item["higher_studies_percent"]), _salary(item, basis),
                      "" if item["nirf_marks"] is None else item["nirf_marks"], "Uploaded" if item["source"] == "upload" else "Season closed"])
    return {"summary": [head, *lines], "years": years}


def excel(data: dict[str, Any], college: str) -> bytes:
    from .xlsx_writer import workbook

    parts = tables(data)
    sheets = [("Summary", [[f"{college}: placement summary"], [f"Scores updated {data['updated_at'][:16].replace('T', ' ')} UTC"], [], *parts["summary"]])]
    if len(parts["years"]) > 1:
        sheets.append(("Yearly totals", parts["years"]))
    return workbook(sheets)


def pdf(data: dict[str, Any], college: str) -> bytes:
    import io
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import (
        Paragraph,
        SimpleDocTemplate,
        Spacer,
        Table,
        TableStyle,
    )

    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small", fontSize=7, leading=8.5)
    head = small.clone("head", fontName="Helvetica-Bold")
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=landscape(A4), leftMargin=10 * mm, rightMargin=10 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                            title=f"{college} placement summary")

    def grid(rows: list[list[Any]]) -> Table:
        cells = [[Paragraph(escape("" if value is None else str(value)).replace("₹", "Rs "), head if index == 0 else small) for value in row]
                 for index, row in enumerate(rows)]
        table = Table(cells, repeatRows=1)
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8ced6")),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8ecf3")),
                                   ("BACKGROUND", (0, len(rows) - 1), (-1, len(rows) - 1), colors.HexColor("#f4f6f9")),
                                   ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        return table

    parts = tables(data)
    story = [Paragraph(escape(f"{college}: placement summary"), styles["Title"]),
             Paragraph(escape(f"Scores updated {data['updated_at'][:16].replace('T', ' ')} UTC. Only confirmed outcomes and offers are counted."),
                       styles["BodyText"]), Spacer(1, 4 * mm), grid(parts["summary"])]
    if len(parts["years"]) > 1:
        story += [Spacer(1, 6 * mm), Paragraph("Yearly totals", styles["Heading2"]), grid(parts["years"])]
    doc.build(story)
    return buffer.getvalue()
