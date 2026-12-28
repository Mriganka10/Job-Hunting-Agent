"""A second set of resumes, written after the extractor, to check it is not tuned to one set."""

from __future__ import annotations

from pathlib import Path

from tests.profile_corpus import TODAY, _docx_hyperlink, _lines, _pdf  # noqa: F401  (TODAY re-exported)


def textbox_docx(folder: Path) -> tuple[Path, dict]:
    """Designed Word template: the name sits in a text box, skills in a grid table."""
    from docx import Document
    from docx.oxml import parse_xml

    document = Document()
    box = parse_xml(
        '<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
        'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
        'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006">'
        '<w:r><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing><wp:inline>'
        '<wp:extent cx="3000000" cy="400000"/><wp:docPr id="1" name="Name"/>'
        '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
        '<wps:wsp><wps:txbx><w:txbxContent><w:p><w:r><w:t>Kavya Reddy</w:t></w:r></w:p></w:txbxContent></wps:txbx>'
        '<wps:bodyPr/></wps:wsp></a:graphicData></a:graphic></wp:inline></w:drawing></mc:Choice></mc:AlternateContent></w:r></w:p>'
    )
    document.element.body.insert(0, box)
    document.add_paragraph("UI/UX Designer")
    document.add_paragraph("+91 9876543210  |  kavya.reddy.design@gmail.com  |  Hyderabad")
    document.add_heading("Skills", level=1)
    table = document.add_table(rows=2, cols=3)
    for cell, value in zip([c for row in table.rows for c in row.cells], ["Figma", "Adobe XD", "User Research", "Wireframing", "Prototyping", "Design Systems"]):
        cell.text = value
    document.add_heading("Experience", level=1)
    document.add_paragraph("Product Designer, Zeta, Hyderabad | Aug 2022 - Present")
    document.add_paragraph("UI Designer, Freshworks, Chennai | Jul 2020 - Jul 2022")
    path = folder / "kavya.docx"
    document.save(path)
    return path, {"name": "Kavya Reddy", "email": "kavya.reddy.design@gmail.com", "phone": "+91 9876543210",
                  "skills": ["Figma", "Adobe XD", "User Research", "Wireframing", "Prototyping", "Design Systems"],
                  "roles": ["UI/UX Designer", "Product Designer"], "experience_years": 6.5,
                  "linkedin": "", "naukri": "", "city": "Hyderabad"}


def dash_labels_pdf(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        _lines(pdf, 50, height - 60, [
            ("b", "JOHN D'SOUZA"),
            ("t", "Email - john.dsouza@gmail.com"),
            ("t", "Phone - +91 98200 11223"),
            ("t", "Location - Mumbai, Maharashtra"),
            ("gap", ""),
            ("h", "PROFILE"),
            ("t", "Customer support executive with 2 years of experience in voice and chat support."),
            ("gap", ""),
            ("h", "SKILLS & ABILITIES"),
            ("t", "Customer Handling, Zendesk, Freshdesk, MS Office, Typing 45 WPM"),
            ("gap", ""),
            ("h", "WORK HISTORY"),
            ("t", "Customer Support Executive - Teleperformance, Mumbai (Jan 2023 - Present)"),
        ], size=10)

    return _pdf(folder / "john.pdf", draw), {
        "name": "JOHN D'SOUZA", "email": "john.dsouza@gmail.com", "phone": "+91 98200 11223",
        "skills": ["Customer Handling", "Zendesk", "Freshdesk", "MS Office", "Typing 45 WPM"],
        "roles": ["Customer Support Executive"], "experience_years": 2.0, "linkedin": "", "naukri": "", "city": "Mumbai"}


def bcom_fresher_txt(folder: Path) -> tuple[Path, dict]:
    path = folder / "pooja.txt"
    path.write_text(
        "CURRICULUM VITAE\n\nName : Pooja Singh\nMobile No. : 8240123456\nE-mail : poojasingh.bcom@gmail.com\n"
        "Address : 12/3 Lake Road, Howrah, West Bengal - 711101\n\n"
        "CAREER OBJECTIVE\nTo work as an Accounts Executive in a reputed firm and grow with the organisation.\n\n"
        "ACADEMIC QUALIFICATION\nB.Com (Hons), University of Calcutta, 2025\n\n"
        "KEY SKILLS :- Tally ERP 9, GST, MS Office, Advanced Excel\n\n"
        "DECLARATION\nI hereby declare that the information above is true.\n",
        encoding="utf-8",
    )
    return path, {"name": "Pooja Singh", "email": "poojasingh.bcom@gmail.com", "phone": "8240123456",
                  "skills": ["Tally ERP 9", "GST", "MS Office", "Advanced Excel"], "roles": ["Accounts Executive"],
                  "experience_years": 0.0, "linkedin": "", "naukri": "", "city": "Howrah"}


def us_style_pdf(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        pdf.setFont("Helvetica-Bold", 22)
        pdf.drawCentredString(width / 2, height - 60, "Emily Chen")
        pdf.setFont("Helvetica", 10)
        pdf.drawCentredString(width / 2, height - 78, "San Francisco, CA  •  (415) 555-0199  •  emily.chen@gmail.com  •  linkedin.com/in/emilychen")
        _lines(pdf, 50, height - 110, [
            ("h", "EXPERIENCE"),
            ("b", "Product Manager, Stripe — 2021–Present"),
            ("t", "• Launched invoicing for 40,000 businesses."),
            ("b", "Associate Product Manager, Google — 2019–2021"),
            ("gap", ""),
            ("h", "SKILLS"),
            ("t", "Skills: Product strategy, SQL, A/B testing, Figma"),
            ("gap", ""),
            ("h", "EDUCATION"),
            ("t", "B.S. Computer Science, UC Berkeley, 2015–2019"),
        ])

    return _pdf(folder / "emily.pdf", draw), {
        "name": "Emily Chen", "email": "emily.chen@gmail.com", "phone": "(415) 555-0199",
        "skills": ["Product strategy", "SQL", "A/B testing", "Figma"], "roles": ["Product Manager", "Associate Product Manager"],
        "experience_years": 8.0, "linkedin": "https://linkedin.com/in/emilychen", "naukri": "",
        "city": "San Francisco (United States)"}


def apostrophe_dates_docx(folder: Path) -> tuple[Path, dict]:
    from docx import Document

    document = Document()
    document.add_paragraph("Priyanka Das Gupta", style="Title")
    document.add_paragraph("Phone: +91 - 98302 22334 | priyanka.dg@outlook.com | Kolkata")
    link = document.add_paragraph("")
    _docx_hyperlink(link, "https://in.linkedin.com/in/priyanka-dasgupta", "LinkedIn Profile")
    document.add_heading("Technical Proficiency", level=1)
    document.add_paragraph("Programming: Python, Java", style="List Bullet")
    document.add_paragraph("Databases: PostgreSQL, MongoDB", style="List Bullet")
    document.add_paragraph("Cloud: AWS Lambda, Amazon S3", style="List Bullet")
    document.add_heading("Professional Experience", level=1)
    document.add_paragraph("Backend Developer | Cognizant | Mar' 2024 – Present")
    document.add_paragraph("Associate Software Engineer | Accenture | Jun' 2020 – Feb' 2024")
    path = folder / "priyanka.docx"
    document.save(path)
    return path, {"name": "Priyanka Das Gupta", "email": "priyanka.dg@outlook.com", "phone": "+91 - 98302 22334",
                  "skills": ["Python", "Java", "PostgreSQL", "MongoDB", "AWS Lambda", "Amazon S3"],
                  "roles": ["Backend Developer", "Associate Software Engineer"], "experience_years": 6.5,
                  "linkedin": "https://in.linkedin.com/in/priyanka-dasgupta", "naukri": "", "city": "Kolkata"}


def village_address_pdf(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        _lines(pdf, 50, height - 50, [
            ("t", "CURRICULUM VITAE"),
            ("b", "SUBHAJIT ROY"),
            ("t", "Vill + P.O. - Chandpur, Dist - Hooghly, West Bengal - 712123"),
            ("t", "Mob.: +91 9733012345   Email: subhajitroy.ce@gmail.com"),
            ("gap", ""),
            ("h", "OBJECTIVE"),
            ("t", "Seeking a position as a Site Engineer in a construction company."),
            ("gap", ""),
            ("h", "EXPERIENCE"),
            ("t", "Site Engineer, L&T Construction, Durgapur (Feb 2024 - Present)"),
            ("gap", ""),
            ("h", "SOFTWARE SKILLS"),
            ("t", "AutoCAD, STAAD Pro, MS Project, Revit"),
        ])

    return _pdf(folder / "subhajit.pdf", draw), {
        "name": "SUBHAJIT ROY", "email": "subhajitroy.ce@gmail.com", "phone": "+91 9733012345",
        "skills": ["AutoCAD", "STAAD Pro", "MS Project", "Revit"], "roles": ["Site Engineer"],
        "experience_years": 3.0, "linkedin": "", "naukri": "", "city": "Hooghly"}


def months_stated_txt(folder: Path) -> tuple[Path, dict]:
    path = folder / "neha.txt"
    path.write_text(
        "Neha Kapoor\nData Analyst\nContact: 9988776655, 8877665544\nneha.kapoor@gmail.com\nGurgaon, Haryana\n\n"
        "Summary\nData Analyst with 8 months of experience in SQL reporting.\n\n"
        "Skills\nSQL; Excel; Power BI; Python\n\n"
        "Experience\nData Analyst, Genpact, Gurugram, May 2026 - Present\n",
        encoding="utf-8",
    )
    return path, {"name": "Neha Kapoor", "email": "neha.kapoor@gmail.com", "phone": "9988776655",
                  "skills": ["SQL", "Excel", "Power BI", "Python"], "roles": ["Data Analyst"], "experience_years": 0.5,
                  "linkedin": "", "naukri": "", "city": "Gurugram"}


BUILDERS = (textbox_docx, dash_labels_pdf, bcom_fresher_txt, us_style_pdf, apostrophe_dates_docx,
            village_address_pdf, months_stated_txt)


def build_heldout(folder: Path) -> list[tuple[Path, dict]]:
    folder.mkdir(parents=True, exist_ok=True)
    return [builder(folder) for builder in BUILDERS]
