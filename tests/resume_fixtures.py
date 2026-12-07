"""Build realistic resume files for parser and ATS tests.

``two_column_pdf`` mimics resume builders (Canva, Novoresume, Zety): a coloured
sidebar with contact details and skills next to a wide main column. The text is
drawn row by row across both columns, the way those tools write their PDFs, so
a naive extractor interleaves the columns ("SKILLS  Data Analyst, ABC Corp").

``scanned_pdf`` turns any PDF into an image-only PDF, like a printed resume
that was scanned or photographed.
"""

from __future__ import annotations

from pathlib import Path

NAME = "Ananya Mukherjee"
EMAIL = "ananya.mukherjee@gmail.com"
PHONE = "+91 98300 12345"

SIDEBAR = [
    ("h", "CONTACT"),
    ("t", PHONE),
    ("t", EMAIL),
    ("t", "Kolkata, West Bengal"),
    ("t", "linkedin.com/in/ananya-m"),
    ("gap", ""),
    ("h", "SKILLS"),
    ("t", "Python, SQL, Pandas"),
    ("t", "Power BI, Tableau"),
    ("t", "Machine Learning"),
    ("t", "Scikit-learn, Excel"),
    ("t", "Statistics, ETL"),
    ("gap", ""),
    ("h", "EDUCATION"),
    ("t", "B.Tech, Computer Science"),
    ("t", "Heritage Institute of"),
    ("t", "Technology, 2020 - 2024"),
    ("t", "CGPA 8.6"),
    ("gap", ""),
    ("h", "CERTIFICATIONS"),
    ("t", "Google Data Analytics"),
    ("t", "Microsoft PL-300"),
]

MAIN = [
    ("h", "SUMMARY"),
    ("t", "Data analyst with 1.5 years of experience turning sales and operations"),
    ("t", "data into dashboards and forecasts that cut reporting time by 40%."),
    ("gap", ""),
    ("h", "EXPERIENCE"),
    ("b", "Data Analyst, Tata Consultancy Services, Kolkata  |  Jul 2024 - Present"),
    ("t", "• Built 12 Power BI dashboards used by 300 sales managers every week."),
    ("t", "• Automated monthly SQL reports with Python, saving 30 analyst hours."),
    ("t", "• Cleaned 2 million retail records with Pandas, raising data quality to 99%."),
    ("t", "• Presented churn analysis to leadership, reducing churn by 8%."),
    ("gap", ""),
    ("b", "Data Analyst Intern, Flipkart, Bengaluru  |  Jan 2024 - Jun 2024"),
    ("t", "• Analysed 500K orders in SQL to find delivery delays across 20 cities."),
    ("t", "• Designed an A/B test report in Tableau that guided a pricing change."),
    ("gap", ""),
    ("h", "PROJECTS"),
    ("b", "Sales Forecasting Model"),
    ("t", "• Trained a Scikit-learn regression model with 92% accuracy on weekly sales."),
    ("b", "Customer Segmentation"),
    ("t", "• Clustered 50K customers with K-Means to target three marketing campaigns."),
]


def two_column_pdf(path: Path, *, interleaved: bool = True) -> Path:
    from reportlab.lib.colors import HexColor, white
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    width, height = A4
    pdf = canvas.Canvas(str(path), pagesize=A4)
    pdf.setTitle(f"{NAME} Resume")
    # Sidebar background, like most two-column templates.
    pdf.setFillColor(HexColor("#1f3a5f"))
    pdf.rect(0, 0, 190, height, stroke=0, fill=1)
    # Header across the main column.
    pdf.setFillColor(HexColor("#1f3a5f"))
    pdf.setFont("Helvetica-Bold", 22)
    pdf.drawString(210, height - 60, NAME.upper())
    pdf.setFont("Helvetica", 12)
    pdf.drawString(210, height - 80, "Data Analyst")

    def rows(items, top):
        y = top
        for kind, text in items:
            if kind == "gap":
                y -= 10
                continue
            yield kind, text, y
            y -= 17 if kind == "h" else 14

    left = list(rows(SIDEBAR, height - 120))
    right = list(rows(MAIN, height - 120))

    def draw_left(item):
        kind, text, y = item
        pdf.setFillColor(white)
        pdf.setFont("Helvetica-Bold" if kind == "h" else "Helvetica", 11 if kind == "h" else 9)
        pdf.drawString(18, y, text)

    def draw_right(item):
        kind, text, y = item
        pdf.setFillColor(HexColor("#111827"))
        pdf.setFont("Helvetica-Bold" if kind in {"h", "b"} else "Helvetica", 12 if kind == "h" else 9)
        pdf.drawString(210, y, text)

    if interleaved:
        # Row order across both columns, top to bottom.
        for item in sorted([("l", i) for i in left] + [("r", i) for i in right], key=lambda pair: -pair[1][2]):
            (draw_left if item[0] == "l" else draw_right)(item[1])
    else:
        for item in left:
            draw_left(item)
        for item in right:
            draw_right(item)
    pdf.showPage()
    pdf.save()
    return path


def scanned_pdf(source: Path, path: Path, dpi: int = 200) -> Path:
    """Image-only copy of ``source``: no text layer at all."""
    import pymupdf

    with pymupdf.open(source) as original, pymupdf.open() as scanned:
        for page in original:
            pixmap = page.get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
            target = scanned.new_page(width=page.rect.width, height=page.rect.height)
            target.insert_image(target.rect, stream=pixmap.tobytes("png"))
        scanned.save(path)
    return path


def single_column_docx(path: Path) -> Path:
    from docx import Document

    document = Document()
    document.add_heading(NAME, level=0)
    document.add_paragraph(f"{EMAIL} | {PHONE} | Kolkata")
    document.add_heading("SUMMARY", level=1)
    document.add_paragraph("Data analyst with 1.5 years of experience building dashboards and forecasts.")
    document.add_heading("SKILLS", level=1)
    document.add_paragraph("Python, SQL, Pandas, Power BI, Tableau, Machine Learning, Excel")
    document.add_heading("EXPERIENCE", level=1)
    document.add_paragraph("Data Analyst, Tata Consultancy Services | Jul 2024 - Present")
    document.add_paragraph("Built 12 Power BI dashboards used by 300 sales managers every week.", style="List Bullet")
    document.add_heading("EDUCATION", level=1)
    document.add_paragraph("B.Tech, Computer Science, Heritage Institute of Technology, 2020 - 2024")
    document.save(path)
    return path


def single_column_pdf_with_right_dates(path: Path) -> Path:
    """One column, with dates right-aligned on the same line as each job.

    The empty space before the dates must not be mistaken for a second column.
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    width, height = A4
    pdf = canvas.Canvas(str(path), pagesize=A4)
    y = height - 60
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(50, y, "ROHAN GUPTA")
    y -= 20
    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, y, "rohan.gupta@gmail.com | +91 91234 56789 | Pune")
    y -= 28
    sections = [
        ("EXPERIENCE", [("Senior Software Engineer, Infosys, Pune", "Jan 2021 - Present"),
                        ("Software Engineer, Wipro, Bengaluru", "Jul 2018 - Dec 2020"),
                        ("Intern, TCS, Mumbai", "Jan 2018 - Jun 2018")]),
        ("EDUCATION", [("B.E. Computer Engineering, Pune University", "2014 - 2018")]),
    ]
    for heading, rows in sections:
        pdf.setFont("Helvetica-Bold", 12)
        pdf.drawString(50, y, heading)
        y -= 16
        for left, right in rows:
            pdf.setFont("Helvetica-Bold", 10)
            pdf.drawString(50, y, left)
            pdf.setFont("Helvetica", 10)
            pdf.drawRightString(width - 50, y, right)
            y -= 14
            for bullet in ("Built REST APIs in Java and Spring Boot serving 2 million requests a day.",
                           "Reduced latency by 35% by adding Redis caching and query tuning."):
                pdf.drawString(62, y, "• " + bullet)
                y -= 13
            y -= 6
    pdf.setFont("Helvetica-Bold", 12)
    pdf.drawString(50, y, "SKILLS")
    y -= 16
    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, y, "Java, Spring Boot, Python, SQL, Redis, Docker, Kubernetes, AWS")
    pdf.save()
    return path
