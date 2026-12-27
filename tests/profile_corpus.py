"""Realistic resumes with known answers for "Fill from my resume".

Each builder writes one resume file the way real tools produce them (Word with
header blocks, tables and hyperlinks; PDFs from Word, Canva-style two-column
templates; plain text) and returns the values a person reads on the page.
Phone numbers, names and skills are expected exactly as written.

Experience is computed against TODAY so "Present" is stable in tests.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path

TODAY = date(2026, 12, 15)


# ----------------------------------------------------------------- helpers
def _docx_hyperlink(paragraph, url: str, text: str) -> None:
    """A real Word hyperlink: the visible text differs from the URL."""
    from docx.opc.constants import RELATIONSHIP_TYPE
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    part = paragraph.part
    r_id = part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    text_node = OxmlElement("w:t")
    text_node.text = text
    run.append(text_node)
    link.append(run)
    paragraph._p.append(link)


def _pdf(path: Path, draw) -> Path:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    pdf = canvas.Canvas(str(path), pagesize=A4)
    draw(pdf, *A4)
    pdf.save()
    return path


def _lines(pdf, x, y, rows, size=10, gap=14):
    for kind, text in rows:
        if kind == "gap":
            y -= 8
            continue
        pdf.setFont("Helvetica-Bold" if kind in {"h", "b"} else "Helvetica", 12 if kind == "h" else size)
        pdf.drawString(x, y, text)
        y -= gap + (3 if kind == "h" else 0)
    return y


# ----------------------------------------------------------------- resumes
def word_pdf_hyperlinked(folder: Path) -> tuple[Path, dict]:
    """PDF exported from Word: the LinkedIn and Naukri links are clickable words."""

    def draw(pdf, width, height):
        pdf.setFont("Helvetica-Bold", 20)
        pdf.drawString(50, height - 60, "Sneha Agarwal")
        pdf.setFont("Helvetica", 11)
        pdf.drawString(50, height - 78, "Senior Data Analyst")
        pdf.setFont("Helvetica", 10)
        contact = "sneha.agarwal92@gmail.com  |  +91 98310 45678  |  Kolkata, West Bengal  |  "
        pdf.drawString(50, height - 96, contact)
        start = 50 + pdf.stringWidth(contact, "Helvetica", 10)
        pdf.drawString(start, height - 96, "LinkedIn")
        pdf.linkURL("https://www.linkedin.com/in/sneha-agarwal-analytics/", (start, height - 99, start + 40, height - 86), relative=0)
        pdf.drawString(start + 50, height - 96, "Naukri")
        pdf.linkURL("https://www.naukri.com/mnjuser/profile?id=&altresid=8a1f2c", (start + 50, height - 99, start + 85, height - 86), relative=0)
        _lines(pdf, 50, height - 130, [
            ("h", "PROFESSIONAL SUMMARY"),
            ("t", "Data analyst who builds forecasting models and executive dashboards for retail and FMCG teams."),
            ("gap", ""),
            ("h", "TECHNICAL SKILLS"),
            ("t", "Languages: Python, SQL, R"),
            ("t", "BI Tools: Power BI, Tableau, Looker Studio"),
            ("t", "Libraries: Pandas, NumPy, Scikit-learn"),
            ("t", "Cloud & Data: Snowflake, Azure Data Factory"),
            ("gap", ""),
            ("h", "WORK EXPERIENCE"),
            ("b", "Senior Data Analyst | Hindustan Unilever, Kolkata | Apr 2023 - Present"),
            ("t", "• Built a demand forecast in Python that cut stock-outs by 18% across 40 depots."),
            ("t", "• Owned 25 Power BI dashboards used by regional sales heads every Monday."),
            ("b", "Data Analyst | Mu Sigma, Bengaluru | Jun 2021 - Mar 2023"),
            ("t", "• Automated weekly SQL reporting for a US retailer, saving 20 analyst hours a week."),
            ("b", "Analytics Intern | Deloitte, Kolkata | Jan 2021 - May 2021"),
            ("t", "• Cleaned survey data for a market sizing study."),
            ("gap", ""),
            ("h", "EDUCATION"),
            ("t", "B.Sc. Statistics, St. Xavier's College, Kolkata, 2018 - 2021"),
        ])

    path = _pdf(folder / "sneha_agarwal_resume.pdf", draw)
    return path, {
        "name": "Sneha Agarwal",
        "email": "sneha.agarwal92@gmail.com",
        "phone": "+91 98310 45678",
        "skills": ["Python", "SQL", "R", "Power BI", "Tableau", "Looker Studio", "Pandas", "NumPy", "Scikit-learn",
                   "Snowflake", "Azure Data Factory"],
        "roles": ["Senior Data Analyst"],
        "experience_years": 5.5,  # Jun 2021 - Dec 2026, internship not counted
        "linkedin": "https://www.linkedin.com/in/sneha-agarwal-analytics/",
        "naukri": "https://www.naukri.com/mnjuser/profile?id=&altresid=8a1f2c",
        "city": "Kolkata",
    }


def two_column_canva(folder: Path) -> tuple[Path, dict]:
    import sys

    sys.path.insert(0, str(Path(__file__).parent))
    from resume_fixtures import two_column_pdf

    path = two_column_pdf(folder / "ananya_two_column.pdf")
    return path, {
        "name": "ANANYA MUKHERJEE",  # written in capitals on the page
        "email": "ananya.mukherjee@gmail.com",
        "phone": "+91 98300 12345",
        "skills": ["Python", "SQL", "Pandas", "Power BI", "Tableau", "Machine Learning", "Scikit-learn", "Excel",
                   "Statistics", "ETL"],
        "roles": ["Data Analyst"],
        "experience_years": 1.5,  # stated in the summary
        "linkedin": "https://linkedin.com/in/ananya-m",
        "naukri": "",
        "city": "Kolkata",
    }


def word_docx_header_table(folder: Path) -> tuple[Path, dict]:
    """Word resume: contact in the page header, skills in a table, hyperlinks."""
    from docx import Document

    document = Document()
    header = document.sections[0].header
    header.paragraphs[0].text = "Rohit Verma"
    contact = header.add_paragraph("rohit.verma.dev@outlook.com | 9830012345 | Pune, Maharashtra | ")
    _docx_hyperlink(contact, "https://www.linkedin.com/in/rohitverma-dev", "linkedin.com/in/rohitverma-dev")
    document.add_heading("Career Objective", level=1)
    document.add_paragraph("Final-year B.Tech student seeking a Software Engineer role where I can build reliable backend services.")
    document.add_heading("Technical Skills", level=1)
    table = document.add_table(rows=3, cols=2)
    for row, (label, value) in zip(table.rows, [
        ("Programming", "Java, Python, C++"),
        ("Web", "Spring Boot, React.js, Node.js"),
        ("Tools", "Git, Docker, MySQL, Postman"),
    ]):
        row.cells[0].text = label
        row.cells[1].text = value
    document.add_heading("Internships", level=1)
    document.add_paragraph("Software Development Intern, Persistent Systems, Pune | May 2025 - Jul 2025")
    document.add_paragraph("Built REST endpoints in Spring Boot for an internal HR tool.", style="List Bullet")
    document.add_heading("Projects", level=1)
    document.add_paragraph("Campus Placement Portal - React.js, Node.js, MySQL", style="List Bullet")
    document.add_heading("Education", level=1)
    document.add_paragraph("B.Tech Computer Engineering, MIT World Peace University, Pune, 2022 - 2026")
    path = folder / "rohit_verma.docx"
    document.save(path)
    return path, {
        "name": "Rohit Verma",
        "email": "rohit.verma.dev@outlook.com",
        "phone": "9830012345",
        "skills": ["Java", "Python", "C++", "Spring Boot", "React.js", "Node.js", "Git", "Docker", "MySQL", "Postman"],
        "roles": ["Software Engineer"],
        "experience_years": 0.0,  # internship only: a fresher
        "linkedin": "https://www.linkedin.com/in/rohitverma-dev",
        "naukri": "",
        "city": "Pune",
    }


def caps_docx_stated_years(folder: Path) -> tuple[Path, dict]:
    from docx import Document

    document = Document()
    document.add_paragraph("RAHUL KUMAR SHARMA").runs[0].bold = True
    document.add_paragraph("DevOps Engineer")
    document.add_paragraph("Mobile: +91-80171-23456 | Email: rahul.k.sharma@yahoo.co.in | Noida, Uttar Pradesh")
    document.add_paragraph("www.linkedin.com/in/rahul-kumar-sharma-devops")
    document.add_heading("SUMMARY", level=1)
    document.add_paragraph("DevOps engineer with 3+ years of experience running Kubernetes platforms on AWS.")
    document.add_heading("CORE SKILLS", level=1)
    for item in ("AWS (EC2, EKS, S3)", "Kubernetes", "Terraform", "Jenkins", "Ansible", "Prometheus & Grafana", "Bash scripting"):
        document.add_paragraph(item, style="List Bullet")
    document.add_heading("EXPERIENCE", level=1)
    document.add_paragraph("DevOps Engineer, HCLTech, Noida — Aug 2023 – Present")
    document.add_paragraph("Cloud Support Associate, Amazon, Hyderabad — Jul 2022 – Jul 2023")
    document.add_heading("EDUCATION", level=1)
    document.add_paragraph("B.Tech Information Technology, AKTU, 2018 – 2022")
    path = folder / "RAHUL_SHARMA_CV.docx"
    document.save(path)
    return path, {
        "name": "RAHUL KUMAR SHARMA",
        "email": "rahul.k.sharma@yahoo.co.in",
        "phone": "+91-80171-23456",
        "skills": ["AWS (EC2, EKS, S3)", "Kubernetes", "Terraform", "Jenkins", "Ansible", "Prometheus & Grafana", "Bash scripting"],
        "roles": ["DevOps Engineer"],
        "experience_years": 3.0,  # "3+ years" is stated
        "linkedin": "https://www.linkedin.com/in/rahul-kumar-sharma-devops",
        "naukri": "",
        "city": "Noida",
    }


def labelled_text(folder: Path) -> tuple[Path, dict]:
    path = folder / "priya_nair.txt"
    path.write_text(
        "RESUME\n\n"
        "Name: Priya Nair\n"
        "Phone: (+91) 99887 76655\n"
        "Email: Priya.Nair@Outlook.com\n"
        "Address: Kochi, Kerala\n"
        "Naukri: https://www.naukri.com/mnjuser/profile/priya-nair-1234\n\n"
        "OBJECTIVE\n"
        "Java Developer looking for backend roles in product companies.\n\n"
        "SKILLS\n"
        "- Core Java\n- Spring Boot\n- Hibernate\n- Microservices\n- Oracle SQL\n- JUnit\n\n"
        "EXPERIENCE\n"
        "Java Developer\nUST Global, Thiruvananthapuram\nJan 2019 - Dec 2022\n"
        "- Built payment microservices in Spring Boot.\n\n"
        "Senior Java Developer\nIBS Software, Kochi\nJan 2023 - Present\n"
        "- Led migration of a booking engine to Java 17.\n\n"
        "EDUCATION\n"
        "B.Tech Computer Science, CUSAT, 2014 - 2018\n",
        encoding="utf-8",
    )
    return path, {
        "name": "Priya Nair",
        "email": "Priya.Nair@Outlook.com",
        "phone": "(+91) 99887 76655",
        "skills": ["Core Java", "Spring Boot", "Hibernate", "Microservices", "Oracle SQL", "JUnit"],
        "roles": ["Java Developer", "Senior Java Developer"],
        "experience_years": 8.0,  # Jan 2019 - Dec 2026
        "linkedin": "",
        "naukri": "https://www.naukri.com/mnjuser/profile/priya-nair-1234",
        "city": "Kochi",
    }


def header_line_pdf_us_phone(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        pdf.setFont("Helvetica-Bold", 16)
        pdf.drawString(50, height - 60, "Sameer Khan | Machine Learning Engineer | Bengaluru")
        pdf.setFont("Helvetica", 10)
        pdf.drawString(50, height - 78, "sameer.khan.ml@gmail.com  ·  +1 (415) 555-0134  ·  https://www.linkedin.com/in/sameerkhan/  ·  github.com/sameerkhan")
        _lines(pdf, 50, height - 110, [
            ("h", "Experience"),
            ("b", "Machine Learning Engineer, Swiggy, Bengaluru (March 2022 - Present)"),
            ("t", "• Shipped a ranking model that lifted order conversion by 3.1%."),
            ("b", "Data Scientist, Fractal Analytics, Mumbai (July 2019 - February 2022)"),
            ("t", "• Built churn models for a telecom client in Python."),
            ("gap", ""),
            ("h", "Skills"),
            ("t", "Python | TensorFlow | PyTorch | MLflow | Airflow | Spark | SQL"),
            ("gap", ""),
            ("h", "Education"),
            ("t", "M.Tech Computer Science, IIT Kharagpur, 2017 - 2019"),
        ])

    path = _pdf(folder / "sameer_khan.pdf", draw)
    return path, {
        "name": "Sameer Khan",
        "email": "sameer.khan.ml@gmail.com",
        "phone": "+1 (415) 555-0134",
        "skills": ["Python", "TensorFlow", "PyTorch", "MLflow", "Airflow", "Spark", "SQL"],
        "roles": ["Machine Learning Engineer", "Data Scientist"],
        "experience_years": 7.5,  # Jul 2019 - Dec 2026
        "linkedin": "https://www.linkedin.com/in/sameerkhan/",
        "naukri": "",
        "city": "Bengaluru",
    }


def cv_title_middle_initial(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        pdf.setFont("Helvetica", 9)
        pdf.drawString(50, height - 40, "CURRICULUM VITAE")
        pdf.setFont("Helvetica-Bold", 18)
        pdf.drawString(50, height - 64, "Arjun K. Menon")
        pdf.setFont("Helvetica", 10)
        pdf.drawString(50, height - 82, "Mob: 098470 12345   E-mail: arjun.menon@rediffmail.com   Chennai, Tamil Nadu")
        _lines(pdf, 50, height - 114, [
            ("h", "Profile Summary"),
            ("t", "Mechanical design engineer with 6 years of experience in automotive sheet-metal parts."),
            ("gap", ""),
            ("h", "Key Skills"),
            ("t", "SolidWorks, CATIA V5, GD&T, AutoCAD, DFMEA, Sheet Metal Design"),
            ("gap", ""),
            ("h", "Professional Experience"),
            ("b", "Design Engineer - Ashok Leyland, Chennai (06/2020 - till date)"),
            ("b", "Graduate Engineer Trainee - TVS Motor, Hosur (07/2019 - 05/2020)"),
            ("gap", ""),
            ("h", "Education"),
            ("t", "B.E. Mechanical Engineering, Anna University, 2015 - 2019"),
        ])

    path = _pdf(folder / "arjun_menon_cv.pdf", draw)
    return path, {
        "name": "Arjun K. Menon",
        "email": "arjun.menon@rediffmail.com",
        "phone": "098470 12345",
        "skills": ["SolidWorks", "CATIA V5", "GD&T", "AutoCAD", "DFMEA", "Sheet Metal Design"],
        "roles": ["Mechanical Design Engineer", "Design Engineer"],
        "experience_years": 6.0,  # stated
        "linkedin": "",
        "naukri": "",
        "city": "Chennai",
    }


def nurse_docx(folder: Path) -> tuple[Path, dict]:
    from docx import Document

    document = Document()
    document.add_heading("Anjali Das", level=0)
    document.add_paragraph("Registered Staff Nurse")
    document.add_paragraph("Phone: +91 70031 22334")
    document.add_paragraph("Email: anjali.das.rn@gmail.com")
    document.add_paragraph("Location: Bhubaneswar, Odisha")
    document.add_heading("Professional Summary", level=1)
    document.add_paragraph("Compassionate staff nurse with 4.5 years of ICU and ward experience.")
    document.add_heading("Clinical Skills", level=1)
    document.add_paragraph("Patient Care • IV Cannulation • Wound Dressing • Vital Signs Monitoring • BLS & ACLS • Electronic Health Records")
    document.add_heading("Work Experience", level=1)
    document.add_paragraph("Staff Nurse (ICU), AMRI Hospitals, Bhubaneswar | Jun 2022 - Present")
    document.add_paragraph("Staff Nurse, SUM Hospital, Bhubaneswar | Jul 2020 - May 2022")
    document.add_heading("Education", level=1)
    document.add_paragraph("B.Sc. Nursing, SOA University, 2016 - 2020")
    path = folder / "anjali_das.docx"
    document.save(path)
    return path, {
        "name": "Anjali Das",
        "email": "anjali.das.rn@gmail.com",
        "phone": "+91 70031 22334",
        "skills": ["Patient Care", "IV Cannulation", "Wound Dressing", "Vital Signs Monitoring", "BLS & ACLS", "Electronic Health Records"],
        "roles": ["Registered Staff Nurse", "Staff Nurse"],
        "experience_years": 4.5,  # stated
        "linkedin": "",
        "naukri": "",
        "city": "Bhubaneswar",
    }


def md_prefix_name_fresher(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        pdf.setFont("Helvetica-Bold", 18)
        pdf.drawString(50, height - 60, "Md. Imran Hossain")
        pdf.setFont("Helvetica", 10)
        pdf.drawString(50, height - 78, "Email: imran.hossain2003@gmail.com")
        pdf.drawString(50, height - 92, "Contact No: 7001234567")
        pdf.drawString(50, height - 106, "Address: Salt Lake, Kolkata - 700091")
        _lines(pdf, 50, height - 136, [
            ("h", "Career Objective"),
            ("t", "To start my career as a Data Analyst in a growth-oriented organisation."),
            ("gap", ""),
            ("h", "Skills"),
            ("t", "• MS Excel (Advanced)"),
            ("t", "• SQL"),
            ("t", "• Python (Basic)"),
            ("t", "• Power BI"),
            ("gap", ""),
            ("h", "Education"),
            ("t", "BCA, Techno India University, 2021 - 2024 (CGPA 8.21)"),
            ("t", "Higher Secondary (WBCHSE), 2021, 82%"),
            ("gap", ""),
            ("h", "Projects"),
            ("t", "• Sales dashboard in Power BI for a local retailer."),
        ])

    path = _pdf(folder / "imran_resume.pdf", draw)
    return path, {
        "name": "Md. Imran Hossain",
        "email": "imran.hossain2003@gmail.com",
        "phone": "7001234567",
        "skills": ["MS Excel", "SQL", "Python", "Power BI"],
        "roles": ["Data Analyst"],
        "experience_years": 0.0,  # no work experience: fresher
        "linkedin": "",
        "naukri": "",
        "city": "Kolkata",
    }


BUILDERS = (
    word_pdf_hyperlinked, two_column_canva, word_docx_header_table, caps_docx_stated_years,
    labelled_text, header_line_pdf_us_phone, cv_title_middle_initial, nurse_docx, md_prefix_name_fresher,
)


def build_corpus(folder: Path) -> list[tuple[Path, dict]]:
    folder.mkdir(parents=True, exist_ok=True)
    return [builder(folder) for builder in BUILDERS]
