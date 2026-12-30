"""The placement team's report: usage, improvement, outcomes, readiness and skill gaps,
compared by batch, course or specialisation, plus company readiness for each
shared job description and the list of inactive students.

Only students who accepted the institution's invitation (status "active") are
included. Every number comes from the same per-student summary the student
sees on their own Progress page.
"""

from __future__ import annotations

import time
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Callable

from . import institution_db, prep_db
from .readiness import LEVEL_NAMES, LEVELS, for_student
from .student_report import light_summary

GROUP_FIELDS = {"batch": "Batch", "course": "Course", "specialisation": "Specialisation"}
NOT_SET = "Not set"
JD_READY_MATCH = 60  # a student "matches" a job description when they show 60%+ of its skills


def _ts(value: Any) -> float | None:
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, datetime):
        return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).timestamp()
    try:
        moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None
    return (moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)).timestamp()


def _iso(ts: float | None) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).isoformat() if ts else ""


def _avg(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def student_row(member: dict[str, Any], profile: dict[str, Any], act: dict[str, Any], reminded_at: float | None,
                now: float) -> dict[str, Any]:
    email = member["user_email"]
    summary = light_summary(email, profile)
    times = [t for t in (_ts(value) for value in [member.get("last_login_at"), *act.get("times", [])]) if t]
    last_active = max(times) if times else None
    counts = summary["outcomes"]["counts"]
    resume, test, interview = summary["resume_score"], summary["mock_test"], summary["mock_interview"]
    index = for_student(email)
    ready = {"score": index["total"], "label": index["level_name"]}
    jd_gaps: list[str] = []
    for record in prep_db.job_descriptions(email, limit=5):
        for skill in (record.get("analysis") or {}).get("missing") or []:
            if skill not in jd_gaps:
                jd_gaps.append(skill)
    skills = list(dict.fromkeys([*summary["resume_gaps"], *jd_gaps]))[:8]
    return {
        "email": email,
        "name": member.get("display_name") or profile.get("name") or "",
        "batch": member.get("batch") or "",
        "course": member.get("course") or "",
        "specialisation": member.get("specialisation") or "",
        "joined_at": _iso(_ts(member.get("joined_at"))),
        "last_active": _iso(last_active),
        "days_inactive": int((now - last_active) // 86400) if last_active else None,
        "reminded_at": _iso(reminded_at),
        "completion": summary["completion"]["percent"],
        "missing": summary["completion"]["missing"],
        "resume_score": resume,
        "mock_test": {**test, "count": act.get("tests", test["count"])},
        "mock_interview": {**interview, "count": act.get("interviews", interview["count"])},
        "runs": act.get("runs", 0),
        "outcomes": counts,
        "readiness": ready,
        "skills_to_improve": skills,
    }


def _metric(rows: list[dict[str, Any]], key: str) -> dict[str, Any]:
    started = [row[key]["first"] for row in rows if row[key]["first"] is not None]
    latest = [row[key]["latest"] for row in rows if row[key]["latest"] is not None]
    changes = [row[key]["change"] for row in rows if row[key]["change"] is not None]
    return {"first": _avg(started), "latest": _avg(latest), "change": _avg(changes),
            "improved": sum(1 for value in changes if value > 0), "students": len(latest)}


def summarise(rows: list[dict[str, Any]], now: float) -> dict[str, Any]:
    """Totals for one group of students."""
    ready_scores = [row["readiness"]["score"] for row in rows if row["readiness"]["score"] is not None]
    outcome_totals = {kind: {"total": sum(row["outcomes"][kind]["total"] for row in rows),
                             "confirmed": sum(row["outcomes"][kind]["confirmed"] for row in rows)}
                      for kind in prep_db.OUTCOME_KINDS}
    gaps = Counter(skill for row in rows for skill in row["skills_to_improve"])
    labels = Counter(row["readiness"]["label"] for row in rows)
    active = lambda days: sum(1 for row in rows if row["days_inactive"] is not None and row["days_inactive"] < days)  # noqa: E731
    return {
        "students": len(rows),
        "active_7": active(7),
        "active_30": active(30),
        "mock_tests": sum(row["mock_test"]["count"] for row in rows),
        "mock_interviews": sum(row["mock_interview"]["count"] for row in rows),
        "runs": sum(row["runs"] for row in rows),
        "completion": _avg([row["completion"] for row in rows]),
        "readiness": _avg(ready_scores),
        "readiness_levels": {LEVEL_NAMES[level]: labels.get(LEVEL_NAMES[level], 0) for level in LEVELS},
        "resume_score": _metric(rows, "resume_score"),
        "mock_test": _metric(rows, "mock_test"),
        "mock_interview": _metric(rows, "mock_interview"),
        "outcomes": outcome_totals,
        "placed_students": sum(1 for row in rows if row["outcomes"]["placed"]["total"]),
        "skill_gaps": [{"skill": skill, "students": count} for skill, count in gaps.most_common(8)],
    }


def _company_readiness(institution_id: int, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    included = {row["email"] for row in rows}
    copies = [item for item in institution_db.copies(institution_id) if item["user_email"] in included]
    tests = institution_db.practice_for_jobs([f"jd:jd-{item['job_description_id']}" for item in copies])
    out = []
    for jd in institution_db.shared_jds(institution_id):
        mine = [item for item in copies if item["institution_jd_id"] == jd["id"]]
        matches, missing, practised, best = [], Counter(), 0, []
        for item in mine:
            record = prep_db.job_description(item["user_email"], item["job_description_id"])
            if not record:
                continue  # the student deleted their copy
            analysis = record.get("analysis") or {}
            matches.append(float(analysis.get("match_percent") or 0))
            missing.update(analysis.get("missing") or [])
            score = (tests.get(f"jd:jd-{item['job_description_id']}") or {}).get(item["user_email"])
            if score is not None:
                practised += 1
                best.append(score)
        out.append({
            "id": jd["id"], "company": jd.get("company") or "", "title": jd.get("title") or "",
            "batches": jd.get("batches") or [], "shared_with": len(matches),
            "average_match": _avg(matches), "matching": sum(1 for value in matches if value >= JD_READY_MATCH),
            "practised": practised, "average_test": _avg(best),
            "top_missing": [{"skill": skill, "students": count} for skill, count in missing.most_common(5)],
        })
    return out


def build(institution_id: int, profile_for: Callable[[str], dict[str, Any]], *, filters: dict[str, str] | None = None,
          group_by: str = "batch", inactive_days: int = 7) -> dict[str, Any]:
    now = time.time()
    filters = {key: value for key, value in (filters or {}).items() if key in GROUP_FIELDS and value}
    group_by = group_by if group_by in GROUP_FIELDS else "batch"
    everyone = institution_db.students(institution_id)
    members = [m for m in everyone if m["status"] == "active" and all((m.get(k) or "") == v for k, v in filters.items())]
    act = institution_db.activity([m["user_email"] for m in members])
    reminders = institution_db.last_reminders(institution_id)
    rows = [student_row(m, profile_for(m["user_email"]), act.get(m["user_email"], {}), reminders.get(m["user_email"]), now)
            for m in members]
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        groups.setdefault(row[group_by] or NOT_SET, []).append(row)
    pending = [m for m in everyone if m["status"] == "invited" and all((m.get(k) or "") == v for k, v in filters.items())]
    inactive = [row for row in rows if row["days_inactive"] is None or row["days_inactive"] >= inactive_days]
    return {
        "generated_at": _iso(now),
        "filters": filters,
        "group_by": group_by,
        "group_label": GROUP_FIELDS[group_by],
        "options": institution_db.batches(institution_id),
        "invitations": {"pending": len(pending), "declined": sum(1 for m in everyone if m["status"] == "declined"),
                        "left": sum(1 for m in everyone if m["status"] == "left")},
        "totals": summarise(rows, now),
        "groups": [{"name": name, **summarise(items, now)} for name, items in sorted(groups.items(), key=lambda pair: (pair[0] == NOT_SET, pair[0]))],
        "companies": _company_readiness(institution_id, rows),
        "students": sorted(rows, key=lambda row: (row[group_by] or "~", row["name"] or row["email"])),
        "inactive_days": inactive_days,
        "inactive": [row["email"] for row in inactive],
    }


# ------------------------------------------------------------- downloads
def _pair_text(pair: dict[str, Any]) -> str:
    if pair.get("latest") is None:
        return "-"
    if pair.get("first") is None or pair.get("change") is None:
        return f"{pair['latest']:g}"
    return f"{pair['first']:g} > {pair['latest']:g}"


def _outcome_text(outcomes: dict[str, Any], kind: str) -> str:
    item = outcomes[kind]
    return f"{item['total']} ({item['confirmed']} confirmed)" if kind in {"offer", "placed"} else str(item["total"])


def table_rows(report: dict[str, Any]) -> dict[str, list[list[Any]]]:
    """The report as plain tables, shared by the Excel and PDF downloads."""
    label = report["group_label"]
    groups = [[label, "Students", "Active (7 days)", "Readiness", "Job Ready", "Resume score (start > now)", "Mock test % (start > now)",
               "Interview (start > now)", "Applications", "Interview calls", "Offers", "Placed", "Top skill gaps"]]
    for group in report["groups"]:
        groups.append([
            group["name"], group["students"], group["active_7"], "-" if group["readiness"] is None else group["readiness"], group["readiness_levels"]["Job Ready"],
            _pair_text(group["resume_score"]), _pair_text(group["mock_test"]), _pair_text(group["mock_interview"]),
            group["outcomes"]["application"]["total"], group["outcomes"]["interview"]["total"],
            _outcome_text(group["outcomes"], "offer"), _outcome_text(group["outcomes"], "placed"),
            ", ".join(f"{gap['skill']} ({gap['students']})" for gap in group["skill_gaps"][:5]),
        ])
    students = [["Name", "Email", "Batch", "Course", "Specialisation", "Last active", "Profile %", "Resume score start", "Resume score now",
                 "Mock tests", "Mock test % start", "Mock test % now", "Interviews", "Interview start", "Interview now", "Readiness",
                 "Level", "Applications", "Interview calls", "Offers", "Offers confirmed", "Placed", "Placed confirmed", "Skills to improve"]]
    for row in report["students"]:
        students.append([
            row["name"], row["email"], row["batch"], row["course"], row["specialisation"], row["last_active"][:10] or "Never",
            row["completion"], row["resume_score"]["first"], row["resume_score"]["latest"], row["mock_test"]["count"],
            row["mock_test"]["first"], row["mock_test"]["latest"], row["mock_interview"]["count"], row["mock_interview"]["first"],
            row["mock_interview"]["latest"], row["readiness"]["score"], row["readiness"]["label"],
            row["outcomes"]["application"]["total"], row["outcomes"]["interview"]["total"], row["outcomes"]["offer"]["total"],
            row["outcomes"]["offer"]["confirmed"], row["outcomes"]["placed"]["total"], row["outcomes"]["placed"]["confirmed"],
            ", ".join(row["skills_to_improve"]),
        ])
    companies = [["Company", "Role", "Batches", "Shared with", f"Matching {JD_READY_MATCH}%+ of skills", "Average skill match %",
                  "Took the mock test", "Average mock test %", "Most missing skills"]]
    for item in report["companies"]:
        companies.append([
            item["company"], item["title"], ", ".join(item["batches"]) or "All", item["shared_with"], item["matching"],
            item["average_match"], item["practised"], item["average_test"],
            ", ".join(f"{gap['skill']} ({gap['students']})" for gap in item["top_missing"]),
        ])
    inactive = [["Name", "Email", "Batch", "Last active", "Days inactive", "Last reminder"]]
    for row in report["students"]:
        if row["email"] in report["inactive"]:
            inactive.append([row["name"], row["email"], row["batch"], row["last_active"][:10] or "Never",
                             row["days_inactive"], row["reminded_at"][:10]])
    return {"groups": groups, "students": students, "companies": companies, "inactive": inactive}


def excel(report: dict[str, Any], institution_name: str) -> bytes:
    from .xlsx_writer import workbook

    tables = table_rows(report)
    totals = report["totals"]
    summary = [
        ["Report", f"{institution_name}: student progress"],
        ["Generated", report["generated_at"][:16].replace("T", " ") + " UTC"],
        ["Filters", ", ".join(f"{GROUP_FIELDS[k]}: {v}" for k, v in report["filters"].items()) or "All students"],
        ["Students sharing progress", totals["students"]],
        ["Invitations not yet accepted", report["invitations"]["pending"]],
        ["Active in the last 7 days", totals["active_7"]],
        ["Average readiness", totals["readiness"]],
        [" / ".join(LEVEL_NAMES[level] for level in LEVELS),
         " / ".join(str(totals["readiness_levels"][LEVEL_NAMES[level]]) for level in LEVELS)],
        ["Mock tests taken", totals["mock_tests"]],
        ["Mock interviews taken", totals["mock_interviews"]],
        ["Offers (confirmed)", _outcome_text(totals["outcomes"], "offer")],
        ["Placed (confirmed)", _outcome_text(totals["outcomes"], "placed")],
        ["Note", "Offers and placements entered by students stay unconfirmed until the placement team confirms them."],
    ]
    return workbook([("Summary", summary), (f"By {report['group_label'].lower()}", tables["groups"]),
                     ("Students", tables["students"]), ("Company readiness", tables["companies"]),
                     ("Inactive students", tables["inactive"])])


def pdf(report: dict[str, Any], institution_name: str) -> bytes:
    import io
    from xml.sax.saxutils import escape

    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    styles = getSampleStyleSheet()
    small = styles["BodyText"].clone("small", fontSize=7.5, leading=9.5)
    head = small.clone("head", fontName="Helvetica-Bold")
    tables = table_rows(report)
    totals = report["totals"]

    def grid(rows: list[list[Any]], widths: list[float] | None = None) -> Table:
        data = [[Paragraph(escape("" if value is None else str(value)), head if r == 0 else small) for value in row]
                for r, row in enumerate(rows)]
        table = Table(data, colWidths=widths, repeatRows=1)
        table.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#9fb3b3")),
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e3eeee")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ]))
        return table

    story = [
        Paragraph(escape(f"{institution_name}: student progress"), styles["Title"]),
        Paragraph(escape(f"Generated {report['generated_at'][:16].replace('T', ' ')} UTC. "
                         + (", ".join(f"{GROUP_FIELDS[k]}: {v}" for k, v in report["filters"].items()) or "All students") + "."), styles["BodyText"]),
        Spacer(1, 4 * mm),
        grid([["Students sharing progress", "Invitations pending", "Active (7 days)", "Average readiness", "Mock tests", "Interviews",
               "Offers", "Placed"],
              [totals["students"], report["invitations"]["pending"], totals["active_7"], totals["readiness"] if totals["readiness"] is not None else "-",
               totals["mock_tests"], totals["mock_interviews"], _outcome_text(totals["outcomes"], "offer"),
               _outcome_text(totals["outcomes"], "placed")]]),
        Spacer(1, 5 * mm),
        Paragraph(escape(f"By {report['group_label'].lower()}"), styles["Heading2"]),
        grid(tables["groups"]),
    ]
    if len(tables["companies"]) > 1:
        story += [Spacer(1, 5 * mm), Paragraph("Company readiness", styles["Heading2"]), grid(tables["companies"])]
    compact = [[row["name"] or row["email"], row["batch"] or "-", row["last_active"][:10] or "Never", row["completion"],
                _pair_text(row["resume_score"]), _pair_text(row["mock_test"]), _pair_text(row["mock_interview"]), row["readiness"]["label"],
                f"{row['outcomes']['application']['total']} / {row['outcomes']['interview']['total']} / "
                f"{row['outcomes']['offer']['total']} / {row['outcomes']['placed']['total']}", ", ".join(row["skills_to_improve"])]
               for row in report["students"]]
    story += [Spacer(1, 5 * mm), Paragraph("Students", styles["Heading2"]),
              grid([["Student", "Batch", "Last active", "Profile %", "Resume score", "Mock test %", "Interview", "Level",
                     "Applied / calls / offers / placed", "Skills to improve"], *compact])]
    story += [Spacer(1, 4 * mm), Paragraph("Offers and placements entered by students stay unconfirmed until the placement team confirms them. "
                                           "Readiness is the average of the latest resume, mock test and interview scores.", small)]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=landscape(A4), leftMargin=12 * mm, rightMargin=12 * mm, topMargin=12 * mm, bottomMargin=12 * mm,
                      title=f"{institution_name} student progress").build(story)
    return buffer.getvalue()
