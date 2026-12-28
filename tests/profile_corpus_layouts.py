"""Designed resume layouts that break naive text order, with known answers.

These are the layouts real candidates upload from Canva, Zety, Novoresume and
Word templates: a sidebar stored before the name, the name printed largest at
the top but written last, a "CURRICULUM VITAE" title, letter-spaced names,
contact details in the Word page header or in a two-column table, and date
ranges that wrap onto the next line. Values are what a person reads.
"""

from __future__ import annotations

from pathlib import Path

from tests.profile_corpus import _docx_hyperlink, _pdf


def _text(pdf, x, y, text, size=10, bold=False):
    pdf.setFont("Helvetica-Bold" if bold else "Helvetica", size)
    pdf.drawString(x, y, text)


def canva_sidebar_name_last(folder: Path) -> tuple[Path, dict]:
    """Sidebar written first, name drawn last in 26pt at the top right."""
    def draw(pdf, width, height):
        # Left sidebar (stored first in the text layer).
        y = height - 220
        for size, bold, text in [
            (13, True, "EXPERIENCE"),
            (9, True, "Software Engineer | Tata Consultancy"),
            (9, True, "Services (Jan 2024 -"),
            (9, True, "Present)"),
            (9, False, "• Built REST APIs in Java and Spring Boot."),
            (9, False, "• Cut page load time by 30%."),
            (9, True, "Java Intern | Webel (Jun 2023 - Aug 2023)"),
            (9, False, "• Wrote unit tests."),
            (13, True, "LANGUAGES"),
            (9, False, "English"),
            (9, False, "Bengali"),
        ]:
            _text(pdf, 20, y, text, size, bold)
            y -= 16
        # Right column body.
        y = height - 150
        for size, bold, text in [
            (13, True, "CAREER OBJECTIVE"),
            (9, False, "Software engineer who enjoys building reliable backend services."),
            (13, True, "SKILLS"),
            (9, False, "Languages : Java, Python, SQL"),
            (9, False, "Frameworks : Spring Boot, Hibernate, React"),
            (9, False, "CS Fundamentals : Data Structures, DBMS, Operating"),
            (9, False, "  Systems, Computer Networks"),
            (13, True, "EDUCATION"),
            (9, False, "B.Tech in Information Technology, Heritage Institute of Technology (2019 - 2023)"),
        ]:
            _text(pdf, 230, y, text, size, bold)
            y -= 16
        # Contact row under the name, then the name itself (written last).
        _text(pdf, 230, height - 100, "+91 8017654321", 8)
        _text(pdf, 230, height - 90, "Phone", 8, True)
        _text(pdf, 330, height - 100, "rohan.dutta21@gmail.com", 8)
        _text(pdf, 330, height - 90, "Email", 8, True)
        _text(pdf, 460, height - 95, "LinkedIn", 8, True)
        pdf.linkURL("https://www.linkedin.com/in/rohan-dutta-dev/", (455, height - 100, 500, height - 85))
        _text(pdf, 510, height - 95, "HOWRAH", 8, True)
        _text(pdf, 230, height - 60, "ROHAN DUTTA", 26, True)

    path = _pdf(folder / "rohan_canva_sidebar.pdf", draw)
    return path, {
        "name": "ROHAN DUTTA",
        "email": "rohan.dutta21@gmail.com",
        "phone": "+91 8017654321",
        "skills": ["Java", "Python", "SQL", "Spring Boot", "Hibernate", "React", "Data Structures", "DBMS",
                   "Operating Systems", "Computer Networks"],
        "roles": ["Software Engineer"],
        "experience_years": 3.0,  # Jan 2024 to Dec 2026; the internship does not count
        "linkedin": "https://www.linkedin.com/in/rohan-dutta-dev/",
        "naukri": "",
        "city": "Howrah",
    }


def cv_title_above_name(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        rows = [
            (20, True, "CURRICULUM VITAE"),
            (16, True, "Suman Kumar Ghosh"),
            (10, False, "Mob: +91-9433012345"),
            (10, False, "E-mail: suman.ghosh.acc@gmail.com"),
            (10, False, "Address: 12/3 Lake Road, Kolkata - 700029"),
            (12, True, "CAREER OBJECTIVE"),
            (10, False, "To work as an Accounts Executive in a growing organisation."),
            (12, True, "WORK EXPERIENCE"),
            (10, True, "Accounts Executive"),
            (10, False, "ABC Traders Pvt Ltd"),
            (10, False, "June 2021 – Till Date"),
            (10, False, "• Monthly GST returns and bank reconciliation."),
            (12, True, "KEY SKILLS"),
            (10, False, "• Tally Prime"),
            (10, False, "• GST Filing"),
            (10, False, "• MS Excel"),
            (10, False, "• Accounts Payable"),
            (12, True, "EDUCATION"),
            (10, False, "B.Com (Hons), University of Calcutta, 2020"),
            (12, True, "DECLARATION"),
            (10, False, "I hereby declare that the above information is true."),
        ]
        y = height - 60
        for size, bold, text in rows:
            _text(pdf, 60, y, text, size, bold)
            y -= size + 8

    path = _pdf(folder / "suman_cv.pdf", draw)
    return path, {
        "name": "Suman Kumar Ghosh",
        "email": "suman.ghosh.acc@gmail.com",
        "phone": "+91-9433012345",
        "skills": ["Tally Prime", "GST Filing", "MS Excel", "Accounts Payable"],
        "roles": ["Accounts Executive"],
        "experience_years": 5.5,  # June 2021 to Dec 2026 = 67 months
        "linkedin": "",
        "naukri": "",
        "city": "Kolkata",
    }


def letter_spaced_name_headline(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        rows = [
            (22, True, "P R I Y A   S E N"),
            (12, False, "Full Stack Developer"),
            (9, False, "(+91) 98765-43210  |  priya.sen.codes@gmail.com  |  Bengaluru, Karnataka"),
            (12, True, "PROFESSIONAL EXPERIENCE"),
            (10, True, "Full Stack Developer — Swiggy"),
            (10, False, "06/2022 - Present"),
            (10, False, "• Shipped the restaurant onboarding flow in React and Node.js."),
            (10, True, "Associate Software Engineer — Mindtree"),
            (10, False, "07/2020 - 05/2022"),
            (10, False, "• Maintained Angular dashboards."),
            (12, True, "TECHNICAL SKILLS"),
            (10, False, "Frontend | React, TypeScript, Redux"),
            (10, False, "Backend | Node.js, Express, MongoDB"),
            (10, False, "Cloud | AWS (Lambda, S3), Docker"),
            (12, True, "EDUCATION"),
            (10, False, "B.E. Computer Science, RV College of Engineering, 2020"),
        ]
        y = height - 60
        for size, bold, text in rows:
            _text(pdf, 50, y, text, size, bold)
            y -= size + 8

    path = _pdf(folder / "priya_sen.pdf", draw)
    return path, {
        "name": "PRIYA SEN",
        "email": "priya.sen.codes@gmail.com",
        "phone": "(+91) 98765-43210",
        "skills": ["React", "TypeScript", "Redux", "Node.js", "Express", "MongoDB", "AWS (Lambda, S3)", "Docker"],
        "roles": ["Full Stack Developer", "Associate Software Engineer"],
        "experience_years": 6.5,  # Jul 2020 to Dec 2026 = 78 months
        "linkedin": "",
        "naukri": "",
        "city": "Bengaluru",
    }


def docx_name_in_page_header(folder: Path) -> tuple[Path, dict]:
    from docx import Document

    document = Document()
    header = document.sections[0].header
    header.paragraphs[0].text = "Farhan Ahmed"
    contact = header.add_paragraph("+971 50 123 4567 | farhan.ahmed.sales@outlook.com | Dubai, UAE | ")
    _docx_hyperlink(contact, "https://ae.linkedin.com/in/farhanahmedsales", "LinkedIn")
    document.add_heading("Professional Summary", level=1)
    document.add_paragraph("Automotive sales leader with a record of beating quarterly targets.")
    document.add_heading("Experience", level=1)
    document.add_paragraph("Sales Manager, Emirates Motors — Mar 2019 – Present")
    document.add_paragraph("Led a team of 12 and grew showroom revenue 18%.", style="List Bullet")
    document.add_paragraph("Sales Executive, Al Noor Cars — Jan 2016 – Feb 2019")
    document.add_paragraph("Closed 20+ deals a month.", style="List Bullet")
    document.add_heading("Skills", level=1)
    document.add_paragraph("B2B Sales, CRM (Salesforce), Negotiation, Team Leadership")
    document.add_heading("Education", level=1)
    document.add_paragraph("MBA, Amity University Dubai, 2015")
    path = folder / "farhan_header.docx"
    document.save(str(path))
    return path, {
        "name": "Farhan Ahmed",
        "email": "farhan.ahmed.sales@outlook.com",
        "phone": "+971 50 123 4567",
        "skills": ["B2B Sales", "CRM (Salesforce)", "Negotiation", "Team Leadership"],
        "roles": ["Sales Manager", "Sales Executive"],
        "experience_years": 11.0,  # Jan 2016 to Dec 2026
        "linkedin": "https://ae.linkedin.com/in/farhanahmedsales",
        "naukri": "",
        "city": "Dubai (United Arab Emirates)",
    }


def docx_two_column_table(folder: Path) -> tuple[Path, dict]:
    from docx import Document

    document = Document()
    table = document.add_table(rows=1, cols=2)
    left, right = table.rows[0].cells
    left.paragraphs[0].text = "CONTACT"
    for text in ("9876501234", "meera.iyer.hr@gmail.com", "Chennai, Tamil Nadu", "SKILLS",
                 "Recruitment", "Onboarding", "Payroll", "HRMS", "LANGUAGES", "Tamil", "English"):
        left.add_paragraph(text)
    right.paragraphs[0].text = "MEERA IYER"
    right.add_paragraph("HR Executive")
    for text in ("PROFILE", "HR professional handling hiring for retail stores.", "EXPERIENCE",
                 "HR Executive | Trends Retail | Mar'22 – Till Date", "Hired 150+ store staff a year.",
                 "EDUCATION", "MBA (HR), University of Madras, 2021"):
        right.add_paragraph(text)
    path = folder / "meera_table.docx"
    document.save(str(path))
    return path, {
        "name": "MEERA IYER",
        "email": "meera.iyer.hr@gmail.com",
        "phone": "9876501234",
        "skills": ["Recruitment", "Onboarding", "Payroll", "HRMS"],
        "roles": ["HR Executive"],
        "experience_years": 5.0,  # Mar 2022 to Dec 2026 = 58 months
        "linkedin": "",
        "naukri": "",
        "city": "Chennai",
    }


def fresher_with_internship(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        rows = [
            (18, True, "Ankit Raj"),
            (10, False, "+91 7004 123 456 · ankitraj.dev@gmail.com · Patna, Bihar"),
            (10, False, "github.com/ankitraj · linkedin.com/in/ankit-raj-07"),
            (12, True, "OBJECTIVE"),
            (10, False, "Final year B.Tech student seeking a role as a Frontend Developer."),
            (12, True, "INTERNSHIP"),
            (10, True, "Web Development Intern, Codsoft (May 2025 – Jul 2025)"),
            (10, False, "• Built landing pages in React."),
            (12, True, "PROJECTS"),
            (10, False, "Expense Tracker — React, Firebase (2025)"),
            (12, True, "SKILLS"),
            (10, False, "HTML, CSS, JavaScript, React, Tailwind CSS, Git"),
            (12, True, "EDUCATION"),
            (10, False, "B.Tech CSE, NIT Patna, 2022 – 2026"),
        ]
        y = height - 60
        for size, bold, text in rows:
            _text(pdf, 50, y, text, size, bold)
            y -= size + 8

    path = _pdf(folder / "ankit_fresher.pdf", draw)
    return path, {
        "name": "Ankit Raj",
        "email": "ankitraj.dev@gmail.com",
        "phone": "+91 7004 123 456",
        "skills": ["HTML", "CSS", "JavaScript", "React", "Tailwind CSS", "Git"],
        "roles": ["Frontend Developer"],
        "experience_years": 0.0,
        "linkedin": "https://linkedin.com/in/ankit-raj-07",
        "naukri": "",
        "city": "Patna",
    }


def uk_year_only_dates(folder: Path) -> tuple[Path, dict]:
    def draw(pdf, width, height):
        rows = [
            (20, True, "Oliver Brown"),
            (11, False, "Senior Software Engineer"),
            (9, False, "London, UK  •  +44 7700 900123  •  oliver.brown@protonmail.com"),
            (12, True, "Experience"),
            (10, True, "Senior Software Engineer, Monzo   2018 – Present"),
            (10, False, "• Payments platform in Go and Kotlin."),
            (10, True, "Software Engineer, Sky   2015 – 2018"),
            (10, False, "• Video streaming back end."),
            (12, True, "Skills"),
            (10, False, "Go, Kotlin, PostgreSQL, Kafka, Kubernetes"),
            (12, True, "Education"),
            (10, False, "BSc Computer Science, University of Manchester, 2014"),
        ]
        y = height - 60
        for size, bold, text in rows:
            _text(pdf, 50, y, text, size, bold)
            y -= size + 8

    path = _pdf(folder / "oliver_uk.pdf", draw)
    return path, {
        "name": "Oliver Brown",
        "email": "oliver.brown@protonmail.com",
        "phone": "+44 7700 900123",
        "skills": ["Go", "Kotlin", "PostgreSQL", "Kafka", "Kubernetes"],
        "roles": ["Senior Software Engineer", "Software Engineer"],
        "experience_years": 12.0,  # 2015 to 2026
        "linkedin": "",
        "naukri": "",
        "city": "London (United Kingdom)",
    }


BUILDERS = (
    canva_sidebar_name_last,
    cv_title_above_name,
    letter_spaced_name_headline,
    docx_name_in_page_header,
    docx_two_column_table,
    fresher_with_internship,
    uk_year_only_dates,
)


def build_layouts(folder: Path) -> list[tuple[Path, dict]]:
    folder.mkdir(parents=True, exist_ok=True)
    return [builder(folder) for builder in BUILDERS]
