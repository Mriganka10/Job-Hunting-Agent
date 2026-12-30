"""Admin pages for sign-in access (Access) and everyone's details (People)."""

from __future__ import annotations

from .pages import _ESCAPE_JS, app_shell

_STYLE = """<style>
  .ux .access-switch { display:flex; gap:16px; align-items:center; justify-content:space-between; flex-wrap:wrap; }
  .ux .access-state { display:flex; gap:12px; align-items:center; }
  .ux .access-state .badge { font-size:13px; }
  .ux .access-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(320px, 1fr)); gap:16px; margin-top:16px; }
  .ux .access-list { list-style:none; padding:0; margin:12px 0 0; }
  .ux .access-list li { display:flex; justify-content:space-between; gap:12px; align-items:center; padding:8px 0; border-top:1px solid var(--line); }
  .ux .access-list li:first-child { border-top:0; }
  .ux .access-form { display:flex; gap:10px; flex-wrap:wrap; align-items:end; margin-top:12px; }
  .ux .access-form .field { flex:1 1 180px; margin:0; }
  .ux .access-form input { width:100%; }
  .ux .request-card { border-top:1px solid var(--line); padding:12px 0; display:flex; gap:16px; justify-content:space-between; flex-wrap:wrap; }
  .ux .request-card:first-child { border-top:0; }
  .ux .request-card p { margin:3px 0 0; }
  .ux .people-filters { display:flex; gap:12px; flex-wrap:wrap; align-items:end; margin-bottom:12px; }
  .ux .people-table td, .ux .people-table th { white-space:nowrap; }
</style>"""

_ACCESS_BODY = """
<section class="panel" aria-labelledby="mode-title">
  <div class="access-switch">
    <div><h2 id="mode-title">Who can sign in</h2><p class="muted" id="mode-text">Loading…</p></div>
    <div class="access-state"><span class="badge" id="mode-badge"></span><button class="btn btn-primary" type="button" id="mode-button" disabled>…</button></div>
  </div>
  <p class="faint" id="mode-meta"></p>
</section>

<section class="panel" aria-labelledby="requests-title" style="margin-top:16px">
  <div class="panel-head"><div><h2 id="requests-title">Access requests</h2><p class="muted">People who asked to use the tool. Approving lets that email sign in and sends them an email.</p></div>
    <label><span class="control-label">Show</span><select id="request-status"><option value="pending">Waiting</option><option value="all">All</option></select></label></div>
  <div id="requests" aria-live="polite"><p class="muted">Loading…</p></div>
</section>

<div class="access-grid">
  <section class="panel" aria-labelledby="emails-title"><h2 id="emails-title">Approved emails</h2>
    <p class="muted">These people can sign in while the tool is Kairoz only.</p>
    <form class="access-form" data-kind="email" novalidate><label class="field"><span class="field-label">Email</span><input type="email" name="value" maxlength="254" autocomplete="off" required></label><label class="field"><span class="field-label">Note (optional)</span><input name="note" maxlength="200" autocomplete="off"></label><button class="btn" type="submit">Add email</button></form>
    <ul class="access-list" id="list-email"></ul></section>
  <section class="panel" aria-labelledby="domains-title"><h2 id="domains-title">Approved college domains</h2>
    <p class="muted">Everyone whose email ends with this domain can sign in, for example a college's own email domain.</p>
    <form class="access-form" data-kind="domain" novalidate><label class="field"><span class="field-label">Domain</span><input name="value" maxlength="120" autocomplete="off" required></label><label class="field"><span class="field-label">Note (optional)</span><input name="note" maxlength="200" autocomplete="off"></label><button class="btn" type="submit">Add domain</button></form>
    <ul class="access-list" id="list-domain"></ul></section>
</div>

<section class="panel" aria-labelledby="always-title" style="margin-top:16px"><h2 id="always-title">Always allowed</h2>
  <ul id="always"></ul>
</section>
"""

_ACCESS_SCRIPT = _ESCAPE_JS + r"""
    let mode = '';
    const when = (ts) => ts ? new Date(ts * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '';
    function renderMode(data) {
      mode = data.mode;
      const open = mode === 'open';
      document.getElementById('mode-text').textContent = open
        ? 'Open to everyone: any email can sign in.'
        : 'Kairoz only: Kairoz emails, the always-allowed emails and the people you approve below can sign in. Everyone else can request access.';
      const badge = document.getElementById('mode-badge');
      badge.textContent = open ? 'Open to everyone' : 'Kairoz only';
      badge.className = `badge ${open ? 'good' : 'info'}`;
      const button = document.getElementById('mode-button');
      button.textContent = open ? 'Switch back to Kairoz only' : 'Open sign-in to everyone';
      button.className = open ? 'btn' : 'btn btn-primary';
      button.disabled = false;
      document.getElementById('mode-meta').textContent = data.updated_by ? `Last changed by ${data.updated_by}, ${when(data.updated_at)}.` : '';
    }
    function renderList(kind, items) {
      const host = document.getElementById(`list-${kind}`);
      host.innerHTML = items.length ? items.map((item) => `<li><span><strong>${escapeHtml(item.value)}</strong>${item.note ? ` <span class="faint">${escapeHtml(item.note)}</span>` : ''}<br><span class="faint">Added by ${escapeHtml(item.created_by || 'admin')}, ${escapeHtml(when(item.created_at))}</span></span>
        <button class="btn btn-sm btn-quiet" type="button" data-remove="${item.id}">Remove</button></li>`).join('')
        : '<li class="muted">None yet.</li>';
    }
    function renderRequests(items) {
      const host = document.getElementById('requests');
      host.innerHTML = items.length ? items.map((item) => `<div class="request-card">
        <div><strong>${escapeHtml(item.name)}</strong> <span class="badge">${{ teacher: 'Teacher', placement: 'Placement staff' }[item.role] || 'Student'}</span>
          ${item.status !== 'pending' ? `<span class="badge ${item.status === 'approved' ? 'good' : 'bad'}">${escapeHtml(item.status === 'approved' ? 'Approved' : 'Rejected')}</span>` : ''}
          <p>${[item.user_email, item.mobile, item.organisation].filter(Boolean).map(escapeHtml).join(' · ')}</p>
          ${item.message ? `<p class="muted">${escapeHtml(item.message)}</p>` : ''}
          <p class="faint">${escapeHtml(when(item.created_at))}${item.decided_by ? ` · decided by ${escapeHtml(item.decided_by)}` : ''}</p></div>
        ${item.status === 'pending' ? `<div class="btn-row"><button class="btn btn-sm btn-primary" type="button" data-decide="approve" data-id="${item.id}">Approve</button><button class="btn btn-sm" type="button" data-decide="reject" data-id="${item.id}">Reject</button></div>` : ''}
      </div>`).join('') : '<p class="muted">No requests waiting.</p>';
    }
    async function load() {
      try {
        const data = await api(`/api/admin/access?requests=${document.getElementById('request-status').value}`);
        renderMode(data.mode);
        renderRequests(data.requests || []);
        renderList('email', (data.grants || []).filter((item) => item.kind === 'email'));
        renderList('domain', (data.grants || []).filter((item) => item.kind === 'domain'));
        const always = [`Every email ending with ${data.admin_domains.map((d) => '@' + d).join(', ')} (admins)`,
                        ...data.admin_emails.map((e) => `${e} (admin)`), ...data.trusted_emails.map((e) => `${e} (allowed, not an admin)`),
                        'Placement teams and students invited by an institution created on Institutions'];
        document.getElementById('always').innerHTML = always.map((line) => `<li>${escapeHtml(line)}</li>`).join('');
      } catch (error) { UI.toast(error.message, 'bad'); }
    }
    document.getElementById('mode-button').addEventListener('click', async (event) => {
      const button = event.currentTarget;
      button.disabled = true;
      const next = mode === 'open' ? 'kairoz_only' : 'open';
      try {
        renderMode(await api('/api/admin/access/mode', { method: 'POST', body: { mode: next } }));
        UI.toast(next === 'open' ? 'Sign-in is now open to everyone.' : 'Sign-in is now Kairoz only.', 'good');
      } catch (error) { UI.toast(error.message, 'bad'); button.disabled = false; }
    });
    document.getElementById('request-status').addEventListener('change', load);
    document.addEventListener('submit', async (event) => {
      const form = event.target.closest('.access-form');
      if (!form) return;
      event.preventDefault();
      try {
        await api('/api/admin/access/grants', { method: 'POST', body: { kind: form.dataset.kind, value: form.value.value, note: form.note.value } });
        form.reset();
        UI.toast(form.dataset.kind === 'email' ? 'Email approved.' : 'Domain approved.', 'good');
        load();
      } catch (error) { UI.toast(error.message, 'bad'); }
    });
    document.addEventListener('click', async (event) => {
      const remove = event.target.closest('[data-remove]');
      const decide = event.target.closest('[data-decide]');
      if (!remove && !decide) return;
      (remove || decide).disabled = true;
      try {
        if (remove) { await api(`/api/admin/access/grants/${remove.dataset.remove}`, { method: 'DELETE' }); UI.toast('Removed.', 'good'); }
        else {
          const data = await api(`/api/admin/access/requests/${decide.dataset.id}/${decide.dataset.decide}`, { method: 'POST' });
          UI.toast(decide.dataset.decide === 'approve' ? (data.emailed ? 'Approved. They have been emailed.' : 'Approved.') : 'Rejected.', 'good');
        }
        load();
      } catch (error) { UI.toast(error.message, 'bad'); (remove || decide).disabled = false; }
    });
    load();
"""

_PEOPLE_BODY = """
<section class="panel" aria-labelledby="people-title">
  <div class="panel-head"><div><h2 id="people-title">Everyone who signed in</h2><p class="muted">The details each person filled in. Only Kairoz admins see this page.</p></div>
    <a class="btn" id="people-download" href="/api/admin/people.xlsx">Download Excel</a></div>
  <div class="people-filters">
    <label><span class="control-label">Role</span><select id="people-role"><option value="">Everyone</option><option value="student">Students</option><option value="teacher">Teachers</option><option value="placement">Placement staff</option><option value="staff">Kairoz staff</option><option value="missing">Details not filled</option></select></label>
    <label style="flex:1 1 240px"><span class="control-label">Search</span><input id="people-search" type="search" maxlength="80" aria-label="Search people"></label>
  </div>
  <p class="faint" id="people-count"></p>
  <div class="table-wrap"><table class="people-table"><thead><tr>
    <th>Name</th><th>Email</th><th>Role</th><th>Mobile</th><th>Course / subject</th><th>Batch / department</th><th>Specialisation / experience</th><th>CGPA</th><th>Institution</th><th>Access</th><th>Joined</th>
  </tr></thead><tbody id="people-rows"><tr><td colspan="11" class="muted">Loading…</td></tr></tbody></table></div>
</section>
"""

_PEOPLE_SCRIPT = _ESCAPE_JS + r"""
    const ACCESS = { admin: 'Kairoz admin', trusted: 'Always allowed', open: 'Open sign-in', email: 'Approved email', domain: 'Approved domain',
                     placement_team: 'Placement team', invitation: 'Invited by college', blocked: 'No access' };
    const ROLE = { student: 'Student', teacher: 'Teacher', placement: 'Placement staff', staff: 'Kairoz staff', '': 'Not filled' };
    let timer = null;
    function day(value) { const d = new Date(value); return Number.isNaN(d.getTime()) ? '' : d.toLocaleDateString([], { dateStyle: 'medium' }); }
    async function load() {
      const role = document.getElementById('people-role').value;
      const query = document.getElementById('people-search').value.trim();
      const params = new URLSearchParams({ role, q: query });
      document.getElementById('people-download').href = `/api/admin/people.xlsx?${params}`;
      try {
        const data = await api(`/api/admin/people?${params}`);
        const rows = data.people || [];
        document.getElementById('people-count').textContent = `${rows.length} ${rows.length === 1 ? 'person' : 'people'}`;
        document.getElementById('people-rows').innerHTML = rows.length ? rows.map((p) => {
          const teacher = p.role === 'teacher';
          return `<tr><td>${escapeHtml(p.name)}</td><td>${escapeHtml(p.email)}</td><td>${escapeHtml(ROLE[p.role] || p.role)}</td><td>${escapeHtml(p.mobile)}</td>
            <td>${escapeHtml(teacher ? p.subject : p.course)}</td><td>${escapeHtml(teacher ? p.department : p.batch)}</td>
            <td>${escapeHtml(teacher ? (p.experience_years ? `${p.experience_years} yrs` : '') : p.specialisation)}</td><td>${escapeHtml(p.cgpa)}</td>
            <td>${escapeHtml(p.institution)}</td><td>${escapeHtml(ACCESS[p.access] || p.access)}</td><td>${escapeHtml(day(p.created_at))}</td></tr>`;
        }).join('') : '<tr><td colspan="11" class="muted">Nobody matches.</td></tr>';
      } catch (error) { UI.toast(error.message, 'bad'); }
    }
    document.getElementById('people-role').addEventListener('change', load);
    document.getElementById('people-search').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(load, 300); });
    load();
"""


def access_page(user_email: str) -> str:
    return app_shell("Access", user_email, _ACCESS_BODY, active="access", script=_ACCESS_SCRIPT, is_admin=True, extra_head=_STYLE)


def people_page(user_email: str) -> str:
    return app_shell("People", user_email, _PEOPLE_BODY, active="people", script=_PEOPLE_SCRIPT, is_admin=True, extra_head=_STYLE)
