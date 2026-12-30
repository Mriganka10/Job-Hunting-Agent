"""Pages of the institutional dashboard (its own layout) and the student's sharing and readiness pages.

The HTML here is static; /static/ui/campus.js fills it from the /api/institution endpoints,
which check the viewer's role and each student's consent on every request.
"""

from __future__ import annotations

from html import escape

from .campus import Viewer
from .pages import ASSET_VERSION, BRAND_MARK, app_shell, head, icon, language_picker

NAV = (
    ("overview", "/institution/overview", "Overview", ""),
    ("students", "/institution/students", "Students", "students"),
    ("follow_up", "/institution/follow-up", "Follow-up", "follow_up"),
    ("jobs", "/institution/jobs", "Job descriptions", "jobs"),
    ("reports", "/institution/reports", "Reports", ""),
    ("settings", "/institution/settings", "Settings", ""),
)
TITLES = {"overview": "Overview", "students": "Students", "student": "Student record", "follow_up": "Follow-up",
          "jobs": "Job descriptions", "job": "Job description", "reports": "Reports", "settings": "Settings"}
ACTIVE = {"student": "students", "job": "jobs"}


def _filters(*, level: bool = False, extra: str = "") -> str:
    level_select = ('<label class="cx-field"><span>Level</span><select data-filter="level"><option value="">All levels</option></select></label>'
                    if level else "")
    return (f'<div class="cx-filters">'
            '<label class="cx-field"><span>Programme</span><select data-filter="programme"><option value="">All programmes</option></select></label>'
            '<label class="cx-field"><span>Batch</span><select data-filter="batch"><option value="">All batches</option></select></label>'
            f'{level_select}{extra}</div>')


SCREENS = {
    "overview": """
<div class="cx-meta"><span id="ov-context"></span><span id="ov-updated"></span></div>
<h1 class="cx-headline" id="ov-headline">Loading…</h1>
<div class="cx-bar" id="ov-bar" role="list" aria-label="Students at each readiness level"></div>
<ul class="cx-legend" id="ov-legend"></ul>
<hr class="cx-rule">
<div class="cx-funnel" id="ov-funnel"></div>
<p class="cx-quiet" id="ov-not-agreed"></p>
""" + _filters() + """
<div class="cx-two">
  <section aria-labelledby="ov-help-title"><div class="cx-section-head"><h2 id="ov-help-title">Who needs help this week</h2><a id="ov-help-all" href="/institution/follow-up"></a></div>
    <div class="cx-list" id="ov-help"></div></section>
  <section aria-labelledby="ov-jobs-title"><div class="cx-section-head"><h2 id="ov-jobs-title">Open job descriptions</h2><a id="ov-jobs-all" href="/institution/jobs"></a></div>
    <div class="cx-list" id="ov-jobs"></div></section>
</div>
""",
    "students": """
<div class="cx-tabs" role="tablist" aria-label="Students">
  <button type="button" role="tab" id="tab-sharing" aria-selected="true" aria-controls="students-panel">Sharing</button>
  <button type="button" role="tab" id="tab-invites" aria-selected="false" aria-controls="invites-panel" tabindex="-1">Invitations</button>
</div>
<section id="students-panel" role="tabpanel" aria-labelledby="tab-sharing">
""" + _filters(level=True, extra="""
  <label class="cx-field cx-grow"><span>Search</span><input type="search" data-filter="q" maxlength="80" autocomplete="off"></label>
  <label class="cx-field"><span>Show</span><select data-filter="flag"><option value="">Everyone</option><option value="active">Active in the last 7 days</option>
    <option value="follow_up">On follow-up</option><option value="unverified">Details not confirmed</option><option value="verified">Details confirmed</option></select></label>
  <label class="cx-field"><span>Sort</span><select data-filter="sort"><option value="name">Name</option><option value="score">Highest score</option>
    <option value="score_low">Lowest score</option><option value="activity">Longest inactive</option></select></label>""") + """
  <div class="cx-toolbar"><p class="cx-quiet" id="students-count"></p><a class="btn" id="students-export" href="/api/institution/students/export.xlsx">Download Excel</a></div>
  <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Name</th><th>Roll number</th><th>Programme</th><th>Batch</th><th>Level</th>
    <th class="num">Score</th><th>Last activity</th><th>Details</th></tr></thead><tbody id="students-rows"></tbody></table></div>
  <div class="cx-pager" id="students-pager"></div>
</section>
<section id="invites-panel" role="tabpanel" aria-labelledby="tab-invites" hidden>
  <div class="cx-toolbar"><label class="cx-field"><span>Show</span><select id="invite-filter"><option value="">Everyone invited</option>
    <option value="registered">Registered</option><option value="invited">Waiting for an answer</option><option value="declined">Declined</option>
    <option value="left">Stopped sharing</option><option value="active">Sharing</option></select></label><p class="cx-quiet" id="invites-count"></p></div>
  <div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Email</th><th>Roll number</th><th>Programme</th><th>Batch</th><th>Registered</th><th>Status</th></tr></thead>
    <tbody id="invites-rows"></tbody></table></div>
  <section class="cx-panel" id="import-panel" hidden aria-labelledby="import-title">
    <h2 id="import-title">Upload the student list</h2>
    <p>A CSV file with these columns: email, roll_no, programme, specialisation, batch, cgpa, cgpa_scale, marks_10, marks_12, marks_graduation, backlogs.
      Only email is required. Programmes and batches must match your lists in Settings; write a batch like 2025-2027.
      Details uploaded by the college count as confirmed.</p>
    <form id="import-form" class="cx-form-row" novalidate>
      <label class="cx-field cx-grow"><span>CSV file</span><input type="file" name="file" accept=".csv,text/csv" required></label>
      <label class="cx-check"><input type="checkbox" name="send_email" checked> Email the invitation</label>
      <button class="btn btn-primary" type="submit">Upload list</button>
    </form>
    <div id="import-result" aria-live="polite"></div>
  </section>
</section>
""",
    "student": """
<p><a class="cx-back" href="/institution/students">All students</a></p>
<div id="record" aria-live="polite"><p class="cx-quiet">Loading…</p></div>
""",
    "follow_up": """
<div class="cx-intro"><p id="fu-intro"></p></div>
<div class="cx-filters">
  <label class="cx-field"><span>Status</span><select data-filter="status"><option value="open">Open and in progress</option><option value="in_progress">In progress</option><option value="closed">Closed</option></select></label>
  <label class="cx-field"><span>Handled by</span><select data-filter="assigned"><option value="">Anyone</option><option value="me">Me</option><option value="none">Nobody yet</option></select></label>
  <label class="cx-field"><span>Programme</span><select data-filter="programme"><option value="">All programmes</option></select></label>
  <label class="cx-field"><span>Batch</span><select data-filter="batch"><option value="">All batches</option></select></label>
</div>
<p class="cx-quiet" id="fu-count"></p>
<div class="cx-table-wrap"><table class="cx-table cx-follow"><thead><tr><th>Student</th><th>Why</th><th>Level</th><th>Handled by</th><th>Due</th><th>Status</th><th><span class="sr-only">Note</span></th></tr></thead>
  <tbody id="fu-rows"></tbody></table></div>
<section class="cx-panel" id="fu-add" hidden aria-labelledby="fu-add-title">
  <h2 id="fu-add-title">Add a student</h2>
  <form id="fu-add-form" class="cx-form-row" novalidate>
    <label class="cx-field cx-grow"><span>Student</span><select name="member_id" required><option value=""></option></select></label>
    <label class="cx-field cx-grow"><span>Reason</span><input name="reason" maxlength="200" required autocomplete="off"></label>
    <label class="cx-field"><span>Handled by</span><select name="assigned_to"><option value=""></option></select></label>
    <label class="cx-field"><span>Due</span><input type="date" name="due_on"></label>
    <button class="btn btn-primary" type="submit">Add</button>
  </form>
</section>
""",
    "jobs": """
<div class="cx-table-wrap"><table class="cx-table"><thead><tr><th>Role</th><th>Rules</th><th>Closes</th><th class="num">Eligible</th><th class="num">Shortlisted</th><th>Status</th></tr></thead>
  <tbody id="jobs-rows"></tbody></table></div>
<section class="cx-panel" id="job-add" hidden aria-labelledby="job-add-title">
  <h2 id="job-add-title">Add a job description</h2>
  <form id="job-form" class="cx-form" novalidate>
    <div class="cx-form-row">
      <label class="cx-field cx-grow"><span>Role</span><input name="title" maxlength="80" autocomplete="off"></label>
      <label class="cx-field cx-grow"><span>Company</span><input name="company" maxlength="80" autocomplete="off"></label>
      <label class="cx-field"><span>Closes on</span><input type="date" name="closes_on"></label>
    </div>
    <label class="cx-field"><span>Job description</span><textarea name="text" rows="6" maxlength="20000"></textarea></label>
    <label class="cx-field"><span>Or upload it (PDF, DOCX or TXT)</span><input type="file" name="file" accept=".pdf,.docx,.txt"></label>
    <div class="cx-form-row">
      <label class="cx-field"><span>Minimum CGPA (out of 10)</span><input name="min_cgpa" inputmode="decimal" autocomplete="off"></label>
      <label class="cx-field"><span>Active backlogs allowed</span><input name="max_backlogs" inputmode="numeric" autocomplete="off"></label>
    </div>
    <fieldset class="cx-choices"><legend>Programmes (none ticked: all)</legend><div id="job-programmes"></div></fieldset>
    <fieldset class="cx-choices"><legend>Batches (none ticked: all)</legend><div id="job-batches"></div></fieldset>
    <label class="cx-check"><input type="checkbox" name="share" checked> Add it to these students' own job description list</label>
    <div><button class="btn btn-primary" type="submit">Save job description</button></div>
  </form>
</section>
""",
    "job": """
<p><a class="cx-back" href="/institution/jobs">All job descriptions</a></p>
<div id="job" aria-live="polite"><p class="cx-quiet">Loading…</p></div>
""",
    "reports": """
<div class="cx-toolbar"><p class="cx-quiet" id="rp-updated"></p>
  <div class="cx-actions"><a class="btn" href="/api/institution/reports/summary?format=pdf" data-keep-view>Download PDF</a>
  <a class="btn" href="/api/institution/reports/summary?format=xlsx" data-keep-view>Download Excel</a></div></div>
<section aria-labelledby="rp-title"><h2 id="rp-title">By programme and batch</h2>
  <div class="cx-table-wrap"><table class="cx-table cx-report" id="rp-table"></table></div></section>
<section aria-labelledby="rp-years-title" class="cx-gap"><h2 id="rp-years-title">Yearly totals</h2>
  <p class="cx-quiet">Saved without names when a season is closed, so three-year figures stay complete after old accounts are deleted.</p>
  <div class="cx-table-wrap"><table class="cx-table" id="rp-years"></table></div>
  <div class="cx-two cx-gap" id="rp-admin" hidden>
    <form class="cx-panel" id="rp-close" novalidate><h3>Close a season</h3>
      <p>Saves this year's figures for every programme from the confirmed outcomes.</p>
      <div class="cx-form-row"><label class="cx-field"><span>Batch ending in</span><select name="year" required></select></label>
      <button class="btn btn-primary" type="submit">Close season</button></div></form>
    <form class="cx-panel" id="rp-upload" novalidate><h3>Add earlier years</h3>
      <p>A CSV with year, programme, specialisation, graduating, placed, higher_studies, median_fixed, median_total. Leave programme empty for the college total.</p>
      <div class="cx-form-row"><label class="cx-field cx-grow"><span>CSV file</span><input type="file" name="file" accept=".csv,text/csv" required></label>
      <button class="btn" type="submit">Upload</button></div><div id="rp-upload-result" aria-live="polite"></div></form>
  </div>
</section>
""",
    "settings": """
<div class="cx-settings" id="settings"><p class="cx-quiet">Loading…</p></div>
""",
}


def _nav_link(key: str, href: str, label: str, count: str, active: str) -> str:
    current = ' aria-current="page"' if key == active else ""
    badge = f'<b class="cx-count" data-count="{count}"></b>' if count else ""
    return f'<a class="cx-nav-link" href="{href}"{current}><span>{label}</span>{badge}</a>'


def render(screen: str, viewer: Viewer, **extra: object) -> str:
    body = SCREENS[screen]
    active = ACTIVE.get(screen, screen)
    data = f' data-screen="{screen}"' + "".join(f' data-{key.replace("_", "-")}="{escape(str(value))}"' for key, value in extra.items())
    links = "".join(_nav_link(key, href, label, count, active) for key, href, label, count in NAV)
    return (
        head(TITLES[screen]) + f'<link rel="stylesheet" href="/static/ui/campus.css?v={ASSET_VERSION}"></head>'
        f'<body class="ux cx" data-jha-account="{escape(viewer.email)}"{data}>'
        f'<script src="/static/ui/account_guard.js?v={ASSET_VERSION}"></script>'
        '<a class="skip-link" href="#content">Skip to content</a>'
        '<div class="cx-shell">'
        '<aside class="cx-side" id="sidebar" aria-label="College navigation">'
        '<a class="cx-brand" href="/institution"><b>Job Hunting Agent</b><small>for institutions, by Kairoz</small></a>'
        f'<nav class="cx-nav" aria-label="Dashboard">{links}</nav>'
        '<div class="cx-viewing" id="viewing" hidden>'
        '<label for="view-as">Viewing as</label><select id="view-as"></select>'
        '<select id="view-as-programme" aria-label="Programme" hidden></select>'
        '<p id="view-as-note"></p></div>'
        '<div class="cx-side-foot">'
        '<div class="cx-college" id="college-picker" hidden><label for="college-select">College</label><select id="college-select"></select></div>'
        f'<p class="cx-who">{escape(viewer.email)}</p>'
        '<a class="cx-side-link" href="/">Open Job Hunting Agent</a>'
        '<form method="post" action="/api/auth/logout"><button class="cx-side-link" type="submit">Sign out</button></form></div>'
        '</aside>'
        '<div class="cx-main"><header class="cx-top">'
        f'<button class="btn btn-icon menu-button" id="menu-button" type="button" aria-controls="sidebar" aria-expanded="false" aria-label="Open navigation">{icon("menu")}</button>'
        f'<p class="cx-college-name" id="college-name">{escape(viewer.institution_name)}</p>'
        f'<div class="cx-top-actions">{language_picker()}'
        f'<button class="btn btn-icon btn-quiet" type="button" data-theme-toggle aria-label="Switch to dark theme">{icon("theme")}</button></div></header>'
        f'<main class="cx-content" id="content" tabindex="-1"><h1 class="sr-only">{escape(TITLES[screen])}</h1>{body}</main></div></div>'
        f'<script src="/static/ui/shell.js?v={ASSET_VERSION}"></script>'
        f'<script src="/static/ui/campus.js?v={ASSET_VERSION}"></script>'
        "</body></html>"
    )


# ------------------------------------------------------------------ the student's pages
SHARING_BODY = """
<div class="share-wrap" id="share" aria-live="polite"><p class="muted">Loading…</p></div>
"""

READINESS_BODY = """
<section class="panel ready-panel" aria-labelledby="ready-title">
  <div class="panel-head"><div><h2 id="ready-title">My readiness</h2><p class="muted" id="ready-sub"></p></div></div>
  <div id="ready" aria-live="polite"><p class="muted">Loading…</p></div>
</section>
"""


def sharing_page(user_email: str) -> str:
    from .access import is_admin

    return app_shell("College sharing", user_email, SHARING_BODY, active="sharing", scripts=("/static/ui/campus_student.js",),
                     is_admin=is_admin(user_email), extra_head=f'<link rel="stylesheet" href="/static/ui/campus.css?v={ASSET_VERSION}">')


def readiness_page(user_email: str) -> str:
    from .access import is_admin

    return app_shell("My readiness", user_email, READINESS_BODY, active="readiness", scripts=("/static/ui/campus_student.js",),
                     is_admin=is_admin(user_email), extra_head=f'<link rel="stylesheet" href="/static/ui/campus.css?v={ASSET_VERSION}">')


__all__ = ["BRAND_MARK", "readiness_page", "render", "sharing_page"]
