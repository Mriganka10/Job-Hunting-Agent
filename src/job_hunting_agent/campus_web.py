"""Endpoints of the institutional dashboard and the student's sharing and readiness pages.

Every route works out the viewer again (college, role, programme) and checks the
student's consent at the time of the request. Opened records and downloads are
written to the access log.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from pathlib import Path
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Body,
    Cookie,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import (
    FileResponse,
    HTMLResponse,
    JSONResponse,
    RedirectResponse,
    Response,
)

from . import access, campus, campus_db, readiness
from .db import normalize_email

router = APIRouter()
SESSION = "job_agent_session"
LINK_SECONDS = 300


def _web():
    from . import web

    return web


def _viewer(session: str | None, request: Request) -> campus.Viewer:
    web = _web()
    email = web.require_user(session)
    params = request.query_params
    try:
        return campus.viewer_for(email, college=int(request.cookies.get("jha_college") or 0),
                                 preview=params.get("as", ""), preview_programme=int(params.get("as_programme") or 0))
    except campus.Denied as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError:
        raise HTTPException(status_code=400, detail="Choose a programme from the list.") from None


def _allow(viewer: campus.Viewer, permission: str) -> None:
    try:
        viewer.require(permission)
    except campus.Denied as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


def _limit(name: str, key: str) -> None:
    _web().enforce_limit(name, key)


def _member(viewer: campus.Viewer, member_id: int) -> dict[str, Any]:
    try:
        return campus.visible_member(viewer, member_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


def _bad(exc: Exception) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


# ------------------------------------------------------------------ links that expire (resumes, offer letters)
def _sign(payload: dict[str, Any]) -> str:
    body = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    mac = hmac.new(_web().APP_SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{body}.{mac}"


def _unsign(token: str) -> dict[str, Any] | None:
    try:
        body, mac = token.rsplit(".", 1)
        expected = hmac.new(_web().APP_SECRET.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(mac, expected):
            return None
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (ValueError, TypeError):
        return None
    return payload if float(payload.get("exp") or 0) >= time.time() else None


def _file_link(uri: str, path: str, name: str, viewer_email: str) -> str:
    from .storage import presigned_download_url

    if uri.startswith("s3://"):
        return presigned_download_url(uri, expires_in=LINK_SECONDS)
    return "/api/institution/file/" + _sign({"p": path, "n": name, "v": normalize_email(viewer_email), "exp": time.time() + LINK_SECONDS})


@router.get("/api/institution/file/{token}")
def institution_file(token: str, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> FileResponse:
    payload = _unsign(token)
    email = _web().require_user(job_agent_session)
    if not payload or payload.get("v") != normalize_email(email):
        raise HTTPException(status_code=410, detail="This link has expired. Open the record again.")
    path = Path(payload["p"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="The file is no longer available.")
    return FileResponse(path, filename=payload.get("n") or path.name, headers={"Cache-Control": "no-store"})


# ------------------------------------------------------------------ pages
def _page(request: Request, session: str | None, lang: str | None, screen: str, **extra: Any) -> HTMLResponse:
    from .campus_pages import render

    web = _web()
    email = web.current_user_email(session)
    if not email:
        return RedirectResponse("/institution/login", status_code=303)
    try:
        viewer = campus.viewer_for(email, college=int(request.cookies.get("jha_college") or 0))
    except campus.Denied as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return web._localized(render(screen, viewer, **extra), lang)


@router.get("/institution", response_class=HTMLResponse)
def institution_home(request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> RedirectResponse:
    """Placement staff open on Follow-up (their daily work); Deans and directors open on Overview."""
    web = _web()
    email = web.current_user_email(job_agent_session)
    if not email:
        return RedirectResponse("/institution/login", status_code=303)
    try:
        viewer = campus.viewer_for(email, college=int(request.cookies.get("jha_college") or 0))
    except campus.Denied as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return RedirectResponse("/institution/follow-up" if viewer.role == "staff" else "/institution/overview", status_code=303)


@router.get("/institution/college/{institution_id}")
def choose_college(institution_id: int, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> RedirectResponse:
    """Kairoz admins (and staff of more than one college) pick which college to open."""
    email = _web().require_user(job_agent_session)
    allowed = campus_db.all_institution_ids() if access.is_admin(email) else [int(item["id"]) for item in campus_db.staff_institutions(email)]
    if institution_id not in allowed:
        raise HTTPException(status_code=403, detail="You cannot open this college.")
    response = RedirectResponse("/institution/overview", status_code=303)
    response.set_cookie("jha_college", str(institution_id), httponly=True, samesite="lax", secure=_web().COOKIE_SECURE)
    return response


for _path, _screen in (("overview", "overview"), ("students", "students"), ("follow-up", "follow_up"), ("jobs", "jobs"),
                       ("reports", "reports"), ("settings", "settings")):
    def _make(screen: str):
        def page(request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION),
                 jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
            return _page(request, job_agent_session, jha_lang, screen)
        page.__name__ = f"institution_{screen}_page"
        return page
    router.add_api_route(f"/institution/{_path}", _make(_screen), methods=["GET"], response_class=HTMLResponse)


@router.get("/institution/students/{member_id}", response_class=HTMLResponse)
def institution_student_page(member_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION),
                             jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    return _page(request, job_agent_session, jha_lang, "student", member_id=member_id)


@router.get("/institution/jobs/{jd_id}", response_class=HTMLResponse)
def institution_job_page(jd_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION),
                         jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    return _page(request, job_agent_session, jha_lang, "job", jd_id=jd_id)


# ------------------------------------------------------------------ viewer, lists for the forms
@router.get("/api/institution/me")
def institution_me(request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    programmes = campus_db.programmes(viewer.institution_id)
    colleges = ([{"id": item, "name": (campus_db.institution(item) or {}).get("name", "")} for item in campus_db.all_institution_ids()]
                if viewer.actual_role == "kairoz" else [{"id": int(item["id"]), "name": item["name"]} for item in campus_db.staff_institutions(viewer.email)])
    return {
        "email": viewer.email, "college": {"id": viewer.institution_id, "name": viewer.institution_name}, "colleges": colleges,
        "role": viewer.role, "role_name": viewer.role_name, "actual_role": viewer.actual_role, "previewing": viewer.previewing,
        "programme_id": viewer.programme_id, "can": {key: getattr(viewer, key) for key in ("can_edit", "can_confirm", "can_note", "can_settings", "can_preview")},
        "programmes": [{"id": int(row["id"]), "label": campus_db.programme_label(row)} for row in programmes],
        "batches": [{"id": int(row["id"]), "label": campus_db.batch_label(row), "programme_id": int(row["programme_id"] or 0),
                     "end_year": int(row["end_year"])} for row in campus_db.batches(viewer.institution_id)],
        "staff": [{"email": row["user_email"], "name": row.get("display_name") or ""} for row in campus_db.staff(viewer.institution_id)
                  if row["status"] == "active" and row["staff_role"] in {"head", "staff", "director"}],
        "counts": campus.nav_counts(viewer),
        "levels": [{"key": key, "name": readiness.LEVEL_NAMES[key]} for key in readiness.LEVELS],
    }


# ------------------------------------------------------------------ overview and lists
@router.get("/api/institution/overview")
def institution_overview(request: Request, programme: int = 0, batch: int = 0,
                         job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    return campus.overview(viewer, {"programme": programme, "batch": batch})


def _student_params(request: Request) -> dict[str, Any]:
    keys = ("q", "level", "programme", "batch", "active", "follow_up", "verified", "sort")
    return {key: request.query_params.get(key, "") for key in keys}


@router.get("/api/institution/students")
def institution_students_list(request: Request, page: int = Query(default=1, ge=1), page_size: int = Query(default=campus.PAGE_SIZE, ge=10, le=200),
                              job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    rows = campus.filter_rows(campus.student_rows(viewer), _student_params(request))
    start = (page - 1) * page_size
    return {"items": rows[start:start + page_size], "total": len(rows), "page": page, "page_size": page_size,
            "not_agreed": sum(1 for row in campus.scoped_members(viewer) if row["status"] != "active")}


@router.get("/api/institution/students/export.{fmt}")
def institution_students_export(fmt: str, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> Response:
    from .xlsx_writer import workbook

    viewer = _viewer(job_agent_session, request)
    if fmt != "xlsx":
        raise HTTPException(status_code=404, detail="Download as Excel.")
    _limit("campus_export", viewer.email)
    rows = campus.filter_rows(campus.student_rows(viewer), _student_params(request))
    head = ["Name", "Email", "Roll number", "Programme", "Batch", "Level", "Score", "Days since last activity", "Details confirmed", "On follow-up"]
    data = [[row["name"], row["email"], row["roll_no"], row["programme"], row["batch"], readiness.LEVEL_NAMES[row["level"]],
             row["score"] if row["score"] is not None else "", row["days_inactive"] if row["days_inactive"] is not None else "",
             "Yes" if row["verified"] else "No", "Yes" if row["follow_up"] else "No"] for row in rows]
    campus_db.log(viewer.institution_id, viewer.email, "students_exported", detail=f"{len(rows)} students")
    return Response(workbook([("Students", [head, *data])]), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": 'attachment; filename="students.xlsx"', "Cache-Control": "no-store"})


@router.get("/api/institution/invitations")
def institution_invitations(request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    rows = campus.invitation_rows(viewer, dict(request.query_params))
    return {"items": rows, "total": len(rows)}


@router.post("/api/institution/students/import")
async def institution_import(request: Request, background_tasks: BackgroundTasks, file: Annotated[UploadFile | None, File()] = None,
                             text: Annotated[str, Form()] = "", send_email: Annotated[str, Form()] = "true",
                             job_agent_session: Annotated[str | None, Cookie(alias=SESSION)] = None) -> dict:
    """Upload the student list (CSV). A list with any wrong or duplicate row is rejected with every problem listed."""
    web = _web()
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_edit")
    _limit("campus_import", viewer.email)
    if file is not None and file.filename:
        if Path(file.filename).suffix.lower() not in {".csv", ".txt"}:
            raise HTTPException(status_code=400, detail="Upload a CSV file (in Excel: File, Save as, CSV).")
        data = await file.read(2 * 1024 * 1024 + 1)
        if len(data) > 2 * 1024 * 1024:
            raise HTTPException(status_code=413, detail="This file is larger than 2 MB.")
        text = data.decode("utf-8-sig", errors="replace")
    rows, errors = campus.parse_import(viewer.institution_id, text)
    if errors:
        return JSONResponse({"detail": "Nothing was imported. Fix these rows and upload the list again.", "errors": errors[:200]}, status_code=422)
    if viewer.role == "director":
        rows = [row for row in rows if int(row.get("programme_id") or 0) == viewer.programme_id]
    result = campus_db.import_students(viewer.institution_id, rows, viewer.email)
    emailed = send_email.lower() in {"true", "1", "on", "yes"} and web._email_configured() and bool(result["invited"])
    if emailed:
        background_tasks.add_task(_send_invites, viewer.institution_name, result["invited"], str(request.base_url).rstrip("/"))
    campus_db.log(viewer.institution_id, viewer.email, "students_imported", detail=f"{len(result['invited'])} new, {len(result['updated'])} updated")
    return {**result, "emailed": emailed}


def _send_invites(name: str, emails: list[str], base_url: str) -> None:
    web = _web()
    for email in emails:
        web._send_notice_email(
            email, f"{name} invited you to Job Hunting Agent",
            f"{name}'s placement cell would like to support your placement through Job Hunting Agent.\n\n"
            f"Sign in at {base_url} with this email address ({email}). You can then agree to share your progress, or not. "
            "You can use Job Hunting Agent either way.",
        )


# ------------------------------------------------------------------ one student
@router.get("/api/institution/students/{member_id}")
def institution_student(member_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _member(viewer, member_id)
    record = campus.student_record(viewer, member_id)
    campus_db.log(viewer.institution_id, viewer.email, "record_opened", record["email"])
    return record


@router.patch("/api/institution/students/{member_id}/verify")
def institution_verify(member_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_confirm")
    row = _member(viewer, member_id)
    if not row.get("academics_updated_at"):
        raise HTTPException(status_code=409, detail="The student has not entered academic details yet.")
    campus_db.verify(viewer.institution_id, member_id, viewer.email)
    campus_db.log(viewer.institution_id, viewer.email, "academics_confirmed", row["user_email"])
    return {"status": "confirmed"}


@router.patch("/api/institution/students/{member_id}/academics")
def institution_edit_academics(member_id: int, request: Request, payload: Annotated[dict, Body()],
                               job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    """The college corrects details; its own corrections count as confirmed."""
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_confirm")
    row = _member(viewer, member_id)
    try:
        values = campus.clean_academics(viewer.institution_id, payload, member_id=member_id, require=False)
    except ValueError as exc:
        raise _bad(exc) from exc
    if viewer.role == "director" and values["programme_id"] and values["programme_id"] != viewer.programme_id:
        raise HTTPException(status_code=403, detail="You can only place students in your own programme.")
    campus_db.save_academics(viewer.institution_id, member_id, {**values, **campus.legacy_text(viewer.institution_id, values)},
                             by=viewer.email, verified=True)
    campus_db.log(viewer.institution_id, viewer.email, "academics_edited", row["user_email"])
    return {"status": "saved"}


@router.get("/api/institution/students/{member_id}/resume")
def institution_student_resume(member_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    """Only for a student who agreed to the wording that includes the resume. The link expires after five minutes."""
    from .db import user_profile

    viewer = _viewer(job_agent_session, request)
    row = _member(viewer, member_id)
    if int(row.get("consent_version") or 0) < campus_db.CONSENT_VERSION:
        raise HTTPException(status_code=403, detail="This student agreed to share scores only. The resume is shown after they agree to the updated wording.")
    _limit("campus_export", viewer.email)
    saved = user_profile(row["user_email"]) or {}
    path, uri = str(saved.get("resume_path") or ""), str(saved.get("resume_uri") or "")
    if not uri and not (path and Path(path).is_file()):
        raise HTTPException(status_code=404, detail="This student has not uploaded a resume yet.")
    campus_db.log(viewer.institution_id, viewer.email, "resume_opened", row["user_email"])
    return {"url": _file_link(uri, path, Path(path or uri).name, viewer.email), "expires_in": LINK_SECONDS}


@router.post("/api/institution/students/{member_id}/notes")
def institution_add_note(member_id: int, request: Request, payload: Annotated[dict, Body()],
                         job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_note")
    row = _member(viewer, member_id)
    _limit("campus_edit", viewer.email)
    note = " ".join(str(payload.get("note") or "").split())[:1000]
    if not note:
        raise HTTPException(status_code=400, detail="Write the note first.")
    case = campus_db.open_follow_up_for(viewer.institution_id, row["user_email"])
    campus_db.add_note(viewer.institution_id, row["user_email"], note, viewer.email, int(case["id"]) if case else 0)
    return {"status": "saved"}


@router.post("/api/institution/students/{member_id}/remind")
def institution_remind(member_id: int, request: Request, background_tasks: BackgroundTasks, payload: Annotated[dict, Body()],
                       job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    from . import institution_db

    web = _web()
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_note")
    row = _member(viewer, member_id)
    web.enforce_limit("institution_reminder", viewer.email)
    message = " ".join(str(payload.get("message") or "").split())[:500] or web.DEFAULT_REMINDER
    last = institution_db.last_reminders(viewer.institution_id).get(row["user_email"], 0)
    if time.time() - last < web.REMINDER_GAP_SECONDS:
        raise HTTPException(status_code=409, detail="This student was reminded recently. Try again later.")
    emailed = web._email_configured()
    institution_db.add_reminder(viewer.institution_id, row["user_email"], message, viewer.email, emailed)
    if emailed:
        background_tasks.add_task(web._send_reminders, viewer.institution_name, [row["user_email"]], message, str(request.base_url).rstrip("/"))
    return {"status": "sent", "emailed": emailed}


# ------------------------------------------------------------------ offers and the final outcome
async def _save_proof(file: UploadFile | None, institution_id: int, email: str) -> tuple[str, str]:
    from .storage import upload_file

    if file is None or not file.filename:
        return "", ""
    suffix = Path(file.filename).suffix.lower()
    if suffix not in {".pdf", ".png", ".jpg", ".jpeg"}:
        raise HTTPException(status_code=400, detail="Upload the offer or admission letter as PDF, PNG or JPG.")
    data = await file.read(5 * 1024 * 1024 + 1)
    if len(data) > 5 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="The letter is larger than 5 MB.")
    folder = _web()._user_data_dir(email) / "offers"   # the student's own folder: deleted with their account
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"proof-{int(time.time() * 1000)}{suffix}"
    target.write_bytes(data)
    uri = upload_file(target, f"campus/{int(institution_id)}/{hashlib.sha256(normalize_email(email).encode()).hexdigest()[:16]}") or str(target)
    return uri, Path(file.filename).name[:120]


@router.post("/api/institution/students/{member_id}/offers")
async def institution_add_offer(member_id: int, request: Request, company: Annotated[str, Form()] = "", role: Annotated[str, Form()] = "",
                                offered_on: Annotated[str, Form()] = "", fixed_pay: Annotated[str, Form()] = "",
                                variable_pay: Annotated[str, Form()] = "", accepted: Annotated[str, Form()] = "",
                                joining_on: Annotated[str, Form()] = "", proof: Annotated[UploadFile | None, File()] = None,
                                job_agent_session: Annotated[str | None, Cookie(alias=SESSION)] = None) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_confirm")
    row = _member(viewer, member_id)
    _limit("campus_edit", viewer.email)
    try:
        values = campus.clean_offer({"company": company, "role": role, "offered_on": offered_on, "fixed_pay": fixed_pay,
                                     "variable_pay": variable_pay, "accepted": accepted, "joining_on": joining_on})
    except ValueError as exc:
        raise _bad(exc) from exc
    values["proof_uri"], values["proof_name"] = await _save_proof(proof, viewer.institution_id, row["user_email"])
    offer_id = campus_db.add_offer(viewer.institution_id, row["user_email"], values, entered_by="placement", by=viewer.email, confirmed=True)
    campus_db.log(viewer.institution_id, viewer.email, "offer_added", row["user_email"], values["company"])
    return {"id": offer_id}


def _offer_or_404(viewer: campus.Viewer, offer_id: int) -> dict[str, Any]:
    item = campus_db.offer(viewer.institution_id, offer_id)
    member = campus_db.member_by_email(viewer.institution_id, item["user_email"]) if item else None
    if not item or not member or not campus.in_scope(viewer, member) or member["status"] != "active":
        raise HTTPException(status_code=404, detail="Offer not found.")
    return item


@router.patch("/api/institution/offers/{offer_id}")
def institution_update_offer(offer_id: int, request: Request, payload: Annotated[dict, Body()],
                             job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_confirm")
    item = _offer_or_404(viewer, offer_id)
    status = str(payload.get("status") or "")
    if status not in {"confirmed", "unconfirmed"}:
        raise HTTPException(status_code=400, detail="Status must be confirmed or unconfirmed.")
    confirmed = status == "confirmed"
    campus_db.update_offer(viewer.institution_id, offer_id, status=status, confirmed_by=viewer.email if confirmed else "",
                           confirmed_at=time.time() if confirmed else None)
    campus_db.log(viewer.institution_id, viewer.email, f"offer_{status}", item["user_email"], item["company"])
    return {"status": status}


@router.delete("/api/institution/offers/{offer_id}")
def institution_delete_offer(offer_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_confirm")
    item = _offer_or_404(viewer, offer_id)
    campus_db.delete_offer(viewer.institution_id, offer_id)
    campus_db.log(viewer.institution_id, viewer.email, "offer_deleted", item["user_email"], item["company"])
    return {"status": "deleted"}


@router.get("/api/institution/offers/{offer_id}/proof")
def institution_offer_proof(offer_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    item = _offer_or_404(viewer, offer_id)
    if not item.get("proof_uri"):
        raise HTTPException(status_code=404, detail="No letter was uploaded for this offer.")
    _limit("campus_export", viewer.email)
    campus_db.log(viewer.institution_id, viewer.email, "offer_letter_opened", item["user_email"], item["company"])
    uri = item["proof_uri"]
    return {"url": _file_link(uri, "" if uri.startswith("s3://") else uri, item.get("proof_name") or "offer", viewer.email)}


@router.put("/api/institution/students/{member_id}/outcome")
def institution_set_outcome(member_id: int, request: Request, payload: Annotated[dict, Body()],
                            job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_confirm")
    row = _member(viewer, member_id)
    outcome, offer_id = str(payload.get("outcome") or ""), int(payload.get("offer_id") or 0)
    try:
        campus.check_outcome(viewer.institution_id, row["user_email"], outcome, offer_id)
    except ValueError as exc:
        raise _bad(exc) from exc
    campus_db.set_final_outcome(viewer.institution_id, row["user_email"], batch_id=int(row.get("batch_id") or 0), outcome=outcome,
                                offer_id=offer_id if outcome == "placed" else 0, by=viewer.email, confirmed=True)
    campus_db.log(viewer.institution_id, viewer.email, "outcome_confirmed", row["user_email"], outcome)
    return {"status": "saved"}


# ------------------------------------------------------------------ follow-up
@router.get("/api/institution/follow-ups")
def institution_follow_ups(request: Request, status: str = "open", assigned: str = "", programme: int = 0, batch: int = 0,
                           job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    campus.ensure_scores(viewer.institution_id)
    if status not in {"open", "in_progress", "closed", ""}:
        status = "open"
    rows = campus.follow_up_rows(viewer, {"status": status, "assigned": assigned, "programme": programme, "batch": batch})
    return {"items": rows, "total": len(rows)}


@router.post("/api/institution/follow-ups")
def institution_add_follow_up(request: Request, payload: Annotated[dict, Body()],
                              job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    """Add a student by hand, with the reason."""
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_note")
    row = _member(viewer, int(payload.get("member_id") or 0))
    _limit("campus_edit", viewer.email)
    reason = " ".join(str(payload.get("reason") or "").split())[:200]
    if not reason:
        raise HTTPException(status_code=400, detail="Write why this student needs help.")
    assigned, due = _clean_assignment(viewer, payload)
    case = campus_db.open_follow_up_for(viewer.institution_id, row["user_email"])
    if case:
        if any(item.get("code") == "other" and item["text"] == reason for item in case["reasons"]):
            raise HTTPException(status_code=409, detail="This student is already on the list for this reason.")
        campus_db.set_follow_up_reasons(case["id"], [*case["reasons"], {"code": "other", "text": reason}])
        campus_db.update_follow_up(viewer.institution_id, case["id"], by=viewer.email,
                                   **({"assigned_to": assigned} if assigned else {}), **({"due_on": due} if due else {}))
        return {"id": int(case["id"])}
    case_id = campus_db.add_follow_up(viewer.institution_id, row["user_email"], [{"code": "other", "text": reason}], origin="manual",
                                      by=viewer.email, assigned_to=assigned, due_on=due)
    return {"id": case_id}


def _clean_assignment(viewer: campus.Viewer, payload: dict[str, Any]) -> tuple[str, str]:
    import re

    assigned = normalize_email(str(payload.get("assigned_to") or "")) if payload.get("assigned_to") else ""
    if assigned and not any(item["user_email"] == assigned and item["status"] == "active" for item in campus_db.staff(viewer.institution_id)):
        raise HTTPException(status_code=400, detail="Choose a person from your college's staff.")
    due = str(payload.get("due_on") or "")[:10]
    if due and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", due):
        raise HTTPException(status_code=400, detail="Use a due date like 2027-01-31.")
    return assigned, due


@router.patch("/api/institution/follow-ups/{follow_up_id}")
def institution_update_follow_up(follow_up_id: int, request: Request, payload: Annotated[dict, Body()],
                                 job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_note")
    case = campus_db.follow_up(viewer.institution_id, follow_up_id)
    member = campus_db.member_by_email(viewer.institution_id, case["user_email"]) if case else None
    if not case or not member or not campus.in_scope(viewer, member) or member["status"] != "active":
        raise HTTPException(status_code=404, detail="Follow-up not found.")
    _limit("campus_edit", viewer.email)
    changes: dict[str, Any] = {}
    if "assigned_to" in payload or "due_on" in payload:
        assigned, due = _clean_assignment(viewer, payload)
        if "assigned_to" in payload:
            changes["assigned_to"] = assigned
        if "due_on" in payload:
            changes["due_on"] = due
    if "status" in payload:
        status = str(payload["status"])
        if status not in campus_db.FOLLOW_UP_STATUSES:
            raise HTTPException(status_code=400, detail="Status must be open, in progress or closed.")
        if status != "closed" and case["status"] == "closed":
            other = campus_db.open_follow_up_for(viewer.institution_id, case["user_email"])
            if other and other["id"] != case["id"]:
                raise HTTPException(status_code=409, detail="This student already has an open follow-up.")
        changes["status"] = status
    if changes:
        campus_db.update_follow_up(viewer.institution_id, follow_up_id, by=viewer.email, **changes)
    note = " ".join(str(payload.get("note") or "").split())[:1000]
    if note:
        campus_db.add_note(viewer.institution_id, case["user_email"], note, viewer.email, follow_up_id)
    return {"status": "saved"}


# ------------------------------------------------------------------ job descriptions
def _job_or_404(viewer: campus.Viewer, jd_id: int) -> dict[str, Any]:
    jd = campus_db.job(viewer.institution_id, jd_id)
    if not jd:
        raise HTTPException(status_code=404, detail="Job description not found.")
    return jd


def _job_out(viewer: campus.Viewer, jd: dict[str, Any], *, with_counts: bool = True) -> dict[str, Any]:
    programmes, batches = campus._lookups(viewer.institution_id)
    out = {"id": int(jd["id"]), "company": jd.get("company") or "", "title": jd.get("title") or "", "file_name": jd.get("file_name") or "",
           "min_cgpa": jd.get("min_cgpa"), "max_backlogs": jd.get("max_backlogs"), "closes_on": jd.get("closes_on") or "",
           "status": jd.get("status") or "open", "open": campus.job_open(jd), "skills": jd.get("skills") or [],
           "programme_ids": jd.get("programme_ids") or [], "batch_ids": jd.get("batch_ids") or [],
           "programmes": [campus_db.programme_label(programmes.get(int(item))) for item in jd.get("programme_ids") or []],
           "batches": [campus_db.batch_label(batches.get(int(item))) for item in jd.get("batch_ids") or []],
           "created_at": campus.iso(jd.get("ts"))}
    if with_counts:
        found = campus.job_matches(viewer, jd, None)
        out.update(eligible=len(found["eligible"]), ineligible=len(found["ineligible"]),
                   shortlisted=sum(1 for item in found["eligible"] if item["shortlisted"]))
    return out


@router.get("/api/institution/jobs")
def institution_jobs(request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    campus.ensure_scores(viewer.institution_id)
    return {"items": [_job_out(viewer, jd) for jd in campus_db.jobs(viewer.institution_id)]}


@router.post("/api/institution/jobs")
async def institution_add_job(request: Request, background_tasks: BackgroundTasks, file: Annotated[UploadFile | None, File()] = None,
                              text: Annotated[str, Form()] = "", company: Annotated[str, Form()] = "", title: Annotated[str, Form()] = "",
                              min_cgpa: Annotated[str, Form()] = "", max_backlogs: Annotated[str, Form()] = "",
                              programme_ids: Annotated[str, Form()] = "", batch_ids: Annotated[str, Form()] = "",
                              closes_on: Annotated[str, Form()] = "", share: Annotated[str, Form()] = "true",
                              job_agent_session: Annotated[str | None, Cookie(alias=SESSION)] = None) -> dict:
    """Upload a job description with its eligibility rules. Students in its programmes and batches get it in their own list."""
    from . import institution_db
    from .job_prep import guess_company, guess_title, required_skills

    web = _web()
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_edit")
    web.enforce_limit("institution_jd", viewer.email)
    description, file_name = await web._read_job_description_input(file, text)
    if len(campus_db.jobs(viewer.institution_id)) >= institution_db.MAX_SHARED_JDS:
        raise HTTPException(status_code=409, detail=f"You can keep up to {institution_db.MAX_SHARED_JDS} job descriptions. Delete an old one first.")
    try:
        rules = campus.parse_job_rules(viewer.institution_id, {"min_cgpa": min_cgpa, "max_backlogs": max_backlogs,
                                                                 "programme_ids": programme_ids, "batch_ids": batch_ids, "closes_on": closes_on})
    except ValueError as exc:
        raise _bad(exc) from exc
    if viewer.role == "director":
        rules["programme_ids"] = [viewer.programme_id]
    jd_id = campus_db.save_job(viewer.institution_id, company=" ".join(company.split())[:80] or guess_company(description),
                               title=" ".join(title.split())[:80] or guess_title(description), description=description,
                               file_name=file_name, skills=required_skills(description), by=viewer.email, **rules)
    if share.lower() in {"true", "1", "on", "yes"}:
        jd = campus_db.job(viewer.institution_id, jd_id) or {}
        programmes, batches = campus._lookups(viewer.institution_id)
        targets = [row["user_email"] for row in campus.consenting(viewer.institution_id)
                   if not campus.eligibility({**jd, "min_cgpa": None, "max_backlogs": None}, row, programmes, batches)]
        background_tasks.add_task(web._share_jd_with_students, viewer.institution_id, jd_id, targets)
    campus_db.log(viewer.institution_id, viewer.email, "job_added", detail=title or file_name)
    return {"id": jd_id}


@router.get("/api/institution/jobs/{jd_id}")
def institution_job(jd_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    jd = _job_or_404(viewer, jd_id)
    return {**_job_out(viewer, jd, with_counts=False), "description": jd.get("description") or ""}


@router.patch("/api/institution/jobs/{jd_id}")
def institution_update_job(jd_id: int, request: Request, payload: Annotated[dict, Body()],
                           job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_edit")
    jd = _job_or_404(viewer, jd_id)
    changes: dict[str, Any] = {}
    if "status" in payload:
        if payload["status"] not in {"open", "closed"}:
            raise HTTPException(status_code=400, detail="Status must be open or closed.")
        changes["status"] = payload["status"]
    if any(key in payload for key in ("min_cgpa", "max_backlogs", "programme_ids", "batch_ids", "closes_on")):
        merged = {"min_cgpa": jd.get("min_cgpa"), "max_backlogs": jd.get("max_backlogs"), "programme_ids": jd.get("programme_ids"),
                  "batch_ids": jd.get("batch_ids"), "closes_on": jd.get("closes_on"), **payload}
        try:
            changes.update(campus.parse_job_rules(viewer.institution_id, merged))
        except ValueError as exc:
            raise _bad(exc) from exc
        if viewer.role == "director":
            changes["programme_ids"] = [viewer.programme_id]
    if changes:
        campus_db.update_job(viewer.institution_id, jd_id, **changes)
    return {"status": "saved"}


@router.delete("/api/institution/jobs/{jd_id}")
def institution_delete_job(jd_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    from . import institution_db

    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_edit")
    _job_or_404(viewer, jd_id)
    institution_db.delete_shared_jd(viewer.institution_id, jd_id)
    return {"status": "deleted"}


@router.get("/api/institution/jobs/{jd_id}/matches")
def institution_job_matches(jd_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    web = _web()
    viewer = _viewer(job_agent_session, request)
    jd = _job_or_404(viewer, jd_id)
    campus.ensure_scores(viewer.institution_id)
    return campus.job_matches(viewer, jd, web._candidate_evidence)


@router.patch("/api/institution/jobs/{jd_id}/matches")
def institution_shortlist(jd_id: int, request: Request, payload: Annotated[dict, Body()],
                          job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    """A person makes the final shortlist; only eligible students can be added."""
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_edit")
    jd = _job_or_404(viewer, jd_id)
    row = _member(viewer, int(payload.get("member_id") or 0))
    on = bool(payload.get("shortlisted"))
    saved = campus_db.matches(jd_id).get(row["user_email"])
    programmes, batches = campus._lookups(viewer.institution_id)
    if on and campus.eligibility(jd, row, programmes, batches):
        raise HTTPException(status_code=409, detail="This student is not eligible for this job.")
    if not saved:
        campus_db.save_match(jd_id, viewer.institution_id, row["user_email"], eligible=True, reason="", match_percent=None)
    campus_db.set_shortlist(jd_id, row["user_email"], viewer.email, on)
    campus_db.log(viewer.institution_id, viewer.email, "shortlisted" if on else "shortlist_removed", row["user_email"], jd.get("title") or "")
    return {"shortlisted": on}


@router.get("/api/institution/jobs/{jd_id}/shortlist.xlsx")
def institution_shortlist_export(jd_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> Response:
    from .xlsx_writer import workbook

    web = _web()
    viewer = _viewer(job_agent_session, request)
    jd = _job_or_404(viewer, jd_id)
    _limit("campus_export", viewer.email)
    found = campus.job_matches(viewer, jd, web._candidate_evidence)
    head = ["Name", "Email", "Programme", "Batch", "Skill match %", "Readiness level", "Score", "Shortlisted"]
    eligible = [[item["name"], item["email"], item["programme"], item["batch"], item["match_percent"] if item["match_percent"] is not None else "",
                 readiness.LEVEL_NAMES[item["level"]], item["score"] if item["score"] is not None else "", "Yes" if item["shortlisted"] else "No"]
                for item in found["eligible"]]
    ineligible = [[item["name"], item["email"], item["programme"], item["batch"], item["reason"]] for item in found["ineligible"]]
    campus_db.log(viewer.institution_id, viewer.email, "shortlist_exported", detail=jd.get("title") or "")
    content = workbook([("Eligible", [head, *eligible]), ("Not eligible", [["Name", "Email", "Programme", "Batch", "Reason"], *ineligible])])
    return Response(content, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="shortlist-{jd_id}.xlsx"', "Cache-Control": "no-store"})


# ------------------------------------------------------------------ reports
@router.get("/api/institution/reports/summary")
def institution_report(request: Request, format: str = "json", job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> Response:
    from .campus_reports import excel, pdf

    viewer = _viewer(job_agent_session, request)
    data = campus.summary(viewer)
    if format == "json":
        return JSONResponse(data)
    if format not in {"pdf", "xlsx"}:
        raise HTTPException(status_code=404, detail="Download as PDF or Excel.")
    _limit("campus_export", viewer.email)
    campus_db.log(viewer.institution_id, viewer.email, "report_downloaded", detail=format)
    stamp = time.strftime("%Y-%m-%d")
    if format == "pdf":
        return Response(pdf(data, viewer.institution_name), media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="placement-summary-{stamp}.pdf"', "Cache-Control": "no-store"})
    return Response(excel(data, viewer.institution_name), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="placement-summary-{stamp}.xlsx"', "Cache-Control": "no-store"})


@router.post("/api/institution/reports/close-season")
def institution_close_season(request: Request, payload: Annotated[dict, Body()],
                             job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    try:
        year = int(payload.get("year") or 0)
        saved = campus.close_season(viewer, year, viewer.email)
    except (TypeError, ValueError) as exc:
        raise _bad(exc) from exc
    campus_db.log(viewer.institution_id, viewer.email, "season_closed", detail=str(year))
    return {"saved": saved}


@router.post("/api/institution/reports/years")
async def institution_upload_years(request: Request, file: Annotated[UploadFile | None, File()] = None, text: Annotated[str, Form()] = "",
                                   job_agent_session: Annotated[str | None, Cookie(alias=SESSION)] = None) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    _limit("campus_import", viewer.email)
    if file is not None and file.filename:
        text = (await file.read(512 * 1024)).decode("utf-8-sig", errors="replace")
    rows, errors = campus.parse_yearly_upload(viewer.institution_id, text)
    if errors:
        return JSONResponse({"detail": "Nothing was saved. Fix these rows and upload again.", "errors": errors[:100]}, status_code=422)
    for row in rows:
        campus_db.save_yearly_total(viewer.institution_id, row["programme_id"], row["year"], row, source="upload", by=viewer.email)
    campus_db.log(viewer.institution_id, viewer.email, "earlier_years_uploaded", detail=f"{len(rows)} rows")
    return {"saved": len(rows)}


# ------------------------------------------------------------------ settings
@router.get("/api/institution/settings")
def institution_settings(request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    record = campus_db.institution(viewer.institution_id) or {}
    counts: dict[int, int] = {}
    for row in campus_db.members(viewer.institution_id):
        counts[int(row.get("programme_id") or 0)] = counts.get(int(row.get("programme_id") or 0), 0) + 1
    return {
        "college": {"name": record.get("name", ""), "city": record.get("city", ""), "salary_basis": record.get("salary_basis") or "total"},
        "programmes": [{"id": int(row["id"]), "name": row["name"], "specialisation": row["specialisation"], "active": bool(row["active"]),
                        "students": counts.get(int(row["id"]), 0)} for row in campus_db.programmes(viewer.institution_id, include_inactive=True)],
        "batches": [{"id": int(row["id"]), "start_year": row["start_year"], "end_year": row["end_year"], "programme_id": int(row["programme_id"] or 0),
                     "active": bool(row["active"])} for row in campus_db.batches(viewer.institution_id, include_inactive=True)],
        "staff": [{"id": int(row["id"]), "email": row["user_email"], "name": row.get("display_name") or "", "role": row["staff_role"] or "head",
                   "role_name": campus_db.STAFF_ROLE_NAMES.get(row["staff_role"] or "head", ""), "programme_id": int(row["programme_id"] or 0),
                   "active": row["status"] == "active", "last_login_at": str(row.get("last_login_at") or "")}
                  for row in campus_db.staff(viewer.institution_id)] if viewer.can_settings else [],
        "score": campus_db.score_settings(viewer.institution_id),
        "defaults": readiness.default_settings(),
        "roles": [{"key": key, "name": name} for key, name in campus_db.STAFF_ROLE_NAMES.items()],
        "can_edit": viewer.can_settings,
    }


@router.put("/api/institution/settings")
def institution_save_settings(request: Request, payload: Annotated[dict, Body()],
                              job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    """Score weights, cut-offs and the salary used for the NIRF figure (placement cell head only)."""
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    _limit("campus_edit", viewer.email)
    out: dict[str, Any] = {}
    if "weights" in payload or "cutoffs" in payload:
        current = campus_db.score_settings(viewer.institution_id)
        try:
            weights, cutoffs = readiness.validate_settings({**current["weights"], **(payload.get("weights") or {})},
                                                           {**current["cutoffs"], **(payload.get("cutoffs") or {})})
        except ValueError as exc:
            raise _bad(exc) from exc
        if weights != current["weights"] or cutoffs != current["cutoffs"]:
            out["version"] = campus_db.save_score_settings(viewer.institution_id, weights, cutoffs, viewer.email)
            campus.compute_institution(viewer.institution_id)
            campus_db.log(viewer.institution_id, viewer.email, "score_settings_changed", detail=json.dumps({"weights": weights, "cutoffs": cutoffs}))
    if "salary_basis" in payload:
        if payload["salary_basis"] not in {"total", "fixed"}:
            raise HTTPException(status_code=400, detail="Choose fixed pay or fixed plus variable.")
        campus_db.set_institution(viewer.institution_id, salary_basis=payload["salary_basis"])
    if "city" in payload:
        campus_db.set_institution(viewer.institution_id, city=campus_db.clean(payload["city"], 60))
    return {"status": "saved", **out}


@router.post("/api/institution/settings/programmes")
def institution_add_programme(request: Request, payload: Annotated[dict, Body()],
                              job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    try:
        return {"id": campus_db.add_programme(viewer.institution_id, str(payload.get("name") or ""), str(payload.get("specialisation") or ""))}
    except ValueError as exc:
        raise _bad(exc) from exc


@router.patch("/api/institution/settings/programmes/{programme_id}")
def institution_toggle_programme(programme_id: int, request: Request, payload: Annotated[dict, Body()],
                                 job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    if not campus_db.set_programme_active(viewer.institution_id, programme_id, bool(payload.get("active"))):
        raise HTTPException(status_code=404, detail="Programme not found.")
    return {"status": "saved"}


@router.post("/api/institution/settings/batches")
def institution_add_batch(request: Request, payload: Annotated[dict, Body()],
                          job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    try:
        programme_id = int(payload.get("programme_id") or 0)
        if programme_id and programme_id not in {int(row["id"]) for row in campus_db.programmes(viewer.institution_id)}:
            raise ValueError("Choose a programme from the list, or all programmes.")
        return {"id": campus_db.add_batch(viewer.institution_id, int(payload.get("start_year") or 0), int(payload.get("end_year") or 0), programme_id)}
    except (TypeError, ValueError) as exc:
        raise _bad(exc if str(exc) else ValueError("Enter the start and end year.")) from exc


@router.patch("/api/institution/settings/batches/{batch_id}")
def institution_toggle_batch(batch_id: int, request: Request, payload: Annotated[dict, Body()],
                             job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    if not campus_db.set_batch_active(viewer.institution_id, batch_id, bool(payload.get("active"))):
        raise HTTPException(status_code=404, detail="Batch not found.")
    return {"status": "saved"}


@router.post("/api/institution/settings/staff")
def institution_set_staff(request: Request, payload: Annotated[dict, Body()],
                          job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    """Add a staff member or change their role. Staff sign in with their official college email."""
    web = _web()
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    email = web._validated_email(str(payload.get("email") or ""))
    role = str(payload.get("role") or "")
    if role not in campus_db.STAFF_ROLES:
        raise HTTPException(status_code=400, detail="Choose placement cell head, placement staff, Dean or programme director.")
    programme_id = int(payload.get("programme_id") or 0) if role == "director" else 0
    if role == "director" and programme_id not in {int(row["id"]) for row in campus_db.programmes(viewer.institution_id)}:
        raise HTTPException(status_code=400, detail="Choose the director's programme.")
    current = campus_db.staff_member(viewer.institution_id, email)
    if current and (current["staff_role"] or "head") == "head" and role != "head" and campus_db.active_heads(viewer.institution_id) <= 1:
        raise HTTPException(status_code=409, detail="Keep at least one placement cell head.")
    try:
        campus_db.set_staff(viewer.institution_id, email, role, programme_id, viewer.email)
    except ValueError as exc:
        raise _bad(exc) from exc
    access.forget(email)
    campus_db.log(viewer.institution_id, viewer.email, "staff_set", detail=f"{email}: {role}")
    return {"status": "saved"}


@router.delete("/api/institution/settings/staff/{member_id}")
def institution_switch_off_staff(member_id: int, request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    """Switch off a staff member who left the role: their access ends straight away."""
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    rows = {int(row["id"]): row for row in campus_db.staff(viewer.institution_id)}
    row = rows.get(member_id)
    if not row:
        raise HTTPException(status_code=404, detail="Staff member not found.")
    if (row["staff_role"] or "head") == "head" and row["status"] == "active" and campus_db.active_heads(viewer.institution_id) <= 1:
        raise HTTPException(status_code=409, detail="Keep at least one placement cell head.")
    campus_db.switch_off_staff(viewer.institution_id, member_id)
    access.forget(row["user_email"])
    campus_db.log(viewer.institution_id, viewer.email, "staff_switched_off", detail=row["user_email"])
    return {"status": "switched_off"}


@router.get("/api/institution/access-log")
def institution_access_log(request: Request, job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    viewer = _viewer(job_agent_session, request)
    _allow(viewer, "can_settings")
    return {"items": [{**item, "at": campus.iso(item["at"])} for item in campus_db.access_log(viewer.institution_id)]}


# ------------------------------------------------------------------ the student's side
def _student_membership(email: str) -> dict[str, Any] | None:
    return campus_db.student_membership(email)


@router.get("/sharing", response_class=HTMLResponse)
def sharing_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    from .campus_pages import sharing_page as render

    web = _web()
    email = web.current_user_email(job_agent_session)
    if not email:
        return RedirectResponse("/login", status_code=303)
    return web._localized(render(email), jha_lang)


@router.get("/readiness", response_class=HTMLResponse)
def readiness_page(job_agent_session: str | None = Cookie(default=None, alias=SESSION), jha_lang: str | None = Cookie(default=None)) -> HTMLResponse:
    from .campus_pages import readiness_page as render

    web = _web()
    email = web.current_user_email(job_agent_session)
    if not email:
        return RedirectResponse("/login", status_code=303)
    return web._localized(render(email), jha_lang)


@router.get("/api/student/sharing")
def student_sharing(job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    email = _web().require_user(job_agent_session)
    row = _student_membership(email)
    if not row:
        return {"membership": None}
    institution_id = int(row["institution_id"])
    programmes = campus_db.programmes(institution_id)
    batches = campus_db.batches(institution_id)
    return {
        "membership": {"institution_id": institution_id, "institution": row["institution_name"], "status": row["status"],
                       "consent_version": int(row.get("consent_version") or 0), "current_version": campus_db.CONSENT_VERSION,
                       "needs_new_consent": row["status"] == "active" and int(row.get("consent_version") or 0) < campus_db.CONSENT_VERSION,
                       "academics": {key: row.get(key) for key in campus_db.ACADEMIC_FIELDS},
                       "academics_filled": bool(row.get("academics_updated_at")), "verified": bool(row.get("verified_at"))},
        "wording": campus_db.CONSENT_WORDING,
        "history": [{**item, "at": campus.iso(item["at"])} for item in campus_db.consent_history(institution_id, email)],
        "programmes": [{"id": int(item["id"]), "label": campus_db.programme_label(item)} for item in programmes],
        "batches": [{"id": int(item["id"]), "label": campus_db.batch_label(item), "programme_id": int(item["programme_id"] or 0)} for item in batches],
        "plans": [{"key": key, "name": name} for key, name in campus_db.CAREER_PLAN_NAMES.items()],
        "outcomes": [{"key": key, "name": name} for key, name in campus_db.OUTCOME_NAMES.items()],
        "offers": [campus._offer_out(item) for item in campus_db.offers(institution_id, email)] if row["status"] == "active" else [],
        "outcome": (campus_db.final_outcomes(institution_id).get(normalize_email(email)) or None) if row["status"] == "active" else None,
    }


@router.post("/api/student/sharing")
def student_give_consent(background_tasks: BackgroundTasks, payload: Annotated[dict, Body()],
                         job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    from . import ops_db

    web = _web()
    email = web.require_user(job_agent_session)
    if not payload.get("agree"):
        raise HTTPException(status_code=400, detail="Tick the box to agree, or choose Not now.")
    row = _student_membership(email)
    if not row:
        raise HTTPException(status_code=404, detail="No college has invited you.")
    try:
        campus_db.give_consent(email, int(row["institution_id"]))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    ops_db.audit(email, "institution_sharing_started", detail={"institution": int(row["institution_id"]), "wording": campus_db.CONSENT_VERSION})
    if row["status"] != "active":
        background_tasks.add_task(web._share_existing_jds, int(row["institution_id"]), normalize_email(email), row.get("batch") or "")
    return {"status": "active", "next": "academics" if not row.get("academics_updated_at") else "done"}


@router.post("/api/student/sharing/decline")
def student_decline(job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    from . import ops_db

    email = _web().require_user(job_agent_session)
    row = _student_membership(email)
    if not row or row["status"] != "invited":
        return {"status": row["status"] if row else "none"}
    campus_db.decline(email, int(row["institution_id"]))
    ops_db.audit(email, "institution_invitation_declined", detail={"institution": int(row["institution_id"])})
    return {"status": "declined"}


@router.delete("/api/student/sharing")
def student_withdraw(job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    """Withdraw: staff lose access to the record at once."""
    from . import ops_db

    email = _web().require_user(job_agent_session)
    row = _student_membership(email)
    if not row or row["status"] != "active" or not campus_db.withdraw(email, int(row["institution_id"])):
        raise HTTPException(status_code=404, detail="You are not sharing with a college.")
    ops_db.audit(email, "institution_sharing_stopped", detail={"institution": int(row["institution_id"])})
    return {"status": "withdrawn"}


@router.put("/api/student/academics")
def student_save_academics(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    """The student's academic details. The college confirms them before shortlists use them."""
    email = _web().require_user(job_agent_session)
    row = _student_membership(email)
    if not row or row["status"] != "active":
        raise HTTPException(status_code=409, detail="Agree to share with your college first.")
    institution_id = int(row["institution_id"])
    try:
        values = campus.clean_academics(institution_id, payload, member_id=int(row["id"]))
    except ValueError as exc:
        raise _bad(exc) from exc
    changed = any(values[key] != row.get(key) for key in campus_db.ACADEMIC_FIELDS)
    if changed or not row.get("academics_updated_at"):
        campus_db.save_academics(institution_id, int(row["id"]), {**values, **campus.legacy_text(institution_id, values)}, by=email, verified=False)
    return {"status": "saved", "needs_confirmation": True}


@router.get("/api/student/readiness")
def student_readiness(job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    email = _web().require_user(job_agent_session)
    row = _student_membership(email)
    settings = campus_db.score_settings(int(row["institution_id"])) if row and row["status"] == "active" else readiness.default_settings()
    value = readiness.for_student(email, settings)
    return {**value, "last_active": campus.iso(value.get("last_active")), "missing_text": readiness.missing_text(value["missing"]),
            "weights": settings["weights"], "cutoffs": settings["cutoffs"], "part_names": readiness.PART_NAMES,
            "college": row["institution_name"] if row and row["status"] == "active" else "",
            "rules": {"test_questions": readiness.QUALIFYING_TEST_QUESTIONS, "interview_questions": readiness.QUALIFYING_INTERVIEW_QUESTIONS}}


@router.post("/api/student/offers")
async def student_add_offer(company: Annotated[str, Form()] = "", role: Annotated[str, Form()] = "", offered_on: Annotated[str, Form()] = "",
                            fixed_pay: Annotated[str, Form()] = "", variable_pay: Annotated[str, Form()] = "",
                            accepted: Annotated[str, Form()] = "", joining_on: Annotated[str, Form()] = "",
                            proof: Annotated[UploadFile | None, File()] = None,
                            job_agent_session: Annotated[str | None, Cookie(alias=SESSION)] = None) -> dict:
    """The student records an offer; it counts in reports once the placement cell confirms it."""
    web = _web()
    email = web.require_user(job_agent_session)
    row = _student_membership(email)
    if not row or row["status"] != "active":
        raise HTTPException(status_code=409, detail="Agree to share with your college first.")
    web.enforce_limit("feedback", email)
    try:
        values = campus.clean_offer({"company": company, "role": role, "offered_on": offered_on, "fixed_pay": fixed_pay,
                                     "variable_pay": variable_pay, "accepted": accepted, "joining_on": joining_on})
    except ValueError as exc:
        raise _bad(exc) from exc
    values["proof_uri"], values["proof_name"] = await _save_proof(proof, int(row["institution_id"]), email)
    return {"id": campus_db.add_offer(int(row["institution_id"]), email, values, entered_by="student", by=email, confirmed=False)}


@router.put("/api/student/outcome")
def student_set_outcome(payload: Annotated[dict, Body()], job_agent_session: str | None = Cookie(default=None, alias=SESSION)) -> dict:
    email = _web().require_user(job_agent_session)
    row = _student_membership(email)
    if not row or row["status"] != "active":
        raise HTTPException(status_code=409, detail="Agree to share with your college first.")
    outcome, offer_id = str(payload.get("outcome") or ""), int(payload.get("offer_id") or 0)
    if outcome not in campus_db.OUTCOMES:
        raise HTTPException(status_code=400, detail="Choose placed, higher studies, own venture, still looking or opted out.")
    current = campus_db.final_outcomes(int(row["institution_id"])).get(normalize_email(email))
    if current and current.get("confirmed_at"):
        raise HTTPException(status_code=409, detail="Your placement cell has confirmed your outcome. Ask them to change it.")
    if outcome == "placed":
        chosen = campus_db.offer(int(row["institution_id"]), offer_id) if offer_id else None
        if not chosen or chosen["user_email"] != normalize_email(email) or not chosen["accepted"] or not chosen["joining_on"]:
            raise HTTPException(status_code=400, detail="Choose the offer you accepted, with its joining date.")
    campus_db.set_final_outcome(int(row["institution_id"]), email, batch_id=int(row.get("batch_id") or 0), outcome=outcome,
                                offer_id=offer_id if outcome == "placed" else 0, by=email, confirmed=False)
    return {"status": "saved", "needs_confirmation": True}
