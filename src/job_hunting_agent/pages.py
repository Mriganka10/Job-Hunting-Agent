"""Shared app shell plus the progress, privacy and admin metrics pages.

Every signed-in page uses ``app_shell``: one sidebar, one top bar, one design
system (``/static/ui/app.css``) and one helper script (``/static/ui/shell.js``).
Pages are static HTML plus a small script that calls the JSON APIs;
user-controlled values are always inserted escaped, never as raw HTML.
"""

from __future__ import annotations

from html import escape

ASSET_VERSION = "20261230n"
# Arabic faces are loaded by unicode-range, so English pages
# download only the Latin files.
FONTS_URL = (
    "https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600;700"
    "&family=Cinzel:wght@600"
    "&family=Noto+Sans+Arabic:wght@400;500;600;700&display=swap"
)

# The Kairoz mark: an hourglass in a circle, drawn in the current text colour.
BRAND_MARK = (
    '<svg viewBox="0 0 40 40" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true" focusable="false">'
    '<circle cx="20" cy="20" r="18.2"/>'
    '<path d="M12.6 10.4h14.8M12.6 29.6h14.8"/>'
    '<path d="M14.3 10.6c0 5.6 4.4 7.4 4.4 9.4s-4.4 3.8-4.4 9.4M25.7 10.6c0 5.6-4.4 7.4-4.4 9.4s4.4 3.8 4.4 9.4"/>'
    '<path d="M16.2 13.6h7.6c-.8 2.4-2.3 3.6-3.8 4.6-1.5-1-3-2.2-3.8-4.6z" fill="currentColor" stroke="none"/>'
    '<path d="M15.8 28.9c.6-2.6 2.3-4.1 4.2-4.6 1.9.5 3.6 2 4.2 4.6z" fill="currentColor" stroke="none"/>'
    '</svg>'
)
BRAND_NAME = '<span class="brand-name"><b>Job Hunting Agent</b><small>by Kairoz Corporation</small></span>'


# code: (name shown in the picker, text direction)
# Hindi translations are kept in scripts/i18n_strings.py and can be re-enabled
# by adding "hi" here and to ENABLED_PACKS in that script.
LANGUAGES = {"en": ("English", "ltr"), "ar": ("العربية", "rtl")}


def normalize_lang(value: str | None) -> str:
    value = (value or "").strip().lower()
    return value if value in LANGUAGES else "en"


def language_picker(extra_class: str = "") -> str:
    """The language menu. i18n.js selects the current language and saves a change."""
    options = "".join(f'<option value="{code}" lang="{code}">{name}</option>' for code, (name, _) in LANGUAGES.items())
    return (
        f'<label class="lang-picker {extra_class}"><span class="sr-only">Language</span>'
        f'<select data-lang-picker aria-label="Language">{options}</select></label>'
    )


def localize_document(html: str, lang: str) -> str:
    """Set <html lang dir> and load the language pack and translator.

    Works on every page (dashboard, auth, reports and the practice studios),
    so the page builders stay language-neutral.
    """
    lang = normalize_lang(lang)
    direction = LANGUAGES[lang][1]
    html = __import__("re").sub(r"<html lang=\"en\"", f'<html lang="{lang}" dir="{direction}"', html, count=1)
    pack = f'<script src="/static/ui/i18n/{lang}.js?v={ASSET_VERSION}"></script>' if lang != "en" else ""
    tags = f'{pack}<script src="/static/ui/i18n.js?v={ASSET_VERSION}"></script>'
    head_end = html.find("</head>")
    return html[:head_end] + tags + html[head_end:] if head_end != -1 else tags + html

# Simple 24px stroke icons, drawn for this app.
_ICONS = {
    "overview": '<path d="M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-4H4zM14 4v4h6V4z"/>',
    "run": '<circle cx="12" cy="12" r="8"/><path d="M10 8.5v7l5.5-3.5z"/>',
    "history": '<path d="M4 12a8 8 0 1 0 2.4-5.7M4 4v4h4"/><path d="M12 8v4l3 2"/>',
    "people": '<circle cx="9" cy="8" r="3.2"/><path d="M3.5 19a5.5 5.5 0 0 1 11 0"/><circle cx="17" cy="9" r="2.4"/><path d="M15.5 14.2A4.5 4.5 0 0 1 21 18.5"/>',
    "jobs": '<rect x="3.5" y="7" width="17" height="12" rx="2"/><path d="M9 7V5.5A1.5 1.5 0 0 1 10.5 4h3A1.5 1.5 0 0 1 15 5.5V7M3.5 12.5h17"/>',
    "resume": '<path d="M7 3.5h7l4 4V20a.5.5 0 0 1-.5.5h-10A.5.5 0 0 1 7 20z" transform="translate(-1 0)"/><path d="M9 12h6M9 15.5h6M13 3.5v4h4"/>',
    "approvals": '<path d="M4 6.5h16v11H4z"/><path d="m4.5 7 7.5 6 7.5-6"/>',
    "jd": '<path d="M7 3.5h10a1 1 0 0 1 1 1v15a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1v-15a1 1 0 0 1 1-1z"/><path d="M9 8h6M9 11.5h6M9 15h3"/><circle cx="16.5" cy="16.5" r="2.5"/><path d="m18.5 18.5 2 2"/>',
    "test": '<path d="M8 4h8M9 4v5l-4.5 8.5A1.5 1.5 0 0 0 5.8 20h12.4a1.5 1.5 0 0 0 1.3-2.5L15 9V4"/><path d="M7.5 14h9"/>',
    "interview": '<path d="M12 4a3 3 0 0 1 3 3v4a3 3 0 0 1-6 0V7a3 3 0 0 1 3-3z"/><path d="M6 11a6 6 0 0 0 12 0M12 17v3M9 20h6"/>',
    "progress": '<path d="M4 19h16"/><path d="m5 15 4-4 3 3 6-7"/><path d="M15 7h3v3"/>',
    "privacy": '<path d="M12 3.5 5 6v5.5c0 4.2 3 7.5 7 9 4-1.5 7-4.8 7-9V6z"/><path d="m9 12 2 2 4-4"/>',
    "admin": '<path d="M5 19V11M10 19V5M15 19v-6M20 19V8"/>',
    "gauge": '<path d="M4 17a8 8 0 1 1 16 0"/><path d="m12 17 4.5-5.5"/><circle cx="12" cy="17" r="1.2"/>',
    "institution": '<path d="M3.5 9.5 12 4.5l8.5 5"/><path d="M5.5 10v8M10 10v8M14 10v8M18.5 10v8"/><path d="M3.5 19.5h17"/>',
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "theme": '<path d="M12 4a8 8 0 1 0 8 8 6 6 0 0 1-8-8z"/>',
    "out": '<path d="M14 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-4M10 16l-4-4 4-4M6 12h9"/>',
}


def icon(name: str) -> str:
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{_ICONS[name]}</svg>'
    )


def _nav_link(href: str, label: str, icon_name: str, active: str, key: str, extra: str = "") -> str:
    current = ' aria-current="page"' if active == key else ""
    return f'<a class="nav-link" href="{href}"{current}>{icon(icon_name)}<span>{label}</span>{extra}</a>'


def head(title: str) -> str:
    """Document head shared by every page; the theme is applied before paint."""
    return (
        '<!doctype html><html lang="en" data-theme="light"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="light dark">'
        f"<title>{escape(title)} · Job Hunting Agent</title>"
        "<script>try{var t=localStorage.getItem('jha-theme');if(t)document.documentElement.setAttribute('data-theme',t)}catch(e){}</script>"
        '<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
        f'<link rel="stylesheet" href="{FONTS_URL}">'
        f'<link rel="stylesheet" href="/static/ui/app.css?v={ASSET_VERSION}">'
    )


def _has_college_invitation(user_email: str) -> bool:
    try:
        from .campus_db import student_membership

        return student_membership(user_email) is not None
    except Exception:  # the page still renders if the table is not there yet
        return False


def _manages_institution(user_email: str) -> bool:
    try:
        from .institution_db import admin_institutions

        return bool(admin_institutions(user_email))
    except Exception:  # the page still renders if the table is not there yet
        return False


def app_shell(
    title: str,
    user_email: str,
    body: str,
    *,
    active: str = "",
    script: str = "",
    scripts: tuple[str, ...] = (),
    is_admin: bool = False,
    actions: str = "",
    extra_head: str = "",
) -> str:
    """The signed-in layout: sidebar navigation, top bar and page content."""
    signed_in = bool(user_email)
    if signed_in:
        workspace = "".join([
            _nav_link("/#overview", "Overview", "overview", active, "overview"),
            _nav_link("/#run", "Run &amp; profile", "run", active, "run"),
            _nav_link("/history", "Run history", "history", active, "history"),
            _nav_link("/#jobs", "Job leads", "jobs", active, "jobs", '<span class="nav-count hidden" id="nav-jobs-count"></span>'),
            _nav_link("/#jd", "Job description", "jd", active, "jd"),
            _nav_link("/#resume", "Resume &amp; ATS", "resume", active, "resume"),
            _nav_link("/#approvals", "Approvals", "approvals", active, "approvals", '<span class="nav-count attention hidden" id="nav-approvals-count"></span>'),
        ])
        practice = "".join([
            _nav_link("/mock-test", "Mock Test", "test", active, "mock-test"),
            _nav_link("/mock-interview", "Mock Interview", "interview", active, "mock-interview"),
            _nav_link("/progress", "Progress reports", "progress", active, "progress"),
            _nav_link("/readiness", "My readiness", "gauge", active, "readiness"),
        ])
        account = _nav_link("/privacy", "Privacy &amp; my data", "privacy", active, "privacy")
        if _has_college_invitation(user_email):
            account += _nav_link("/sharing", "College sharing", "institution", active, "sharing")
        if _manages_institution(user_email):
            account += _nav_link("/institution", "Placement team", "institution", active, "institution")
        from .access import is_admin as _is_admin

        if is_admin or _is_admin(user_email):
            account += _nav_link("/admin/access", "Access", "privacy", active, "access")
            account += _nav_link("/admin/people", "People", "people", active, "people")
            account += _nav_link("/admin/metrics", "Admin metrics", "admin", active, "admin")
            account += _nav_link("/admin/institutions", "Institutions", "institution", active, "institutions")
        from .db import account_name

        name = account_name(user_email)
        initial = escape(((name or user_email)[:1] or "?").upper())
        who = (
            f'<b class="user-name" id="sidebar-name">{escape(name)}</b>' if name
            else '<a class="user-add-name" id="sidebar-add-name" href="/privacy#account-name-form" data-name-open>Add your name</a>'
        )
        foot = (
            f'<div class="user-line"><span class="avatar" aria-hidden="true" id="sidebar-avatar">{initial}</span>'
            f'<span class="user-who">{who}<span class="user-email">{escape(user_email)}</span></span></div>'
            '<form method="post" action="/api/auth/logout"><button class="btn btn-quiet" type="submit" style="width:100%;justify-content:flex-start">'
            f'{icon("out")}Sign out</button></form>'
        )
        nav = (
            f'<nav class="nav-group" aria-label="Workspace"><span class="nav-heading">Workspace</span>{workspace}</nav>'
            f'<nav class="nav-group" aria-label="Practice"><span class="nav-heading">Practice</span>{practice}</nav>'
            f'<nav class="nav-group" aria-label="Account"><span class="nav-heading">Account</span>{account}</nav>'
        )
    else:
        nav = (
            '<nav class="nav-group" aria-label="Account">'
            + _nav_link("/privacy", "Privacy &amp; my data", "privacy", active, "privacy")
            + '<a class="nav-link" href="/login">' + icon("out") + "<span>Sign in</span></a></nav>"
        )
        foot = ""
    script_tags = "".join(f'<script src="{src}?v={ASSET_VERSION}" defer></script>' for src in scripts)
    return (
        head(title) + extra_head + "</head>"
        + ('<body class="ux"' + (f' data-jha-account="{escape(user_email)}"' if signed_in else "") + '>')
        + (f'<script src="/static/ui/account_guard.js?v={ASSET_VERSION}"></script>' if signed_in else "")
        + '<a class="skip-link" href="#content">Skip to content</a>'
        '<div class="shell">'
        '<aside class="sidebar" id="sidebar" aria-label="Main navigation">'
        f'<a class="brand" href="/" aria-label="Job Hunting Agent: start a new search" title="Start a new search"><span class="brand-mark">{BRAND_MARK}</span>{BRAND_NAME}</a>'
        f'{nav}<div class="sidebar-foot">{foot}</div></aside>'
        '<div class="main"><header class="topbar">'
        f'<button class="btn btn-icon menu-button" id="menu-button" type="button" aria-controls="sidebar" aria-expanded="false" aria-label="Open navigation">{icon("menu")}</button>'
        f'<h1 class="topbar-title" id="page-title">{escape(title)}</h1>'
        f'<div class="topbar-actions">{actions}{language_picker()}'
        f'<button class="btn btn-icon btn-quiet" type="button" data-theme-toggle aria-label="Switch to dark theme">{icon("theme")}</button></div>'
        '</header>'
        f'<main class="content" id="content" tabindex="-1">{body}</main></div></div>'
        f'<script src="/static/ui/shell.js?v={ASSET_VERSION}"></script>{script_tags}'
        + (f"<script>{script}</script>" if script else "")
        + "</body></html>"
    )


def practice_nav(active: str, user_email: str) -> str:
    """Compact top navigation for the full-screen practice studios."""
    links = [("/", "Dashboard", ""), ("/#jobs", "Job leads", ""), ("/mock-test", "Mock Test", "mock-test"),
             ("/mock-interview", "Mock Interview", "mock-interview"), ("/progress", "Progress reports", "progress")]
    current = ' aria-current="page"'
    items = "".join(
        f'<a href="{href}"{current if key and key == active else ""}>{label}</a>' for href, label, key in links
    )
    return (
        f'<link rel="stylesheet" href="{FONTS_URL}">'
        f'<link rel="stylesheet" href="/static/ui/app.css?v={ASSET_VERSION}">'
        f'<span hidden data-jha-account="{escape(user_email)}"></span>'
        f'<script src="/static/ui/account_guard.js?v={ASSET_VERSION}"></script>'
        '<nav class="ux-nav" aria-label="Main navigation">'
        f'<a class="ux-nav-brand" href="/">{BRAND_MARK}Job Hunting Agent</a>'
        f'{items}<span class="ux-nav-end">{language_picker("ux-nav-lang")}<span style="color:#cfe6e4;font-weight:500">{escape(user_email)}</span>'
        '<form method="post" action="/api/auth/logout"><button type="submit">Sign out</button></form></span></nav>'
    )


# Styles for the report pages that the design system does not already cover.
_PAGE_STYLE = r"""<style>
  .ux .kpis { display:grid; grid-template-columns:repeat(5, minmax(0,1fr)); gap:0; border:1px solid var(--line); border-radius:var(--r-lg); background:var(--panel); overflow:hidden; }
  .ux .kpi { padding:16px 18px; border-left:1px solid var(--line); min-width:0; }
  .ux .kpi:first-child { border-left:0; }
  .ux .kpi > span { color:var(--muted); font-size:13px; }
  .ux .kpi strong { display:block; margin-top:6px; font:600 26px/1.1 var(--display); }
  .ux .kpi small { display:block; margin-top:6px; color:var(--muted); font-size:12px; }
  .ux .up { color:var(--good); } .ux .down { color:var(--bad); }
  .ux .two { display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); gap:16px; }
  .ux .two > * { min-width:0; overflow-x:auto; }
  .ux .controls { display:flex; gap:14px; flex-wrap:wrap; align-items:end; }
  .ux .controls > * { min-width:0; max-width:100%; }
  .ux .segmented { max-width:100%; flex-wrap:wrap; }
  .ux .control-label { display:block; font-size:13px; font-weight:600; color:var(--muted); margin-bottom:6px; }
  .ux .chart { width:100%; height:220px; }
  .ux .chart text { fill:var(--muted); font-size:10px; }
  .ux .legend { display:flex; gap:14px; font-size:13px; color:var(--muted); margin-top:8px; }
  .ux .legend i { display:inline-block; width:10px; height:10px; border-radius:2px; margin-right:6px; vertical-align:-1px; }
  .ux ul.steps { margin:6px 0 0; padding-inline-start:20px; }
  .ux ul.steps li { margin:6px 0; }
  .ux .rec { border-color: rgba(255,178,36,.35); background: radial-gradient(120% 140% at 0% 0%, var(--accent-soft), transparent 50%), var(--panel); }
  .ux .rec-grid { display:grid; grid-template-columns:minmax(0,1.5fr) minmax(0,1fr); gap:22px; align-items:start; }
  .ux .rec h3 { margin-bottom:12px; }
  .ux .rec-grid > section { min-width:0; }
  .ux .gaps-table td { vertical-align:top; }
  .ux .gaps-table td:first-child { width:1%; white-space:nowrap; }
  .ux .rec-steps { list-style:none; counter-reset:step; margin:0; padding:0; display:grid; gap:12px; }
  .ux .rec-steps li { counter-increment:step; position:relative; display:grid; gap:6px; padding:14px 16px 14px 50px; border:1px solid var(--line); border-radius:var(--r-md); background:var(--panel-2); }
  .ux .rec-steps li::before { content:counter(step); position:absolute; inset-inline-start:14px; top:14px; width:26px; height:26px; border-radius:50%; display:grid; place-items:center; background:var(--accent); color:var(--accent-ink); font:800 13px/1 var(--display); }
  [dir="rtl"] .ux .rec-steps li { padding:14px 50px 14px 16px; }
  .ux .rec-step-head { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
  .ux .rec-action { font-weight:600; }
  .ux .rec-steps .btn { justify-self:start; }
  @media (max-width: 1080px) { .ux .rec-grid { grid-template-columns:1fr; } }
  .ux .gap-label { display:none; }
  /* Phones: each gap becomes a small card instead of a four-column row. */
  @media (max-width: 640px) {
    .ux .gaps-table thead { display:none; }
    .ux .gaps-table, .ux .gaps-table tbody, .ux .gaps-table tr, .ux .gaps-table td { display:block; width:auto; }
    .ux .gaps-table tr { display:grid; grid-template-columns:auto 1fr; gap:4px 10px; padding:12px 14px; border-bottom:1px solid var(--line); }
    .ux .gaps-table td, .ux .table-wrap .gaps-table td:first-child { padding:0; border:0; }
    .ux .gaps-table td:nth-child(3), .ux .gaps-table td:nth-child(4) { grid-column:1 / -1; }
    .ux .gap-label { display:inline; }
  }
  .ux .bar { min-width:80px; }
  .ux .panel h2 { margin-bottom:12px; font-size:18px; }
  .ux .kpi strong { font-size:24px; }
  .ux .panel table td, .ux .panel table th { padding:8px 10px; }
  .ux .metric-card { overflow-wrap:anywhere; overflow-x:auto; }
  .ux .metric-card table { font-size:13px; }
  .ux .metric-card table table { margin:2px 0; }
  @media (max-width: 1080px) { .ux .kpis { grid-template-columns:repeat(3, minmax(0,1fr)); } .ux .kpi:nth-child(4) { border-left:0; } .ux .kpi:nth-child(n+4) { border-top:1px solid var(--line); } }
  @media (max-width: 860px) { .ux .two { grid-template-columns:1fr; } }
  @media (max-width: 560px) { .ux .kpis { grid-template-columns:1fr 1fr; } .ux .kpi { border-left:0; border-top:1px solid var(--line); } .ux .kpi:nth-child(even) { border-left:1px solid var(--line); } .ux .kpi:first-child, .ux .kpi:nth-child(2) { border-top:0; } }
</style>"""


_ESCAPE_JS = r"""
    const escapeHtml = UI.escape;
    const api = UI.api;
"""


# ---------------------------------------------------------------------------
# Progress reports
# ---------------------------------------------------------------------------
_PROGRESS_BODY = r"""
  <section>
    <p class="muted" style="max-width:68ch">Your resume, practice and applications over time.</p>
    <div class="chips" id="quota" aria-live="polite" style="margin-top:10px"></div>
    <div class="controls" style="margin-top:14px">
      <div><span class="control-label" id="period-label">Period</span>
        <div class="segmented" id="period" role="group" aria-labelledby="period-label"><button type="button" data-period="daily" aria-pressed="false">Daily (14 days)</button><button type="button" data-period="weekly" aria-pressed="true">Weekly (8 weeks)</button></div></div>
      <label style="flex:1 1 220px;min-width:0;max-width:420px"><span class="control-label">Job</span><select id="job"><option value="">All practice</option></select></label>
      <span class="muted" id="status" role="status"></span>
    </div>
  </section>
  <div id="membership-slot" data-membership="notice"></div>
  <section class="panel ai-coach" aria-labelledby="coach-title" id="coach-panel" hidden>
    <div class="panel-head"><div><h2 id="coach-title">Your coach</h2><p class="muted">Written from your own scores. One note a day.</p></div>
      <button class="btn btn-sm" type="button" id="coach-refresh">Write a new note</button></div>
    <div id="coach"></div>
  </section>
  <section class="panel journey" aria-labelledby="journey-title">
    <div class="panel-head"><h2 id="journey-title">Your progress</h2></div>
    <div class="journey-grid" id="journey"><div class="skeleton" style="height:120px"></div></div>
  </section>
  <section class="panel" aria-labelledby="outcomes-title">
    <div class="panel-head"><div><h2 id="outcomes-title">Applications and offers</h2>
      <p class="muted">Add what happens with your applications. Offers and placements stay unconfirmed until your placement team confirms them.</p></div></div>
    <div class="outcome-counts" id="outcome-counts"></div>
    <form class="outcome-form" id="outcome-form" novalidate autocomplete="off">
      <label class="field"><span class="field-label">What happened</span><select id="outcome-kind"><option value="application">Applied</option><option value="interview">Interview call</option><option value="offer">Offer</option><option value="placed">Placed (joined)</option></select></label>
      <label class="field"><span class="field-label">Company</span><input id="outcome-company" maxlength="80"></label>
      <label class="field"><span class="field-label">Role</span> <span class="field-hint">Optional</span><input id="outcome-role" maxlength="80"></label>
      <label class="field"><span class="field-label">Date</span> <span class="field-hint">Optional</span><input id="outcome-date" type="date"></label>
      <div class="outcome-submit"><button class="btn btn-primary" type="submit">Add</button></div>
      <p class="fill-status warn" id="outcome-error" role="alert"></p>
    </form>
    <div id="outcome-list"></div>
  </section>
  <section class="kpis" id="kpis" aria-label="Summary"></section>
  <section class="panel rec" id="recommendation" aria-labelledby="rec-title">
    <div class="panel-head"><div><h2 id="rec-title">Recommendation from Kairoz</h2>
      <p class="muted" id="rec-basis" style="max-width:76ch">Based on your mock tests, mock interviews, the ATS check of your resume, the skills for your target roles and your job leads.</p></div>
      <div class="chips" id="rec-summary" aria-live="polite"></div></div>
    <div class="rec-grid">
      <section aria-labelledby="gaps-title"><h3 id="gaps-title">Gaps</h3><div id="gaps"><div class="skeleton" style="height:140px"></div></div></section>
      <section aria-labelledby="next-title"><h3 id="next-title">Next steps</h3><ol class="rec-steps" id="next-steps"></ol></section>
    </div>
  </section>
  <section class="two">
    <div class="panel"><h2>Mock Test scores</h2><div id="test-chart"></div><div class="legend"><span><i style="background:var(--info)"></i>Attempts</span><span><i style="background:var(--good)"></i>Average score %</span></div></div>
    <div class="panel"><h2>Mock Interview scores</h2><div id="interview-chart"></div><div class="legend"><span><i style="background:var(--info)"></i>Sessions</span><span><i style="background:var(--accent)"></i>Average score</span></div></div>
  </section>
  <section class="two">
    <div class="panel"><h2>Topic accuracy (Mock Test)</h2><div id="topics"></div></div>
    <div class="panel"><h2>Interview skills</h2><div id="dimensions"></div></div>
  </section>
  <section class="two">
    <div class="panel"><h2>By difficulty and coding</h2><div id="difficulty"></div></div>
    <div class="panel"><h2>Interview question types</h2><div id="categories"></div></div>
  </section>
  <section class="two">
    <div class="panel"><h2>Recent tests</h2><div id="recent-tests"></div></div>
    <div class="panel"><h2>Recent interviews</h2><div id="recent-interviews"></div></div>
  </section>
"""

_PROGRESS_SCRIPT = _ESCAPE_JS + r"""
    const state = { period: 'weekly', job: new URLSearchParams(location.search).get('job') || '', jobsLoaded: false };
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone || 'Asia/Kolkata';
    function change(value, unit) {
      if (value === null || value === undefined) return '<small>No earlier data to compare</small>';
      const cls = value > 0 ? 'up' : value < 0 ? 'down' : '';
      return `<small class="${cls}">${value > 0 ? '+' : ''}${escapeHtml(value)}${unit} vs previous period</small>`;
    }
    function kpi(label, value, extra) {
      return `<div class="kpi"><span>${escapeHtml(label)}</span><strong>${value === null || value === undefined ? '-' : escapeHtml(value)}</strong>${extra || ''}</div>`;
    }
    function chart(buckets, countKey, valueKey, color, max) {
      if (!buckets.length) return '<p class="muted">No data yet.</p>';
      const width = 560, height = 210, pad = 28, n = buckets.length, slot = (width - pad * 2) / n;
      const maxCount = Math.max(1, ...buckets.map((b) => b[countKey] || 0));
      let bars = '', points = [], labels = '';
      buckets.forEach((b, i) => {
        const x = pad + i * slot;
        const h = ((b[countKey] || 0) / maxCount) * (height - pad * 2) * 0.55;
        bars += `<rect x="${x + slot * 0.2}" y="${height - pad - h}" width="${slot * 0.6}" height="${h}" rx="2" fill="var(--info)" opacity=".4"><title>${escapeHtml(b.label)}: ${b[countKey] || 0}</title></rect>`;
        if (b[valueKey] !== null && b[valueKey] !== undefined) {
          const y = height - pad - (Math.min(max, b[valueKey]) / max) * (height - pad * 2);
          points.push([x + slot / 2, y, b[valueKey], b.label]);
        }
        if (n <= 8 || i % 2 === 0) labels += `<text x="${x + slot / 2}" y="${height - 8}" text-anchor="middle">${escapeHtml(b.label.replace('Week of ', ''))}</text>`;
      });
      const line = points.length > 1 ? `<polyline fill="none" stroke="${color}" stroke-width="2.5" points="${points.map((p) => p[0] + ',' + p[1]).join(' ')}"/>` : '';
      const dots = points.map((p) => `<circle cx="${p[0]}" cy="${p[1]}" r="4" fill="${color}"><title>${escapeHtml(p[3])}: ${escapeHtml(p[2])}</title></circle>`).join('');
      const grid = [0, 50, 100].map((v) => { const y = height - pad - (v / 100) * (height - pad * 2) * (100 / max); return `<line x1="${pad}" x2="${width - pad}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="4" y="${y + 3}">${v}</text>`; }).join('');
      return `<svg class="chart" viewBox="0 0 ${width} ${height}" role="img" aria-label="Score trend">${grid}${bars}${line}${dots}${labels}</svg>`;
    }
    function bar(percent, status) {
      return `<div class="bar"><i class="${escapeHtml(status || '')}" style="width:${Math.max(0, Math.min(100, Number(percent) || 0))}%"></i></div>`;
    }
    const PRIORITY = { high: ['High', 'bad'], medium: ['Medium', 'warn'], low: ['Low', 'info'] };
    function priorityBadge(level) {
      const [label, kind] = PRIORITY[level] || PRIORITY.low;
      return `<span class="badge ${kind}">${escapeHtml(label)}</span>`;
    }
    function renderRecommendation(rec) {
      const gaps = rec.gaps || [];
      const based = rec.based_on || {};
      const summary = rec.summary || {};
      // One fixed sentence shape per case, so it can be translated whole.
      if (based.mock_tests !== undefined) {
        const roles = (based.target_roles || []).length ? ` Target roles: ${based.target_roles.join(', ')}.` : '';
        document.getElementById('rec-basis').innerHTML = (based.resume_checked_at
          ? `<span>${escapeHtml(`Based on ${based.mock_tests} mock tests, ${based.mock_interviews} mock interviews, your resume check on ${String(based.resume_checked_at).slice(0, 10)} and ${based.job_leads || 0} job leads.`)}</span>`
          : `<span>${escapeHtml(`Based on ${based.mock_tests} mock tests and ${based.mock_interviews} mock interviews.`)}</span>`)
          + (roles ? ` <span>${escapeHtml(roles.trim())}</span>` : '');
      }
      document.getElementById('rec-summary').innerHTML = ['high', 'medium', 'low'].filter((level) => summary[level])
        .map((level) => `<span class="badge ${PRIORITY[level][1]}">${escapeHtml(`${summary[level]} ${PRIORITY[level][0].toLowerCase()} priority`)}</span>`).join('');
      document.getElementById('gaps').innerHTML = gaps.length
        ? `<div class="table-wrap"><table class="gaps-table"><thead><tr><th>Priority</th><th>Area</th><th>Gap</th><th>What we saw</th></tr></thead><tbody>${gaps.map((gap) => `<tr><td>${priorityBadge(gap.priority)}</td><td><strong>${escapeHtml(gap.area)}</strong></td><td>${escapeHtml(gap.gap)}</td><td class="faint"><span class="gap-label">What we saw: </span>${escapeHtml(gap.evidence)}</td></tr>`).join('')}</tbody></table></div>`
        : `<div class="notice good"><span>${escapeHtml(rec.unavailable ? 'Recommendations are not available right now.' : 'No gaps found. Your resume, job leads and practice scores look strong.')}</span></div>`;
      document.getElementById('next-steps').innerHTML = (rec.next_steps || []).map((step) => `<li>
          <div class="rec-step-head">${priorityBadge(step.priority)}<span class="faint">${escapeHtml(step.area)}</span></div>
          <p class="rec-action">${escapeHtml(step.action)}</p>
          <p class="faint">Why: <span>${escapeHtml(step.why)}</span></p>
          ${step.link ? `<a class="btn btn-sm" href="${escapeHtml(step.link)}">${escapeHtml(step.link_label || 'Open')}</a>` : ''}
        </li>`).join('');
    }
    function render(report) {
      const t = report.mock_test, iv = report.mock_interview;
      document.getElementById('kpis').innerHTML = [
        kpi('Readiness index', report.readiness_index === null ? '-' : report.readiness_index + '/100', `<small>${escapeHtml(report.readiness_label || 'Practise to see your readiness')}</small>`),
        kpi('Practice streak', report.streak_days + (report.streak_days === 1 ? ' day' : ' days'), `<small>${escapeHtml(report.practice_days_in_window)} practice days in this window</small>`),
        kpi('Mock Test average', t.summary.avg_percent === null ? '-' : t.summary.avg_percent + '%', change(t.summary.change, ' pts')),
        kpi('Interview average', iv.summary.avg_score === null ? '-' : iv.summary.avg_score + '/100', change(iv.summary.change, ' pts')),
        kpi('Completed', `${t.summary.completed} tests, ${iv.summary.completed} interviews`, `<small>Completion: tests ${t.summary.completion_rate === null ? '-' : Math.round(t.summary.completion_rate * 100) + '%'}, interviews ${iv.summary.completion_rate === null ? '-' : Math.round(iv.summary.completion_rate * 100) + '%'}</small>`),
      ].join('');
      renderRecommendation(report.recommendations || {});
      document.getElementById('test-chart').innerHTML = chart(t.buckets, 'attempts', 'avg_percent', 'var(--good)', 100);
      document.getElementById('interview-chart').innerHTML = chart(iv.buckets, 'sessions', 'avg_score', 'var(--accent)', 100);
      document.getElementById('topics').innerHTML = t.topics.length ? `<table><thead><tr><th>Topic</th><th>Accuracy</th><th></th><th>Change</th></tr></thead><tbody>${t.topics.map((row) => `<tr><td>${escapeHtml(row.label)}<br><span class="faint">${escapeHtml(row.correct)}/${escapeHtml(row.answered)} correct</span></td><td>${escapeHtml(row.percent)}%</td><td>${bar(row.percent, row.status)}</td><td class="${row.change > 0 ? 'up' : row.change < 0 ? 'down' : ''}">${row.change === null ? '-' : (row.change > 0 ? '+' : '') + row.change}</td></tr>`).join('')}</tbody></table>` : '<p class="muted">Complete a mock test to see topic accuracy.</p>';
      document.getElementById('dimensions').innerHTML = iv.dimensions.some((row) => row.avg !== null) ? `<table><tbody>${iv.dimensions.map((row) => `<tr><td>${escapeHtml(row.name)}</td><td>${row.avg === null ? '-' : escapeHtml(row.avg)}</td><td>${bar(row.avg, row.avg >= 75 ? 'strong' : row.avg >= 55 ? 'developing' : 'weak')}</td><td class="${row.change > 0 ? 'up' : row.change < 0 ? 'down' : ''}">${row.change === null ? '-' : (row.change > 0 ? '+' : '') + row.change}</td></tr>`).join('')}</tbody></table>${iv.coding.answers ? `<p class="muted">Coding answers: ${escapeHtml(iv.coding.answers)}, average ${escapeHtml(iv.coding.avg_score)}/100</p>` : ''}` : '<p class="muted">Complete a mock interview to see skill scores.</p>';
      document.getElementById('difficulty').innerHTML = t.difficulty.length ? `<table><tbody>${t.difficulty.map((row) => `<tr><td style="text-transform:capitalize">${escapeHtml(row.difficulty)}</td><td>${row.percent === null ? '-' : escapeHtml(row.percent) + '%'}</td><td>${bar(row.percent)}</td><td class="faint">${escapeHtml(row.answered)} answered</td></tr>`).join('')}${t.coding.questions ? `<tr><td>Code questions</td><td>${escapeHtml(t.coding.percent)}%</td><td>${bar(t.coding.percent)}</td><td class="faint">${escapeHtml(t.coding.correct)}/${escapeHtml(t.coding.questions)}</td></tr>` : ''}</tbody></table>` : '<p class="muted">No graded questions yet.</p>';
      document.getElementById('categories').innerHTML = iv.categories.length ? `<table><tbody>${iv.categories.map((row) => `<tr><td>${escapeHtml(row.category)}</td><td>${escapeHtml(row.avg)}</td><td>${bar(row.avg, row.avg >= 75 ? 'strong' : row.avg >= 55 ? 'developing' : 'weak')}</td><td class="faint">${escapeHtml(row.answers)}</td></tr>`).join('')}</tbody></table>` : '<p class="muted">No interview answers yet.</p>';
      document.getElementById('recent-tests').innerHTML = t.recent.length ? `<table><thead><tr><th>Job</th><th>Score</th><th>Date</th></tr></thead><tbody>${t.recent.map((row) => `<tr><td><a href="/mock-test?test=${encodeURIComponent(row.test_id)}">${escapeHtml(row.job_title || 'General practice')}</a><br><span class="faint">${escapeHtml(row.length)}, ${escapeHtml(row.difficulty)}</span></td><td>${escapeHtml(row.percent)}%</td><td class="faint">${escapeHtml(String(row.completed_at || '').slice(0, 10))}</td></tr>`).join('')}</tbody></table>` : '<p class="muted">No tests in this window. <a href="/mock-test">Start a mock test</a>.</p>';
      document.getElementById('recent-interviews').innerHTML = iv.recent.length ? `<table><thead><tr><th>Interview</th><th>Score</th><th>Date</th></tr></thead><tbody>${iv.recent.map((row) => `<tr><td>${escapeHtml(row.job_title || 'General practice')}</td><td>${escapeHtml(row.score)}/100</td><td class="faint">${escapeHtml(String(row.completed_at || '').slice(0, 10))}</td></tr>`).join('')}</tbody></table>` : '<p class="muted">No interviews in this window. <a href="/mock-interview">Start a mock interview</a>.</p>';
      if (!state.jobsLoaded) {
        state.jobsLoaded = true;
        const select = document.getElementById('job');
        report.jobs.forEach((job) => {
          const option = document.createElement('option');
          option.value = job.job_id;
          option.textContent = `${job.title}${job.company ? ', ' + job.company : ''} (${job.tests} tests, ${job.interviews} interviews)`;
          select.appendChild(option);
        });
        select.value = state.job;
      }
    }
    async function load() {
      const status = document.getElementById('status');
      status.textContent = 'Loading…';
      try {
        const query = new URLSearchParams({ period: state.period, job_id: state.job, tz });
        render(await api('/api/progress/report?' + query.toString()));
        status.textContent = '';
      } catch (error) {
        status.textContent = error.message;
      }
    }
    document.querySelectorAll('#period button').forEach((button) => button.addEventListener('click', () => {
      state.period = button.dataset.period;
      document.querySelectorAll('#period button').forEach((other) => other.setAttribute('aria-pressed', String(other === button)));
      load();
    }));
    document.getElementById('job').addEventListener('change', (event) => { state.job = event.target.value; load(); });
    load();
    async function loadQuota() {
      // This calendar week's allowance (Mon-Sun): the reports above can only
      // contain the sessions the weekly limits allowed.
      try {
        const usage = (await api('/api/usage')).usage || {};
        document.getElementById('quota').innerHTML = ['mock_interview', 'mock_test']
          .filter((key) => usage[key])
          .map((key) => {
            const item = usage[key];
            const name = key === 'mock_interview' ? 'Mock interviews' : 'Mock tests';
            const value = item.unlimited ? `${item.used} used (no limit)` : `${item.used} of ${item.limit} used`;
            return `<span class="chip">${escapeHtml(name)} this week: ${escapeHtml(value)}</span>`;
          }).join('') + (usage.mock_test ? `<span class="chip">Resets ${escapeHtml(usage.mock_test.resets_label)}</span>` : '');
      } catch (error) {
        document.getElementById('quota').innerHTML = '';
      }
    }
    loadQuota();

    // ---- Your progress: completion, first vs latest scores, outcomes
    const KIND_LABEL = { application: 'Applied', interview: 'Interview call', offer: 'Offer', placed: 'Placed' };
    function scoreCard(title, pair, unit, emptyText) {
      if (pair.latest === null) return `<div class="journey-card"><span>${escapeHtml(title)}</span><strong>-</strong><small>${escapeHtml(emptyText)}</small></div>`;
      const change = pair.change === null ? '' : ` <em class="${pair.change > 0 ? 'up' : pair.change < 0 ? 'down' : ''}">${pair.change > 0 ? '+' : ''}${escapeHtml(pair.change)}</em>`;
      const first = pair.first === null || pair.count < 2 ? 'Your starting score' : `Started at ${pair.first}${unit} on ${String(pair.first_at).slice(0, 10)}`;
      return `<div class="journey-card"><span>${escapeHtml(title)}</span><strong>${escapeHtml(pair.latest)}${escapeHtml(unit)}${change}</strong><small>${escapeHtml(first)}</small></div>`;
    }
    function renderJourney(summary) {
      const done = summary.completion;
      const gaps = summary.skills_to_improve || {};
      const skills = [...(gaps.from_resume_check || []), ...(gaps.from_job_descriptions || [])];
      document.getElementById('journey').innerHTML = [
        `<div class="journey-card"><span>Profile and resume</span><strong>${escapeHtml(done.percent)}%</strong><small>${done.missing.length ? `Add: ${escapeHtml(done.missing.join(', '))}. <a href="/#run">Run &amp; profile</a>` : 'Complete'}</small></div>`,
        scoreCard('Resume score', summary.resume_score, '/100', 'Run the agent to get your first score'),
        scoreCard('Mock test', summary.mock_test, '%', 'Take a mock test to get your first score'),
        scoreCard('Mock interview', summary.mock_interview, '/100', 'Take a mock interview to get your first score'),
        `<div class="journey-card wide"><span>Skills to improve</span>${skills.length ? `<div class="chips">${skills.map((skill) => `<span class="chip">${escapeHtml(skill)}</span>`).join('')}</div>` : '<small>Nothing flagged yet. Run the agent or add a job description to see gaps.</small>'}</div>`,
      ].join('');
      renderOutcomes(summary.outcomes);
    }
    function renderOutcomes(outcomes) {
      const counts = outcomes.counts || {};
      document.getElementById('outcome-counts').innerHTML = ['application', 'interview', 'offer', 'placed'].map((kind) => {
        const item = counts[kind] || { total: 0, confirmed: 0 };
        const extra = kind === 'offer' || kind === 'placed' ? `<small>${escapeHtml(item.confirmed)} confirmed</small>` : '';
        return `<div class="kpi"><span>${escapeHtml(KIND_LABEL[kind])}</span><strong>${escapeHtml(item.total)}</strong>${extra}</div>`;
      }).join('');
      const items = outcomes.items || [];
      document.getElementById('outcome-list').innerHTML = items.length
        ? `<div class="table-wrap"><table><thead><tr><th>What</th><th>Company</th><th>Role</th><th>Date</th><th>Status</th><th></th></tr></thead><tbody>${items.map((item) => `<tr>
            <td>${escapeHtml(KIND_LABEL[item.kind] || item.kind)}${item.entered_by === 'placement' ? '<br><small class="faint">Added by your placement team</small>' : ''}</td><td>${escapeHtml(item.company)}</td><td>${escapeHtml(item.role || '-')}</td>
            <td class="faint">${escapeHtml(item.happened_on || String(item.ts).slice(0, 10))}</td>
            <td><span class="badge ${item.status === 'confirmed' ? 'good' : ''}">${escapeHtml(item.status === 'confirmed' ? 'Confirmed' : 'Unconfirmed')}</span></td>
            <td>${item.entered_by === 'student' && item.status !== 'confirmed' ? `<button class="btn btn-sm btn-quiet" type="button" data-outcome-delete="${escapeHtml(item.id)}">Remove</button>` : ''}</td></tr>`).join('')}</tbody></table></div>`
        : '<p class="muted">Nothing added yet.</p>';
    }
    async function loadJourney() {
      try { renderJourney(await api('/api/progress/summary')); }
      catch (error) { document.getElementById('journey').innerHTML = `<p class="muted">${escapeHtml(error.message)}</p>`; }
    }
    document.getElementById('outcome-form').addEventListener('submit', async (event) => {
      event.preventDefault();
      const error = document.getElementById('outcome-error');
      error.textContent = '';
      try {
        const outcomes = await api('/api/progress/outcomes', { method: 'POST', body: {
          kind: document.getElementById('outcome-kind').value, company: document.getElementById('outcome-company').value,
          role: document.getElementById('outcome-role').value, happened_on: document.getElementById('outcome-date').value } });
        event.target.reset();
        renderOutcomes(outcomes);
      } catch (failure) { error.textContent = failure.message; }
    });
    document.getElementById('outcome-list').addEventListener('click', async (event) => {
      const button = event.target.closest('[data-outcome-delete]');
      if (!button) return;
      try { renderOutcomes(await api(`/api/progress/outcomes/${button.dataset.outcomeDelete}`, { method: 'DELETE' })); }
      catch (failure) { document.getElementById('outcome-error').textContent = failure.message; }
    });
    loadJourney();

    // ---- Coach note (optional; the page works without it)
    async function loadCoach(refresh) {
      const panel = document.getElementById('coach-panel');
      const host = document.getElementById('coach');
      const state = window.JHA_AI ? await window.JHA_AI.consentState() : { available: false };
      if (!state.available) return;
      panel.hidden = false;
      if (!state.given) {
        window.JHA_AI.consentBlock(host, () => loadCoach(false), 'Show my plan');
        return;
      }
      host.innerHTML = '<div class="skeleton" style="height:90px"></div>';
      try {
        const note = await api(`/api/progress/coach${refresh ? '?refresh=true' : ''}`);
        host.innerHTML = `<p><strong>${escapeHtml(note.headline)}</strong></p>
          <div class="journey-grid">
            <div class="journey-card"><span>Going well</span>${note.going_well.length ? `<ul class="ai-list">${note.going_well.map((item) => `<li>${escapeHtml(item)}</li>`).join('')}</ul>` : '<small>Nothing yet.</small>'}</div>
            <div class="journey-card"><span>Focus on</span><ul class="ai-list">${note.focus_areas.map((item) => `<li><strong>${escapeHtml(item.area)}</strong>: ${escapeHtml(item.why)}</li>`).join('')}</ul></div>
            <div class="journey-card wide"><span>Next 7 days</span><ol class="ai-list">${note.plan.map((item) => `<li>${escapeHtml(item.task)}</li>`).join('')}</ol></div>
          </div>`;
      } catch (error) {
        if (error.status === 428) window.JHA_AI.consentBlock(host, () => loadCoach(false), 'Show my plan');
        else host.innerHTML = `<p class="muted">${escapeHtml(error.message)}</p>`;
      }
    }
    document.getElementById('coach-refresh').addEventListener('click', () => loadCoach(true));
    // The shared AI script loads after this one.
    if (document.readyState === 'complete') loadCoach(false); else window.addEventListener('load', () => loadCoach(false));
"""


def progress_page(user_email: str, is_admin: bool = False) -> str:
    return app_shell("Progress reports", user_email, _PROGRESS_BODY, active="progress", script=_PROGRESS_SCRIPT,
                     scripts=("/static/ui/membership.js", "/static/ui/ai_tools.js"), is_admin=is_admin, extra_head=_PAGE_STYLE)


# ---------------------------------------------------------------------------
# Run history: every run of this account, with whose profile it was for
# ---------------------------------------------------------------------------
_HISTORY_BODY = """
<div class="view-head"><div><p>Every run on this account, newest first. Open one to see its results again.</p></div>
  <div class="btn-row"><button class="btn btn-primary" type="button" data-new-search>New search</button></div></div>
<div id="history-schedule" style="margin-top:14px"></div>
<section class="panel" aria-labelledby="history-title" style="margin-top:14px"><h2 id="history-title" class="sr-only">Runs</h2>
  <div id="history-list" aria-live="polite"><p class="muted">Loading…</p></div>
  <div class="btn-row" style="margin-top:12px"><button class="btn btn-sm hidden" type="button" id="history-more">Show more</button></div>
</section>
"""

_HISTORY_SCRIPT = _ESCAPE_JS + r"""
    const list = document.getElementById('history-list');
    const more = document.getElementById('history-more');
    let offset = 0, rows = [], activeId = 0;
    const PAGE = 50;
    function when(value) {
      const date = new Date(value);
      return Number.isNaN(date.getTime()) ? String(value || '') : date.toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
    }
    function row(item) {
      const p = item.profile || {};
      const who = p.name || 'Name not given';
      const details = [p.target_roles, p.locations, p.experience_years ? `${p.experience_years} yrs` : 'Fresher', p.resume_name].filter(Boolean);
      const shown = item.run_id === activeId;
      return `<article class="history-row${shown ? ' is-active' : ''}">
        <div class="history-main">
          <div class="history-title"><strong>${escapeHtml(who)}</strong>
            <span class="badge ${item.trigger === 'scheduled' ? 'info' : ''}">${item.trigger === 'scheduled' ? 'Daily run' : 'Run'}</span>
            ${shown ? '<span class="badge good">On screen now</span>' : ''}</div>
          <p class="muted">${details.map(escapeHtml).join(' · ')}</p>
          <p class="faint">${escapeHtml(when(item.generated_at))} · ATS score ${escapeHtml(item.ats_score)} · ${escapeHtml(item.job_count)} job leads</p>
        </div>
        <div class="btn-row history-actions">
          <button class="btn btn-sm btn-primary" type="button" data-open="${item.run_id}">Open results</button>
          ${p.can_reuse ? `<button class="btn btn-sm" type="button" data-reuse="${item.run_id}">Use these details</button>` : ''}
        </div></article>`;
    }
    function render(total) {
      list.innerHTML = rows.length ? rows.map(row).join('')
        : '<div class="empty"><strong>No runs yet</strong><p class="muted">Upload a resume on Run &amp; profile and run the agent.</p><a class="btn btn-primary btn-sm" href="/#run">Go to Run &amp; profile</a></div>';
      more.classList.toggle('hidden', rows.length >= total);
    }
    async function load() {
      try {
        const data = await api(`/api/history?limit=${PAGE}&offset=${offset}`);
        activeId = data.active_run_id || 0;
        rows = rows.concat(data.runs || []);
        offset = rows.length;
        render(data.total || 0);
        const s = data.schedule;
        document.getElementById('history-schedule').innerHTML = s
          ? `<div class="notice">Daily run is on for <strong>${escapeHtml(s.name || 'this profile')}</strong>${s.target_roles ? ` (${escapeHtml(s.target_roles)})` : ''}${s.resume_name ? ` with ${escapeHtml(s.resume_name.replace(/^\d{14}-/, ''))}` : ''}. It always uses this profile, whatever is in the form.</div>`
          : '';
      } catch (error) {
        list.innerHTML = `<div class="notice bad">${escapeHtml(error.message)}</div>`;
      }
    }
    more.addEventListener('click', load);
    list.addEventListener('click', async (event) => {
      const open = event.target.closest('[data-open]');
      const reuse = event.target.closest('[data-reuse]');
      const button = open || reuse;
      if (!button) return;
      button.disabled = true;
      try {
        if (open) { await api(`/api/history/${open.dataset.open}/open`, { method: 'POST' }); window.location.href = '/#overview'; }
        else { await api(`/api/history/${reuse.dataset.reuse}/reuse`, { method: 'POST' }); window.location.href = '/#run'; }
      } catch (error) { UI.toast(error.message, 'bad'); button.disabled = false; }
    });
    load();
"""

_HISTORY_STYLE = """<style>
  .ux .history-row { display:flex; gap:16px; align-items:center; justify-content:space-between; padding:14px 0; border-top:1px solid var(--line); }
  .ux .history-row:first-child { border-top:0; }
  .ux .history-row.is-active .history-title strong { color:var(--accent); }
  .ux .history-title { display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
  .ux .history-main p { margin:4px 0 0; }
  .ux .history-actions { flex:0 0 auto; }
  @media (max-width: 720px) { .ux .history-row { flex-direction:column; align-items:flex-start; } }
</style>"""


def history_page(user_email: str, is_admin: bool = False) -> str:
    return app_shell("Run history", user_email, _HISTORY_BODY, active="history", script=_HISTORY_SCRIPT,
                     is_admin=is_admin, extra_head=_HISTORY_STYLE)


# ---------------------------------------------------------------------------
# Privacy and my data
# ---------------------------------------------------------------------------
_PRIVACY_SCRIPT = _ESCAPE_JS + r"""
    async function loadPrivacy() {
      try {
        const data = await api('/api/account/privacy');
        document.getElementById('consent-state').innerHTML = data.has_consent
          ? `<div class="notice good">You accepted this notice (version ${escapeHtml(data.consent.version)}) on ${escapeHtml(String(data.consent.at).slice(0, 10))}.</div>`
          : `<div class="notice warn">You have not accepted the current notice (version ${escapeHtml(data.current_version)}). Resume processing starts only after you accept it.</div><button class="btn btn-primary" id="accept" type="button" style="margin-top:12px">Accept the notice</button>`;
        const accept = document.getElementById('accept');
        if (accept) accept.addEventListener('click', async () => { await api('/api/account/consent', { method: 'POST' }); UI.toast('Notice accepted.', 'good'); loadPrivacy(); });
        const audit = await api('/api/account/audit');
        document.getElementById('audit').innerHTML = audit.entries.length ? `<div class="table-wrap"><table><thead><tr><th>When</th><th>Action</th><th>Details</th></tr></thead><tbody>${audit.entries.map((row) => `<tr><td class="faint">${escapeHtml(new Date(row.ts * 1000).toLocaleString())}</td><td>${escapeHtml(row.action.replace(/_/g, ' '))}</td><td class="faint">${escapeHtml(row.detail && (row.detail.recipient || row.detail.version || row.detail.reason || ''))}</td></tr>`).join('')}</tbody></table></div>` : '<p class="muted">No recorded actions yet.</p>';
      } catch (error) {
        document.getElementById('consent-state').innerHTML = `<div class="notice bad">${escapeHtml(error.message)}</div>`;
      }
    }
    document.getElementById('delete').addEventListener('click', async () => {
      const status = document.getElementById('delete-status');
      const email = document.getElementById('confirm-email').value;
      status.textContent = 'Deleting…';
      try {
        await api('/api/account/delete', { method: 'POST', body: JSON.stringify({ confirm_email: email }) });
        status.textContent = 'Your account and data were deleted. Redirecting…';
        setTimeout(() => { location.href = '/login'; }, 1500);
      } catch (error) {
        status.textContent = error.message;
      }
    });
    if (document.getElementById('consent-state')) loadPrivacy();
    const nameForm = document.getElementById('account-name-form');
    if (nameForm) {
      const nameInput = document.getElementById('account-name-input');
      const nameStatus = document.getElementById('account-name-status');
      fetch('/api/account/name').then((r) => r.ok ? r.json() : null).then((data) => { if (data) nameInput.value = data.account_name || ''; }).catch(() => {});
      nameForm.addEventListener('submit', async (event) => {
        event.preventDefault();
        nameStatus.textContent = '';
        try {
          const response = await fetch('/api/account/name', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: nameInput.value }) });
          const data = await response.json().catch(() => ({}));
          if (!response.ok) throw new Error(data.detail || 'Could not save your name.');
          nameInput.value = data.account_name;
          nameStatus.textContent = 'Saved.';
          const add = document.getElementById('sidebar-add-name');
          const shown = document.getElementById('sidebar-name');
          if (add) { const b = document.createElement('b'); b.className = 'user-name'; b.id = 'sidebar-name'; b.textContent = data.account_name; add.replaceWith(b); }
          else if (shown) shown.textContent = data.account_name;
        } catch (error) {
          nameStatus.textContent = error.message;
        }
      });
    }
"""


def privacy_page(user_email: str, purpose: str, retention_days: int, version: str, is_admin: bool = False) -> str:
    from .access import is_staff as _is_staff

    signed_in = bool(user_email)
    controls = (
        f"""
  <section class="panel"><h2>Your name</h2>
    <form class="name-row" id="account-name-form"><label class="field" for="account-name-input"><span class="field-label">Full name</span>
      <input id="account-name-input" autocomplete="name" maxlength="80" required></label>
      <button class="btn" type="submit" id="account-name-save">Save</button><span class="muted" id="account-name-status" role="status"></span></form></section>
  <section class="panel" aria-labelledby="ai-consent-title"><h2 id="ai-consent-title">Writing and review help</h2>
    <div id="ai-consent-slot" data-ai-consent="full"></div></section>
  {"" if _is_staff(user_email) else '<section class="panel" aria-labelledby="details-title"><h2 id="details-title">Your details</h2><p class="muted" style="margin-bottom:12px">Name, mobile and your course or subject, as you gave them when you started. Only Kairoz admins see them.</p><a class="btn" href="/welcome">Edit your details</a></section>'}
  <section class="panel" aria-labelledby="membership-title"><h2 id="membership-title">Your institution</h2>
    <div id="membership-slot" data-membership="full"><p class="muted">No placement team has invited you. When one does, you choose here whether to share your progress with them.</p></div></section>
  <section class="panel"><h2>Your consent</h2><div id="consent-state"><div class="skeleton" style="height:44px"></div></div></section>
  <section class="two">
    <div class="panel"><h2>Download my data</h2><p class="muted" style="margin-bottom:14px">A JSON file with your profile, runs, job leads, tests, interviews, approval queue and activity log.</p>
      <a class="btn" href="/api/account/export">Download my data</a></div>
    <div class="panel"><h2>Delete my account</h2><p class="muted" style="margin-bottom:14px">Permanently removes your resume, profile, runs, tailored resumes, tests, interviews, drafts and schedule. This cannot be undone.</p>
      <label class="field" for="confirm-email">Type your email to confirm
      <input id="confirm-email" type="email" autocomplete="off" placeholder="{escape(user_email)}"></label>
      <div class="btn-row" style="margin-top:12px"><button class="btn btn-danger" id="delete" type="button">Delete everything</button><span class="muted" id="delete-status" role="status"></span></div></div>
  </section>
  <section class="panel"><h2>Activity log</h2><p class="muted" style="margin-bottom:12px">Consents, approvals, sent emails and data exports for your account.</p><div id="audit"></div></section>
"""
        if signed_in else '<div class="notice"><span><a href="/login">Sign in</a> to download or delete your data.</span></div>'
    )
    body = f"""
  <section class="panel">
    <p class="faint">Notice version {escape(version)}. Digital Personal Data Protection Act, 2023 (India)</p>
    <h2 style="margin:8px 0 10px">How we use your data</h2>
    <p style="max-width:72ch">{escape(purpose)}</p>
    <ul class="steps" style="max-width:76ch">
      <li><strong>What we store:</strong> your resume file and text, profile (roles, skills, locations, links), job leads found for you, tailored resumes, mock test and interview answers and scores, and approval decisions.</li>
      <li><strong>What we never use:</strong> age, gender, religion, caste, marital status, photo or other personal attributes are not used for matching or scoring, and are removed before any review.</li>
      <li><strong>Writing and review help:</strong> when you ask for a cover letter, a review or a coaching note, the text it needs (resume, answers, scores) is processed by our service providers, who do not keep it. You can turn this off below.</li>
      <li><strong>Your details:</strong> the details you give when you start (name, mobile, and your course, batch, specialisation and CGPA, or your subject, department and experience) are seen only by Kairoz admins, to manage access and support you and your college.</li>
      <li><strong>Retention:</strong> accounts with no sign-in for {int(retention_days)} days are deleted automatically.</li>
      <li><strong>Your rights:</strong> download or delete your data below at any time, or withdraw consent by deleting your account.</li>
    </ul>
  </section>
  {controls}
"""
    return app_shell("Privacy & my data", user_email, body, active="privacy",
                     script=_PRIVACY_SCRIPT if signed_in else "", scripts=("/static/ui/membership.js", "/static/ui/ai_tools.js") if signed_in else (),
                     is_admin=is_admin, extra_head=_PAGE_STYLE)


# ---------------------------------------------------------------------------
# Admin metrics
# ---------------------------------------------------------------------------
_ADMIN_BODY = r"""
  <section>
    <p class="muted" style="max-width:72ch">Quality, coverage, human-in-the-loop, practice, operations, AI cost and business metrics. CloudWatch receives the same events as Embedded Metric Format logs.</p>
    <div class="controls" style="margin-top:14px"><label><span class="control-label">Window</span>
      <select id="days"><option value="1">Last 24 hours</option><option value="7" selected>Last 7 days</option><option value="30">Last 30 days</option></select></label>
      <button class="btn" id="refresh" type="button">Refresh</button><span class="muted" id="status" role="status"></span></div>
  </section>
  <section id="alerts" style="display:grid;gap:10px"></section>
  <section class="two" id="sections"></section>
"""

_ADMIN_SCRIPT = _ESCAPE_JS + r"""
    const TITLES = { recommendation_quality: 'Recommendation quality', coverage: 'Coverage', resume: 'Resume and ATS', human_in_the_loop: 'Human in the loop',
      practice: 'Mock tests and interviews', operations: 'Operations', llm: 'AI usage and cost', business: 'Business' };
    function fmt(value) {
      if (value === null || value === undefined) return '-';
      if (typeof value === 'number') return Number.isInteger(value) ? value : value.toFixed(3);
      if (Array.isArray(value)) return value.length ? value.slice(0, 8).map((item) => typeof item === 'object' ? fmt(item) : escapeHtml(item)).join('') : '-';
      if (typeof value === 'object') return '<table>' + Object.entries(value).map(([k, v]) => `<tr><td class="faint">${escapeHtml(k.replace(/_/g, ' '))}</td><td>${fmt(v)}</td></tr>`).join('') + '</table>';
      return escapeHtml(value);
    }
    async function load() {
      const status = document.getElementById('status');
      status.textContent = 'Loading…';
      try {
        const data = await api('/api/admin/metrics?days=' + document.getElementById('days').value);
        document.getElementById('alerts').innerHTML = data.alerts.length
          ? data.alerts.map((alert) => `<div class="notice ${alert.severity === 'high' ? 'bad' : 'warn'}"><span><strong>${escapeHtml(alert.severity === 'high' ? 'High' : 'Medium')}:</strong> ${escapeHtml(alert.message)}</span></div>`).join('')
          : '<div class="notice good">No alerts in this window.</div>';
        document.getElementById('sections').innerHTML = Object.keys(TITLES).map((key) => `<div class="panel metric-card"><h2>${escapeHtml(TITLES[key])}</h2>${fmt(data[key])}</div>`).join('');
        status.textContent = '';
      } catch (error) {
        status.textContent = error.message;
      }
    }
    document.getElementById('refresh').addEventListener('click', load);
    document.getElementById('days').addEventListener('change', load);
    load();
"""


def admin_metrics_page(user_email: str) -> str:
    return app_shell("Admin metrics", user_email, _ADMIN_BODY, active="admin", script=_ADMIN_SCRIPT,
                     is_admin=True, extra_head=_PAGE_STYLE)
